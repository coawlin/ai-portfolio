"""coawlin.dev chat API.

Speaks the SSE protocol the web app expects (see web/lib/chat.ts):
    sources → meta → token… → done   (or error)
Answers come from a stub provider for now; retrieval and real models are added in later commits.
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
from pydantic import BaseModel, Field

app = FastAPI(title="coawlin.dev chat API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000,https://coawlin.dev,https://www.coawlin.dev").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)
    mode: Literal["auto", "local", "cloud"] = "auto"


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def stub_answer(question: str) -> AsyncIterator[str]:
    text = (
        f"The Python backend received your question: \"{question[:200]}\". "
        "It's running without a model yet, so this is a placeholder answer streamed over SSE."
    )
    for word in text.split(" "):
        yield word + " "
        await asyncio.sleep(0.02)


@app.get("/api/health")
async def health():
    return {"ok": True, "chunks": 0, "embeddings": False, "local_available": False}


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    question = next(m.content for m in reversed(req.messages) if m.role == "user")

    async def stream() -> AsyncIterator[str]:
        t0 = time.perf_counter()
        ttft = None
        n = 0
        yield sse("sources", [])
        yield sse("meta", {"provider": "mock", "model": "python-stub"})
        async for token in stub_answer(question):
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
