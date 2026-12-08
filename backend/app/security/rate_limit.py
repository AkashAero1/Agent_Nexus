"""Request limits for a public demo, so visitors can't drain the LLM quota.

In-memory and per process: right for the single-container deploy. Three budgets, each
off when set to 0:

* ``CHAT_LIMIT_PER_MINUTE``     agent runs per visitor per minute
* ``CHAT_LIMIT_PER_DAY``        agent runs per visitor per 24 h
* ``CHAT_LIMIT_GLOBAL_PER_DAY`` agent runs across all visitors per 24 h

A visitor is the client IP (run uvicorn with ``--proxy-headers`` behind a proxy). In demo
mode everyone shares the same demo accounts, so the user id would not tell people apart.
"""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

from backend.app.config import get_settings

MINUTE = 60.0
DAY = 24 * 3600.0


class SlidingWindow:
    """Counts events per key over a trailing time window."""

    def __init__(self, window: float) -> None:
        self.window = window
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def retry_after(self, key: str, limit: int, now: float) -> float:
        """Seconds until ``key`` may act again; 0 if it may act now."""
        events = self._events[key]
        while events and events[0] <= now - self.window:
            events.popleft()
        if len(events) < limit:
            return 0.0
        return events[0] + self.window - now

    def add(self, key: str, now: float) -> None:
        self._events[key].append(now)


class RateLimiter:
    def __init__(self) -> None:
        self._minute = SlidingWindow(MINUTE)
        self._day = SlidingWindow(DAY)
        self._lock = Lock()

    def check(self, visitor: str, now: float | None = None) -> None:
        """Record one agent run for ``visitor`` or raise 429 if a budget is spent."""
        settings = get_settings()
        now = time.monotonic() if now is None else now
        budgets = [
            (self._minute, visitor, settings.CHAT_LIMIT_PER_MINUTE,
             "You're sending messages quickly. Please wait a moment."),
            (self._day, visitor, settings.CHAT_LIMIT_PER_DAY,
             "You've reached today's message limit for this demo. Please come back tomorrow."),
            (self._day, "*", settings.CHAT_LIMIT_GLOBAL_PER_DAY,
             "The demo has reached its daily usage limit. Please come back tomorrow."),
        ]
        with self._lock:
            for window, key, limit, message in budgets:
                if limit > 0 and (wait := window.retry_after(key, limit, now)) > 0:
                    raise HTTPException(
                        status.HTTP_429_TOO_MANY_REQUESTS, message,
                        headers={"Retry-After": str(max(1, math.ceil(wait)))},
                    )
            for window, key, limit, _ in budgets:
                if limit > 0:
                    window.add(key, now)

    def reset(self) -> None:
        with self._lock:
            self.__init__()


limiter = RateLimiter()


def visitor_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def limit_agent_runs(request: Request) -> None:
    """FastAPI dependency for endpoints that start or resume an agent run."""
    limiter.check(visitor_key(request))
