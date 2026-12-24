import json

import httpx2
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

import app.main as main
from app.llm import ChatModel, build_messages, cloud_model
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
    monkeypatch.setenv("OPENAI_MODEL", "some-model")
    assert cloud_model().model == "some-model"


def test_unmatched_questions_get_the_summary_without_sources(monkeypatch):
    seen = []
    monkeypatch.setattr(main, "cloud", fake_model(lambda r: seen.append(json.loads(r.content)) or completion("Hi")))
    sent = ask({"messages": [{"role": "user", "content": "zebra quokka"}]})
    assert sent[0] == ("sources", [])
    assert "full-stack engineer in Singapore" in seen[0]["messages"][0]["content"]
