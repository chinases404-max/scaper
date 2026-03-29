from __future__ import annotations

import asyncio
import time
from collections import defaultdict


class RateLimiter:
    """In-memory per-domain sliding window rate limiter."""

    def __init__(self) -> None:
        self.requests: dict[str, list[float]] = defaultdict(list)

    async def wait_if_needed(self, domain: str, limit: int = 20) -> None:
        if limit <= 0:
            return
        now = time.time()
        history = [t for t in self.requests[domain] if now - t < 60]
        self.requests[domain] = history
        if len(history) >= limit:
            wait_time = 60 - (now - history[0])
            if wait_time > 0:
                await asyncio.sleep(wait_time)
        self.requests[domain].append(time.time())

