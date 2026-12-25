"""coawlin.dev chat API.

Speaks the SSE protocol the web app expects (see web/lib/chat.ts):
    sources → meta → token… → done   (or error)
Sources come from hybrid search (BM25 plus embeddings) over api/knowledge, and a model answers from them: a local one through Ollama
first, then OpenAI if that fails. With neither configured, a stub quotes the best match, so the app still runs.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.hybrid import fuse, hybrid_search
from app.limits import RateLimiter, visitor_key
from app.llm import MODEL_ERRORS, BudgetExceeded, ChatModel, Usage, build_messages, cloud_model, local_model
from app.retrieval import Chunk, Retriever, load_chunks
from app.tracing import fail, record_sources, record_usage, set_up_tracing, start_span

log = logging.getLogger("uvicorn.error")
set_up_tracing()
retriever = Retriever(load_chunks())
search = hybrid_search(retriever)
summary = next(c.text for c in retriever.chunks if c.title.endswith("› Summary"))
local = local_model()
cloud = cloud_model()
# How long a model gets to produce its first word before the next one is tried.
FIRST_TOKEN_SECONDS = 20
rate_limiter = RateLimiter((10, 60), (100, 24 * 60 * 60))
# Behind a proxy every request comes from the proxy's address, so name the header that holds the visitor's, e.g.
# CF-Connecting-IP. Only set it when the proxy is the only way in; otherwise visitors can fake it.
CLIENT_IP_HEADER = os.environ.get("CLIENT_IP_HEADER", "")

app = FastAPI(title="coawlin.dev chat API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000,https://coawlin.dev,https://www.coawlin.dev").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


MAX_USER_CHARS = 4000
MAX_ASSISTANT_CHARS = 16000  # the assistant's own answers come back as history and can be longer than a question


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_ASSISTANT_CHARS)

    @model_validator(mode="after")
    def limit_user_messages(self):
        if self.role == "user" and len(self.content) > MAX_USER_CHARS:
            raise ValueError(f"User messages can have at most {MAX_USER_CHARS} characters")
        return self


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)
    mode: Literal["auto", "local", "cloud"] = "auto"

    @model_validator(mode="after")
    def end_with_a_question(self):
        if self.messages[-1].role != "user":
            raise ValueError("The last message must be from the user")
        return self


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


class StubModel:
    """Stands in for a real model in development: quotes the best match."""

    provider = "mock"
    model = "python-stub"

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks

    async def stream(self, messages: list[dict]) -> AsyncIterator[str | Usage]:
        if self.chunks:
            text = f"No model is connected yet, so here is the closest section from my notes [1]:\n\n{self.chunks[0].text}"
        else:
            text = "I couldn't find anything about that in my notes. Try asking about Coaw's experience, skills or projects."
        for word in text.split(" "):
            yield word + " "
            await asyncio.sleep(0.02)


def client_ip(request: Request) -> str:
    return request.headers.get(CLIENT_IP_HEADER, "") or (request.client.host if request.client else "unknown")


async def find_sources(messages: list[ChatMessage]) -> list[Chunk]:
    """Search with the latest question. A follow-up like "tell me more" shares no words with the notes and is only
    vaguely similar to them, so then the question before it counts as well."""
    questions = [m.content for m in messages if m.role == "user"]
    found = await search.search(questions[-1])
    if len(questions) > 1 and not retriever.search(questions[-1]):
        found = fuse(found, await search.search(" ".join(questions[-2:])))
    return found


@app.get("/api/health")
async def health():
    models = [m.provider for m in (local, cloud) if m]  # set up, whether or not they're reachable right now
    return {"ok": True, "models": models, "chunks": len(retriever.chunks), "embeddings": await search.ready(), "local_available": bool(local and await local.available())}


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    if not rate_limiter.allow(visitor_key(client_ip(request))):
        raise HTTPException(429, "You've reached the message limit. Please wait a bit, or email coawlin@gmail.com.")
    t0 = time.perf_counter()
    chat_span = start_span("chat", "CHAIN", **{
        "chat.mode": req.mode,
        "chat.messages": len(req.messages),
        "chat.question_chars": len(req.messages[-1].content),
    })
    search_span = start_span("search", "RETRIEVER", chat_span)
    try:
        chunks = await find_sources(req.messages)
        record_sources(search_span, chunks)
        search_span.set_attribute("search.embeddings", await search.ready())
    except BaseException as e:
        fail(chat_span, type(e).__name__)
        chat_span.end()
        raise
    finally:
        search_span.end()
    messages = build_messages([m.model_dump() for m in req.messages], chunks, summary)
    models: list[ChatModel | StubModel] = [m for m in (local, cloud) if m and req.mode in ("auto", m.provider)]
    if not local and not cloud:
        models = [StubModel(chunks)]

    async def stream() -> AsyncIterator[str]:
        outcome = "stopped"  # by the visitor, unless something below says otherwise
        try:
            yield sse("sources", [{"n": i, "title": c.title, "source": c.source} for i, c in enumerate(chunks, 1)])
            problem = "That model isn't set up here. Please choose Auto."
            fallback = {}
            for model in models:
                label = {"provider": model.provider, "model": model.model, **fallback}
                ttft = None
                usage = None
                span = start_span("answer", "LLM", chat_span, **{"llm.model_name": model.model, "llm.provider": model.provider})
                try:
                    async with aclosing(model.stream(messages)) as answer:
                        async with asyncio.timeout(FIRST_TOKEN_SECONDS):
                            part = await anext(answer, None)
                        while part is not None:
                            if await request.is_disconnected():  # visitor pressed Stop
                                return
                            if isinstance(part, Usage):
                                usage = part
                                record_usage(span, model, usage)
                            else:
                                if ttft is None:  # only now is it certain which model answers
                                    ttft = time.perf_counter() - t0
                                    chat_span.set_attribute("chat.first_word_ms", round(ttft * 1000))
                                    yield sse("meta", label)
                                yield sse("token", {"t": part})
                            part = await anext(answer, None)
                    if ttft is not None and (usage or model.provider == "mock"):
                        outcome = "answered"
                        yield sse("done", {
                            **label,
                            "ttft_ms": round(ttft * 1000),
                            "latency_ms": round((time.perf_counter() - t0) * 1000),
                            **({"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens} if usage else {}),
                        })
                        return
                    fail(span, "Incomplete answer")
                except BudgetExceeded:
                    log.warning("Daily cloud budget used up")
                    fail(span, "BudgetExceeded")
                    problem = "This site has reached its AI limit for today. Please email coawlin@gmail.com."
                    continue
                except (*MODEL_ERRORS, TimeoutError) as e:
                    log.warning("%s failed: %s", model.model, type(e).__name__)
                    fail(span, type(e).__name__)
                finally:
                    span.end()
                problem = "The model isn't available right now. Please try again in a moment."
                if ttft is not None:  # it broke off partway; a second model would repeat what's already on screen
                    break
                fallback = {"fallback_reason": f"The {model.provider} model didn't answer"}
            outcome = "failed"
            fail(chat_span, "No model answered")
            yield sse("error", {"message": problem})
        finally:
            chat_span.set_attribute("chat.outcome", outcome)
            chat_span.end()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        # no-cache + no buffering so proxies (Traefik, Cloudflare Tunnel) pass each token through immediately
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
