import asyncio
import json

import httpx2
import pytest
from fastapi.testclient import TestClient

import app.hybrid as hybrid
import app.main as main
from app.hybrid import HybridSearch, fuse, hybrid_search
from app.retrieval import Chunk, Retriever
from tests.test_api import events

PETS = Chunk("Notes › Pets", "n.md", "A cat named Tom")
CARS = Chunk("Notes › Cars", "n.md", "A red car")
BOATS = Chunk("Notes › Boats", "n.md", "A small boat")


def vector(text: str) -> list[float]:
    """Pretend meaning: one direction per topic."""
    topics = [("cat", "kitten", "Pets"), ("car", "vehicle"), ("boat", "ship")]
    return [float(any(w in text for w in words)) for words in topics] + [0.1]


def make_search(handler=None):
    calls = []

    def embed(request):
        body = json.loads(request.content)
        assert request.url.path == "/api/embed" and "keep_alive" not in body  # so Ollama frees the memory when it's quiet
        calls.append(body["input"])
        return httpx2.Response(200, json={"model": "m", "embeddings": [vector(t) for t in body["input"]]})

    def respond(request):
        if handler:
            calls.append(request)
            return handler(request)
        return embed(request)

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(respond), base_url="http://embed.test")
    return HybridSearch(Retriever([PETS, CARS, BOATS]), client, "m"), calls


def test_finds_the_same_meaning_in_other_words():
    search, _ = make_search()
    assert search.bm25.search("any kitten?") == []
    assert asyncio.run(search.search("any kitten?")) == [PETS]


def test_unrelated_questions_find_nothing():
    search, _ = make_search()
    assert asyncio.run(search.search("quokka")) == []


def test_section_vectors_are_computed_once():
    search, calls = make_search()

    async def twice():
        await search.search("kitten")
        await search.search("ship")

    asyncio.run(twice())
    assert [len(c) for c in calls] == [3, 1, 1]


def test_first_questions_at_the_same_time_share_the_section_vectors():
    prepared = 0

    async def slow_then_failing(request):
        nonlocal prepared
        texts = json.loads(request.content)["input"]
        if len(texts) == 3:  # the sections, which only need to be prepared once
            prepared += 1
            attempt = prepared
            await asyncio.sleep(0.01 * attempt)
            if attempt > 1:
                return httpx2.Response(500)
        else:
            await asyncio.sleep(0.1)
        return httpx2.Response(200, json={"embeddings": [vector(t) for t in texts]})

    search, _ = make_search(slow_then_failing)

    async def together():
        return await asyncio.gather(*(search.search("kitten") for _ in range(5)))

    assert asyncio.run(together()) == [[PETS]] * 5
    assert prepared == 1


def refuse(request):
    raise httpx2.ConnectError("refused", request=request)


def test_falls_back_to_bm25_and_does_not_retry_straight_away(monkeypatch):
    search, calls = make_search(refuse)

    async def twice():
        return [await search.search("cat"), await search.search("cat")]

    assert asyncio.run(twice()) == [[PETS], [PETS]]
    assert len(calls) == 1
    search._retry_at = 0  # as if the wait were over
    assert asyncio.run(search.search("cat")) == [PETS]
    assert len(calls) == 2


def test_a_missing_model_falls_back_to_bm25():
    search, _ = make_search(lambda request: httpx2.Response(404, json={"error": "model not found"}))
    assert asyncio.run(search.search("cat")) == [PETS]


def test_a_stuck_embedding_server_is_given_up_on(monkeypatch):
    async def hang(request):
        await asyncio.sleep(30)

    monkeypatch.setattr(hybrid, "TIMEOUT_SECONDS", 0.1)
    search, _ = make_search(hang)
    assert asyncio.run(search.search("cat")) == [PETS]


def test_sections_ranked_well_by_both_come_first():
    assert fuse([PETS, CARS], [CARS, BOATS]) == [CARS, PETS, BOATS]


def test_embeddings_are_off_by_default(monkeypatch):
    assert not asyncio.run(hybrid_search(Retriever([PETS])).ready())
    monkeypatch.setenv("EMBED_MODEL", "bge-m3")
    monkeypatch.setenv("OLLAMA_URL", "http://ser9:11434/")
    assert str(hybrid_search(Retriever([PETS])).client.base_url).rstrip("/") == "http://ser9:11434"


@pytest.fixture
def pets_app(monkeypatch):
    search, _ = make_search()
    monkeypatch.setattr(main, "search", search)
    monkeypatch.setattr(main, "retriever", search.bm25)
    return TestClient(main.app)


def test_health_reports_embeddings(pets_app):
    assert pets_app.get("/api/health").json()["embeddings"] is True


def test_vague_follow_up_keeps_the_previous_topic(pets_app):
    history = [{"role": "user", "content": "cat?"}, {"role": "assistant", "content": "Tom."}, {"role": "user", "content": "go on"}]
    sources = events(pets_app.post("/api/chat", json={"messages": history}).text)[0][1]
    assert sources[0]["title"] == PETS.title
