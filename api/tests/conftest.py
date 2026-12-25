"""Tests never call a real model, even when the shell has a real API key."""
import os

import pytest

for name in list(os.environ):
    if name.startswith("OPENAI_") or name in ("CLIENT_IP_HEADER", "LOCAL_MODEL", "EMBED_MODEL", "OLLAMA_URL", "DAILY_CLOUD_BUDGET_USD", "SPEND_FILE", "OTEL_EXPORTER_OTLP_ENDPOINT"):
        del os.environ[name]


@pytest.fixture(autouse=True)
def fresh_rate_limits(monkeypatch):
    import app.main as main
    from app.limits import RateLimiter

    monkeypatch.setattr(main, "rate_limiter", RateLimiter((100, 60)))
