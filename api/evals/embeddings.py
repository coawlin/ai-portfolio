"""Compares embedding models: the local bge-m3, which can be cold or kept loaded, and two from OpenAI.

    OPENAI_API_KEY=... uv run python -m evals.embeddings

Costs less than a cent. Each model gets its own similarity cut-off, chosen on TUNE. Quality is reported on TEST.
Unloads and reloads bge-m3 in Ollama, so a site that shares it has slower searches meanwhile.
"""
import asyncio
import json
import os
import time

import httpx2
from openai import AsyncOpenAI

import app.hybrid as hybrid
import app.main as main
from app.hybrid import HybridSearch, normalize
from app.limits import RateLimiter
from app.retrieval import Retriever, load_chunks
from evals.questions import TEST, TUNE

OLLAMA = os.environ.get("OLLAMA_URL") or "http://localhost:11434"
LOCAL = "bge-m3"
# USD per million tokens, from https://developers.openai.com/api/docs/models
PRICES = {LOCAL: 0.0, "text-embedding-3-small": 0.02, "text-embedding-3-large": 0.13}
CUTOFFS = [n / 100 for n in range(10, 72, 2)]
bm25 = Retriever(load_chunks())


class Search(HybridSearch):
    """The app's own search with any embedding model, and the vectors remembered on request."""

    def __init__(self, model: str):
        super().__init__(bm25, model=model)
        self.tokens = 0
        self.remembered: dict[str, list[float]] | None = None
        self.connect()

    def connect(self) -> None:
        self.client = AsyncOpenAI(timeout=30, max_retries=0) if self.model != LOCAL else httpx2.AsyncClient(base_url=OLLAMA)

    async def _embed(self, texts):
        key = "\n".join(texts)
        if self.remembered is not None and key in self.remembered:
            return self.remembered[key]
        if self.model == LOCAL:
            vectors = await super()._embed(texts)
            assert vectors, f"Is Ollama running with {LOCAL}?"
        else:
            r = await self.client.embeddings.create(model=self.model, input=texts, encoding_format="float")
            self.tokens += r.usage.total_tokens
            vectors = [normalize(d.embedding) for d in r.data]
        if self.remembered is not None:
            self.remembered[key] = vectors
        return vectors


async def score(search, questions) -> tuple[int, int, int]:
    """Sections found, ranked first, and off-topic questions kept out."""
    found = first = clean = 0
    for question, expected in questions:
        titles = [c.title for c in await search(question)]
        found += bool(set(titles) & set(expected))
        first += bool(titles) and titles[0] in expected
        clean += not expected and not titles
    return found, first, clean


async def choose_cutoff(search: Search) -> float:
    """The middle of the cut-offs that get the most TUNE questions right, then the most ranked first."""
    scores = {}
    for cutoff in CUTOFFS:
        hybrid.MIN_SIMILARITY = cutoff
        found, first, clean = await score(search.search, TUNE)
        scores[cutoff] = (found + clean, first)
    best = [c for c, s in scores.items() if s == max(scores.values())]
    return best[len(best) // 2]


async def seconds(search: Search, question: str) -> float:
    start = time.perf_counter()
    await search.search(question)
    return time.perf_counter() - start


async def unload() -> None:
    async with httpx2.AsyncClient(base_url=OLLAMA) as client:
        await client.post("/api/generate", json={"model": LOCAL, "keep_alive": 0})
        while any(m["name"].startswith(LOCAL) for m in (await client.get("/api/ps")).json()["models"]):
            await asyncio.sleep(0.2)
    await asyncio.sleep(1)


async def first_word(question: str) -> float:
    """Through the whole app and the real chat model."""
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(main.app), base_url="http://app", timeout=60) as client:
        r = await client.post("/api/chat", json={"messages": [{"role": "user", "content": question}]})
    return json.loads(r.text.split("event: done\ndata: ")[1].split("\n")[0])["ttft_ms"] / 1000


def show(name: str, values: list[float]) -> None:
    v = sorted(values)
    print(f"    {name:32} median {v[len(v) // 2]:.3f} s   slowest {v[-1]:.3f} s   n={len(v)}", flush=True)


async def run() -> None:
    questions = [q for q, _ in TEST]
    searches = {}
    for model, price in PRICES.items():
        search = searches[model] = Search(model)
        search.remembered = {}
        cutoff = search.cutoff = await choose_cutoff(search)
        hybrid.MIN_SIMILARITY = cutoff
        print(f"\n{model}, cut-off {cutoff}")

        async def meaning(q):
            return (await search.similar(q))[:4]

        for name, method in (("embeddings", meaning), ("hybrid", search.search)):
            print("    {:12} found {}/20, ranked first {}/20, off-topic kept out {}/5".format(name, *await score(method, TEST)))
        search.remembered = None
        before = search.tokens
        show("search, in use", [await seconds(search, q) for _ in range(3) for q in questions])
        per_question = (search.tokens - before) / (3 * len(questions))
        print(f"    cost per 1,000 questions: ${per_question * 1000 * price / 1e6:.5f} ({per_question:.0f} tokens each)")
        quiet = []
        for q in questions[:10]:
            if model == LOCAL:
                await unload()
            else:
                search.connect()  # an idle connection gets closed, so the next search opens a new one
            quiet.append(await seconds(search, q))
        show("search, after a quiet spell", quiet)

    print("\nWait for the first word, with the real chat model")
    main.rate_limiter = RateLimiter((10_000, 60))
    waits: dict[str, list[float]] = {}
    for q in questions[:15]:  # one of each in turn, so a slow minute at OpenAI affects them all
        for name, model in (("local, unloaded", LOCAL), ("local, kept loaded", LOCAL), ("OpenAI small", "text-embedding-3-small")):
            if name == "local, unloaded":
                await unload()
            main.search = searches[model]
            hybrid.MIN_SIMILARITY = searches[model].cutoff
            waits.setdefault(name, []).append(await first_word(q))
    for name, values in waits.items():
        show(name, values)


if __name__ == "__main__":
    asyncio.run(run())
