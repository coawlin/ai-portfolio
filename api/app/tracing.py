"""Traces of each chat, from search to model to answer: how long each step took, what it cost and what went wrong.

What visitors write can hold personal details, so traces never contain questions, answers or IP addresses. They're sent
over OTLP only when OTEL_EXPORTER_OTLP_ENDPOINT is set. Attribute names follow OpenInference, which Phoenix reads:
https://github.com/Arize-ai/openinference/blob/main/spec/semantic_conventions.md
"""
from __future__ import annotations

import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, StatusCode

from app.llm import ChatModel, Usage
from app.retrieval import Chunk

tracer: trace.Tracer = trace.NoOpTracer()


def set_up_tracing() -> None:
    global tracer
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    provider = TracerProvider(resource=Resource.create({"service.name": "portfolio-api", "openinference.project.name": "portfolio"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))  # sends in the background, so answers never wait
    # Not registered globally on purpose: FastAPI would then add spans of its own, and what those hold isn't up to us.
    tracer = provider.get_tracer("portfolio")


def start_span(name: str, kind: str, parent: Span | None = None, **attributes) -> Span:
    """The caller ends the span. Parents are passed by hand because an answer streams on after its request returns."""
    context = trace.set_span_in_context(parent) if parent else None
    return tracer.start_span(name, context, attributes={"openinference.span.kind": kind, **attributes})


def record_sources(span: Span, chunks: list[Chunk]) -> None:
    span.set_attributes({f"retrieval.documents.{i}.document.id": c.title for i, c in enumerate(chunks)})
    span.set_attribute("retrieval.count", len(chunks))


def record_usage(span: Span, model: ChatModel, usage: Usage) -> None:
    span.set_attributes({
        "llm.token_count.prompt": usage.input_tokens,
        "llm.token_count.completion": usage.output_tokens,
        "llm.token_count.total": usage.input_tokens + usage.output_tokens,
        "llm.cost.total": model.cost(usage),
    })


def fail(span: Span, reason: str) -> None:
    """Pass a type or a fixed text, never an error's own message, because that can quote the request."""
    span.set_status(StatusCode.ERROR, reason)
