"""Simple in-process sliding-window rate limiter.

This protects authentication and LLM-backed endpoints from accidental bursts
and abuse. It is intentionally dependency-free: for a multi-worker deployment
replace the in-memory store with Redis, but the public dependency interface
stays the same.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status

from core.config import get_settings


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._checks = 0

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            timestamps = self._hits.setdefault(key, deque())
            while timestamps and timestamps[0] <= now - window_seconds:
                timestamps.popleft()

            if len(timestamps) >= limit:
                retry_after = max(
                    1, int(window_seconds - (now - timestamps[0])) + 1
                )
                return False, retry_after

            timestamps.append(now)
            self._checks += 1
            if self._checks % 1000 == 0:
                self._prune(now, window_seconds)
            return True, 0

    def _prune(self, now: float, window_seconds: int) -> None:
        """Drop stale keys so the dictionary does not grow forever."""
        stale = [
            key
            for key, timestamps in self._hits.items()
            if not timestamps or timestamps[-1] <= now - window_seconds
        ]
        for key in stale:
            self._hits.pop(key, None)


_limiter = SlidingWindowLimiter()


def rate_limit(name: str, limit: int, window_seconds: int):
    """FastAPI dependency factory enforcing a per-client rate limit."""

    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return

        client = request.client.host if request.client else "unknown"
        allowed, retry_after = _limiter.check(
            f"{name}:{client}", limit, window_seconds
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please slow down and try again.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
