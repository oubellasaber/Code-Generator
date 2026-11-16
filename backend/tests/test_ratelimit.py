from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from core.config import get_settings
from core.ratelimit import SlidingWindowLimiter, rate_limit


def test_limiter_allows_up_to_the_limit_then_blocks():
    limiter = SlidingWindowLimiter()

    for _ in range(3):
        allowed, retry_after = limiter.check("client", limit=3, window_seconds=60)
        assert allowed is True
        assert retry_after == 0

    allowed, retry_after = limiter.check("client", limit=3, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_limiter_keys_are_isolated():
    limiter = SlidingWindowLimiter()
    assert limiter.check("a", limit=1, window_seconds=60)[0] is True
    assert limiter.check("b", limit=1, window_seconds=60)[0] is True
    assert limiter.check("a", limit=1, window_seconds=60)[0] is False


def test_rate_limit_dependency_returns_429_with_retry_after(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_enabled", True)

    app = FastAPI()
    app.add_api_route(
        "/ping",
        lambda: {"ok": True},
        dependencies=[Depends(rate_limit("pytest", limit=2, window_seconds=60))],
    )

    with TestClient(app) as client:
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 200
        limited = client.get("/ping")

    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1


def test_rate_limit_can_be_disabled(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_enabled", False)

    app = FastAPI()
    app.add_api_route(
        "/ping",
        lambda: {"ok": True},
        dependencies=[Depends(rate_limit("disabled", limit=1, window_seconds=60))],
    )

    with TestClient(app) as client:
        codes = [client.get("/ping").status_code for _ in range(5)]

    assert codes == [200] * 5
