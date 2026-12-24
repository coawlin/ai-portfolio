import pytest
from fastapi.testclient import TestClient

import app.limits as limits
import app.main as main
from app.limits import DailyBudget, RateLimiter, visitor_key

ASK = {"messages": [{"role": "user", "content": "hi"}]}


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(limits.time, "monotonic", lambda: now[0])
    return now


def test_limit_applies_per_visitor_and_resets(clock):
    limiter = RateLimiter((2, 60))
    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]
    assert limiter.allow("b")
    clock[0] += 60
    assert limiter.allow("a")


def test_long_window_still_applies_after_the_short_one_resets(clock):
    limiter = RateLimiter((2, 60), (3, 3600))
    assert limiter.allow("a") and limiter.allow("a")
    clock[0] += 61
    assert limiter.allow("a")
    clock[0] += 61
    assert not limiter.allow("a")


def test_memory_is_bounded():
    limiter = RateLimiter((1, 60), max_visitors=2)
    for visitor in "abc":
        limiter.allow(visitor)
    assert not limiter.allow("c")
    assert limiter.allow("a")


def test_ipv6_visitors_are_grouped():
    assert visitor_key("2001:db8::1") == visitor_key("2001:db8::ffff") != visitor_key("2001:db8:0:1::1")
    assert visitor_key("203.0.113.7") == "203.0.113.7"


def test_chat_returns_429_with_a_readable_message(monkeypatch):
    monkeypatch.setattr(main, "rate_limiter", RateLimiter((1, 60)))
    client = TestClient(main.app)
    assert client.post("/api/chat", json=ASK).status_code == 200
    r = client.post("/api/chat", json=ASK)
    assert r.status_code == 429
    assert isinstance(r.json()["detail"], str)  # the web app shows this text


def test_proxy_header_identifies_the_visitor(monkeypatch):
    monkeypatch.setattr(main, "rate_limiter", RateLimiter((1, 60)))
    monkeypatch.setattr(main, "CLIENT_IP_HEADER", "CF-Connecting-IP")
    client = TestClient(main.app)
    codes = [client.post("/api/chat", json=ASK, headers={"CF-Connecting-IP": ip}).status_code for ip in ("1.1.1.1", "1.1.1.1", "2.2.2.2")]
    assert codes == [200, 429, 200]


def test_budget_survives_restarts_and_resets_each_day(tmp_path, monkeypatch):
    file = tmp_path / "spend.json"
    budget = DailyBudget(1.0, file)
    assert budget.reserve(0.9)
    budget.settle(0.9, 0.7)
    restarted = DailyBudget(1.0, file)
    assert restarted.spent == pytest.approx(0.7)
    assert not restarted.reserve(0.4)
    monkeypatch.setattr(DailyBudget, "_today", staticmethod(lambda: "2999-01-01"))
    assert restarted.reserve(0.4)
    assert DailyBudget(1.0, file).spent == pytest.approx(0.4)
