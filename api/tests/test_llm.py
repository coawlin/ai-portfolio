import asyncio
import json

import httpx2
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

import app.main as main
from app.limits import DailyBudget
from app.llm import ChatModel, LocalModel, PaidModel, build_messages, cloud_model, local_model
from app.retrieval import Chunk
from tests.test_api import events

ASK = {"messages": [{"role": "user", "content": "How can I contact Coaw?"}]}


def fake_model(handler, provider="cloud"):
    """A real ChatModel whose HTTP calls go to `handler` instead of the network."""
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = AsyncOpenAI(api_key="test", base_url="http://model.test/v1", http_client=http, max_retries=0)
    return ChatModel(provider, f"{provider}-model", client, {"max_completion_tokens": 800})


def completion(*tokens, usage=True):
    """An OpenAI-style streaming response."""
    base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    parts = [{**base, "choices": [{"index": 0, "delta": {"content": t}, "finish_reason": None}]} for t in tokens]
    if usage:
        counts = {"prompt_tokens": 100, "completion_tokens": 7, "total_tokens": 107}
        parts.append({**base, "choices": [], "usage": counts})
    body = "".join(f"data: {json.dumps(p)}\n\n" for p in parts) + "data: [DONE]\n\n"
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, text=body)


def ask(body=ASK):
    return events(TestClient(main.app).post("/api/chat", json=body).text)


def test_streams_the_models_answer_with_usage(monkeypatch):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion("Email ", "him [1].")

    monkeypatch.setattr(main, "cloud", fake_model(handler))
    sent = ask()
    assert [name for name, _ in sent] == ["sources", "meta", "token", "token", "done"]
    assert sent[1][1] == {"provider": "cloud", "model": "cloud-model"}
    assert sent[-1][1]["input_tokens"] == 100 and sent[-1][1]["output_tokens"] == 7
    system, question = seen[0]["messages"]
    assert "[1] About Coaw Lin › Contact" in system["content"]
    assert question == ASK["messages"][0]
    assert seen[0]["max_completion_tokens"] == 800


@pytest.mark.parametrize("response", [httpx2.Response(500), httpx2.Response(401), completion("half", usage=False)])
def test_failures_end_with_a_readable_error(monkeypatch, response):
    monkeypatch.setattr(main, "cloud", fake_model(lambda _: response))
    name, data = ask()[-1]
    assert name == "error" and "try again" in data["message"]


def test_vague_follow_up_uses_the_previous_question():
    history = [*ASK["messages"], {"role": "assistant", "content": "By email."}, {"role": "user", "content": "tell me more"}]
    assert ask({"messages": history})[0][1][0]["title"] == "About Coaw Lin › Contact"


def test_prompt_numbers_the_notes_like_the_sources():
    system = build_messages([], [Chunk("A", "a.md", "aaa"), Chunk("B", "b.md", "bbb")])[0]["content"]
    assert system.endswith("[1] A\naaa\n\n[2] B\nbbb")


def test_cloud_model_needs_a_key(monkeypatch):
    assert cloud_model() is None
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    assert cloud_model().model == "gpt-6-luna"
    monkeypatch.setenv("OPENAI_MODEL", "some-model")
    with pytest.raises(ValueError, match="OPENAI_INPUT_PRICE"):  # an unknown price would break the spending cap
        cloud_model()
    monkeypatch.setenv("OPENAI_INPUT_PRICE", "1")
    monkeypatch.setenv("OPENAI_OUTPUT_PRICE", "5")
    assert cloud_model().prices == (1, 5)


def test_history_sent_to_the_model_is_bounded():
    history = [{"role": "user", "content": "x" * 9000}] * 40
    sent = build_messages(history, [])[1:]
    assert len(sent) == 12 and all(len(m["content"]) == 4000 for m in sent)


def paid_model(handler, limit):
    m = fake_model(handler)
    return PaidModel(m.provider, m.model, m.client, m.options, budget=DailyBudget(limit), prices=(1.0, 10.0))


def test_spending_is_recorded_and_capped(monkeypatch):
    model = paid_model(lambda _: completion("Hi"), limit=1)
    monkeypatch.setattr(main, "cloud", model)
    assert ask()[-1][0] == "done"
    assert model.budget.spent == pytest.approx((100 * 1 + 7 * 10) / 1e6)
    model.budget.spent = 1
    name, data = ask()[-1]
    assert name == "error" and "limit for today" in data["message"]


def test_a_failed_call_costs_nothing_but_an_interrupted_one_keeps_its_reservation(monkeypatch):
    failed = paid_model(lambda _: httpx2.Response(500), limit=1)
    monkeypatch.setattr(main, "cloud", failed)
    ask()
    assert failed.budget.spent == 0
    interrupted = paid_model(lambda _: completion("half", usage=False), limit=1)
    monkeypatch.setattr(main, "cloud", interrupted)
    ask()
    assert interrupted.budget.spent > 800 * 10 / 1e6


def test_unmatched_questions_get_the_summary_without_sources(monkeypatch):
    seen = []
    monkeypatch.setattr(main, "cloud", fake_model(lambda r: seen.append(json.loads(r.content)) or completion("Hi")))
    sent = ask({"messages": [{"role": "user", "content": "zebra quokka"}]})
    assert sent[0] == ("sources", [])
    assert "full-stack engineer in Singapore" in seen[0]["messages"][0]["content"]


@pytest.fixture
def both(monkeypatch):
    """Configure both models; returns a function that sets how each one responds."""

    def configure(local, cloud=lambda _: completion("from cloud")):
        monkeypatch.setattr(main, "local", fake_model(local, "local"))
        monkeypatch.setattr(main, "cloud", fake_model(cloud, "cloud"))

    return configure


def refuse(request):
    raise httpx2.ConnectError("refused", request=request)


async def hang(request):
    await asyncio.sleep(30)


def test_health_lists_the_models_that_are_set_up(monkeypatch):
    def models():
        return TestClient(main.app).get("/api/health").json()["models"]

    assert models() == []
    cloud = fake_model(refuse)
    monkeypatch.setattr(main, "cloud", cloud)
    assert models() == ["cloud"]
    monkeypatch.setattr(main, "local", LocalModel("local", "m", cloud.client))  # set up, though not reachable
    assert models() == ["local", "cloud"]


def test_auto_prefers_the_local_model(both):
    both(local=lambda _: completion("from local"))
    sent = ask()
    assert sent[1][1] == {"provider": "local", "model": "local-model"}
    assert sent[2][1] == {"t": "from local"}


@pytest.mark.parametrize("local", [refuse, hang, lambda _: httpx2.Response(404), lambda _: completion()])
def test_auto_falls_back_to_the_cloud(both, monkeypatch, local):
    monkeypatch.setattr(main, "FIRST_TOKEN_SECONDS", 0.2)
    both(local=local)
    sent = ask()
    assert [name for name, _ in sent] == ["sources", "meta", "token", "done"]
    assert sent[1][1]["provider"] == "cloud" and sent[1][1]["fallback_reason"]
    assert sent[2][1] == {"t": "from cloud"}


def test_no_fallback_once_an_answer_has_started(both):
    both(local=lambda _: completion("half", usage=False))
    assert [name for name, _ in ask()] == ["sources", "meta", "token", "error"]


def test_the_visitors_choice_is_respected(both):
    both(local=refuse)
    assert ask({**ASK, "mode": "local"})[-1][0] == "error"
    both(local=lambda _: completion("from local"))
    assert ask({**ASK, "mode": "cloud"})[1][1]["provider"] == "cloud"


def test_choosing_a_model_that_is_not_set_up(monkeypatch):
    monkeypatch.setattr(main, "cloud", fake_model(lambda _: completion("x")))
    name, data = ask({**ASK, "mode": "local"})[-1]
    assert name == "error" and "choose Auto" in data["message"]


@pytest.mark.parametrize(("ids", "expected"), [(["qwen:4b"], True), (["other:latest"], False)])
def test_local_availability(monkeypatch, ids, expected):
    listing = {"object": "list", "data": [{"id": i, "object": "model", "created": 0, "owned_by": "x"} for i in ids]}
    client = fake_model(lambda _: httpx2.Response(200, json=listing)).client
    monkeypatch.setattr(main, "local", LocalModel("local", "qwen:4b", client))
    assert TestClient(main.app).get("/api/health").json()["local_available"] is expected


def test_local_model_is_off_by_default(monkeypatch):
    assert local_model() is None
    monkeypatch.setenv("LOCAL_MODEL", "qwen:4b")
    monkeypatch.setenv("OLLAMA_URL", "http://ser9:11434/")
    assert str(local_model().client.base_url) == "http://ser9:11434/v1/"
