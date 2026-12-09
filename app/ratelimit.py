"""Per-IP sliding-window rate limiter. In-memory, so per serverless instance (approximate)."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_MAX_TRACKED_IPS = 10_000


def client_ip(request: Request) -> str:
    # Vercel overwrites X-Forwarded-For with the real client address.
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


class RateLimiter:
    def __init__(self, limit: int, window_s: float) -> None:
        self.limit = limit
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        if len(self._hits) > _MAX_TRACKED_IPS:
            self._hits.clear()
        hits = self._hits[client_ip(request)]
        while hits and now - hits[0] > self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            raise HTTPException(status_code=429, detail="Too many requests, try again later")
        hits.append(now)
