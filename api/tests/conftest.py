"""Tests never call a real model, even when the shell has a real API key."""
import os

import pytest

for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_REASONING_EFFORT", "CLIENT_IP_HEADER"):
    os.environ.pop(name, None)


@pytest.fixture(autouse=True)
def fresh_rate_limits(monkeypatch):
    import app.main as main
    from app.limits import RateLimiter

    monkeypatch.setattr(main, "rate_limiter", RateLimiter((100, 60)))
