"""coawlin.dev chat API.

Speaks the SSE protocol the web app expects (see web/lib/chat.ts):
    sources → meta → token… → done   (or error)
Sources come from BM25 retrieval over api/knowledge, and an OpenAI model answers from them. Without OPENAI_API_KEY,
a stub quotes the best match instead, so the app still runs.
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

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAIError
from pydantic import BaseModel, Field, model_validator

from app.llm import ChatModel, Usage, build_messages, cloud_model
from app.retrieval import Chunk, Retriever, load_chunks

log = logging.getLogger("uvicorn.error")
retriever = Retriever(load_chunks())
summary = next(c.text for c in retriever.chunks if c.title.endswith("› Summary"))
cloud = cloud_model()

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


def find_sources(messages: list[ChatMessage]) -> list[Chunk]:
    """Search with the latest question. A follow-up like "tell me more" matches nothing, so then use the one before it."""
    questions = [m.content for m in messages if m.role == "user"]
    return retriever.search(questions[-1]) or retriever.search(" ".join(questions[-2:]))


@app.get("/api/health")
async def health():
    return {"ok": True, "chunks": len(retriever.chunks), "embeddings": False, "local_available": False}


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    chunks = find_sources(req.messages)
    messages = build_messages([m.model_dump() for m in req.messages], chunks, summary)
    model: ChatModel | StubModel = cloud or StubModel(chunks)

    async def stream() -> AsyncIterator[str]:
        t0 = time.perf_counter()
        ttft = None
        usage = None
        label = {"provider": model.provider, "model": model.model}
        yield sse("sources", [{"n": i, "title": c.title, "source": c.source} for i, c in enumerate(chunks, 1)])
        yield sse("meta", label)
        try:
            async with aclosing(model.stream(messages)) as answer:
                async for part in answer:
                    if await request.is_disconnected():  # visitor pressed Stop
                        return
                    if isinstance(part, Usage):
                        usage = part
                        continue
                    ttft = ttft if ttft is not None else time.perf_counter() - t0
                    yield sse("token", {"t": part})
        except OpenAIError as e:
            log.warning("%s failed: %s", model.model, type(e).__name__)
        if ttft is None or (usage is None and model.provider != "mock"):  # it failed, or stopped partway
            yield sse("error", {"message": "The model isn't available right now. Please try again in a moment."})
            return
        yield sse("done", {
            **label,
            "ttft_ms": round(ttft * 1000),
            "latency_ms": round((time.perf_counter() - t0) * 1000),
            **({"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens} if usage else {}),
        })

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        # no-cache + no buffering so proxies (Traefik, Cloudflare Tunnel) pass each token through immediately
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
