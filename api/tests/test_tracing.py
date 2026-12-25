import json

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import app.main as main
import app.tracing as tracing
from tests.test_llm import completion, fake_model, paid_model, refuse

SECRET = "My name is Zebediah, docker?"


@pytest.fixture
def traced(monkeypatch):
    """Ask something; returns the finished spans by name."""
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(tracing, "tracer", provider.get_tracer("test"))

    def ask(**body):
        TestClient(main.app).post("/api/chat", json={"messages": [{"role": "user", "content": SECRET}], **body})
        return exporter.get_finished_spans()

    return ask


def names(spans):
    return [s.name for s in spans]


def test_one_trace_covers_search_and_answer(traced, monkeypatch):
    monkeypatch.setattr(main, "cloud", paid_model(lambda _: completion("Yes ", "[1]."), limit=1))
    search, answer, chat = spans = traced()
    assert names(spans) == ["search", "answer", "chat"]
    assert {s.context.trace_id for s in spans} == {chat.context.trace_id}
    assert search.parent.span_id == answer.parent.span_id == chat.context.span_id
    assert search.attributes["retrieval.documents.0.document.id"] == "Skills › Cloud and infrastructure"
    assert answer.attributes["llm.token_count.total"] == 107
    assert answer.attributes["llm.cost.total"] == pytest.approx((100 * 1 + 7 * 10) / 1_000_000)
    assert chat.attributes["chat.outcome"] == "answered" and chat.attributes["chat.first_word_ms"] >= 0


def test_nothing_the_visitor_or_model_wrote_is_stored(traced, monkeypatch):
    def quote_the_question(request):
        raise main.MODEL_ERRORS[1](f"failed: {SECRET}")

    for handler in (lambda _: completion("Hello Zebediah"), quote_the_question):
        monkeypatch.setattr(main, "cloud", fake_model(handler))
        spans = traced()
    stored = json.dumps([json.loads(s.to_json()) for s in spans])
    assert "Zebediah" not in stored and "testclient" not in stored


def test_a_failed_model_and_its_backup_are_both_visible(traced, monkeypatch):
    monkeypatch.setattr(main, "local", fake_model(refuse, "local"))
    monkeypatch.setattr(main, "cloud", fake_model(lambda _: completion("ok")))
    _, failed, answered, chat = traced()
    assert failed.attributes["llm.provider"] == "local" and not failed.status.is_ok
    assert answered.attributes["llm.provider"] == "cloud" and answered.status.is_ok
    assert chat.attributes["chat.outcome"] == "answered" and chat.status.is_ok


@pytest.mark.parametrize("cloud, reason", [
    (fake_model(refuse), "APIConnectionError"),
    (fake_model(lambda _: completion("half", usage=False)), "Incomplete answer"),
    (paid_model(lambda _: completion("x"), limit=0), "BudgetExceeded"),
])
def test_failures_say_why(traced, monkeypatch, cloud, reason):
    monkeypatch.setattr(main, "cloud", cloud)
    _, answer, chat = traced()
    assert answer.status.description == reason
    assert chat.attributes["chat.outcome"] == "failed" and not chat.status.is_ok


def test_tracing_is_off_by_default():
    assert not tracing.start_span("x", "CHAIN").is_recording()


def test_only_our_own_spans_are_sent(monkeypatch):
    """FastAPI traces requests by itself once a provider is registered globally, and those could name the visitor."""
    monkeypatch.setattr(tracing, "tracer", tracing.tracer)  # put back afterwards
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")
    tracing.set_up_tracing()
    assert tracing.tracer.start_span("x").is_recording()
    assert not isinstance(tracing.trace.get_tracer_provider(), TracerProvider)
