"""Hybrid search: BM25 finds exact words, embeddings find the same meaning in other words or languages.

Embeddings come from Ollama. While it can't be reached, search carries on with BM25 alone.
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
import time

import httpx2

from app.retrieval import Chunk, Retriever

log = logging.getLogger("uvicorn.error")

# Below this cosine similarity a section isn't about the question. Chosen for bge-m3 with evals/run.py; other models
# need their own value.
MIN_SIMILARITY = 0.42
# Standard constant for reciprocal rank fusion: how much the top ranks count for more than the ones below.
RRF_K = 60
# Long enough for Ollama to load the model, short enough that a visitor doesn't notice when it's stuck.
TIMEOUT_SECONDS = 5
RETRY_SECONDS = 30


def normalize(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(x * x for x in vector))
    return [x / length for x in vector]


def fuse(*rankings: list[Chunk], k: int = 4) -> list[Chunk]:
    """Combine rankings by position, because BM25 scores and similarities aren't on the same scale."""
    scores: dict[Chunk, float] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, 1):
            scores[chunk] = scores.get(chunk, 0) + 1 / (RRF_K + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)[:k]


class HybridSearch:
    def __init__(self, bm25: Retriever, client: httpx2.AsyncClient | None = None, model: str = ""):
        self.bm25 = bm25
        self.client = client
        self.model = model
        self._vectors: list[list[float]] | None = None  # one per chunk, filled on first use
        self._prepare = asyncio.Lock()
        self._retry_at = 0.0

    async def search(self, question: str, k: int = 4) -> list[Chunk]:
        return fuse(self.bm25.search(question, k=len(self.bm25.chunks)), await self.similar(question), k=k)

    async def similar(self, question: str) -> list[Chunk]:
        """Sections close in meaning to the question, best first. Empty while embeddings aren't available."""
        if not await self.ready():
            return []
        vectors = await self._embed([question])
        if not vectors:
            return []
        scores = [sum(a * b for a, b in zip(vectors[0], v)) for v in self._vectors]
        ranked = sorted(zip(scores, self.bm25.chunks), key=lambda s: s[0], reverse=True)
        return [chunk for score, chunk in ranked if score >= MIN_SIMILARITY]

    async def ready(self) -> bool:
        if self._vectors is None and self.client:
            async with self._prepare:  # visitors who arrive together share one result, and a failure can't erase it
                if self._vectors is None:
                    self._vectors = await self._embed([f"{c.title}\n{c.text}" for c in self.bm25.chunks])
        return self._vectors is not None and time.monotonic() >= self._retry_at

    async def _embed(self, texts: list[str]) -> list[list[float]] | None:
        if time.monotonic() < self._retry_at:  # it just failed, so don't make every visitor wait for it again
            return None
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                # Ollama unloads the model after 5 quiet minutes, and the next visitor waits about a second for it.
                # Adding "keep_alive": -1 here would keep it loaded; docs/evals.md says why it isn't used.
                response = await self.client.post("/api/embed", json={"model": self.model, "input": texts})
            response.raise_for_status()
            return [normalize(v) for v in response.json()["embeddings"]]
        except (httpx2.HTTPError, TimeoutError) as e:
            log.warning("Embeddings unavailable, using BM25 only: %s", type(e).__name__)
            self._retry_at = time.monotonic() + RETRY_SECONDS
            return None


def hybrid_search(bm25: Retriever) -> HybridSearch:
    """Uses the Ollama model named in EMBED_MODEL, or only BM25 when that isn't set."""
    model = os.environ.get("EMBED_MODEL")
    if not model:
        return HybridSearch(bm25)
    url = (os.environ.get("OLLAMA_URL") or "http://localhost:11434").rstrip("/")
    return HybridSearch(bm25, httpx2.AsyncClient(base_url=url, timeout=httpx2.Timeout(TIMEOUT_SECONDS, connect=2)), model)
