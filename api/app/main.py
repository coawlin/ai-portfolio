"""coawlin.dev chat API.

Speaks the SSE protocol the web app expects (see web/lib/chat.ts):
    sources → meta → token… → done   (or error)
Sources come from BM25 retrieval over api/knowledge. The answer is still a stub that quotes the best match;
real models are added in later commits.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.retrieval import Chunk, Retriever, load_chunks

retriever = Retriever(load_chunks())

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


async def stub_answer(chunks: list[Chunk]) -> AsyncIterator[str]:
    if chunks:
        text = f"No model is connected yet, so here is the closest section from my notes [1]:\n\n{chunks[0].text}"
    else:
        text = "I couldn't find anything about that in my notes. Try asking about Coaw's experience, skills or projects."
    for word in text.split(" "):
        yield word + " "
        await asyncio.sleep(0.02)


@app.get("/api/health")
async def health():
    return {"ok": True, "chunks": len(retriever.chunks), "embeddings": False, "local_available": False}


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    question = req.messages[-1].content
    chunks = retriever.search(question)

    async def stream() -> AsyncIterator[str]:
        t0 = time.perf_counter()
        ttft = None
        n = 0
        yield sse("sources", [{"n": i, "title": c.title, "source": c.source} for i, c in enumerate(chunks, 1)])
        yield sse("meta", {"provider": "mock", "model": "python-stub"})
        async for token in stub_answer(chunks):
            if await request.is_disconnected():  # visitor pressed Stop
                return
            ttft = ttft if ttft is not None else time.perf_counter() - t0
            n += 1
            yield sse("token", {"t": token})
        yield sse("done", {
            "provider": "mock",
            "model": "python-stub",
            "ttft_ms": round((ttft or 0) * 1000),
            "latency_ms": round((time.perf_counter() - t0) * 1000),
            "output_tokens": n,
        })

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        # no-cache + no buffering so proxies (Traefik, Cloudflare Tunnel) pass each token through immediately
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
