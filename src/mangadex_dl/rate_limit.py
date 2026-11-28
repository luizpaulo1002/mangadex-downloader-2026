"""Async rate limiter and Retry-After helper for MangaDex API v5."""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Mapping


class AsyncRateLimiter:
    """Sliding-window async rate limiter with optional server-enforced pause."""

    def __init__(self, max_calls: int = 4, period: float = 1.0) -> None:
        if max_calls <= 0:
            raise ValueError("max_calls must be positive")
        if period <= 0:
            raise ValueError("period must be positive")
        self.max_calls = max_calls
        self.period = period
        self._timestamps: deque[float] = deque()
        self._blocked_until: float = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait until a request slot is available."""
        async with self._lock:
            now = time.monotonic()
            if now < self._blocked_until:
                await asyncio.sleep(self._blocked_until - now)
                now = time.monotonic()

            cutoff = now - self.period
            while self._timestamps and self._timestamps[0] <= cutoff:
                self._timestamps.popleft()

            if len(self._timestamps) >= self.max_calls:
                wait_for = self._timestamps[0] + self.period - now
                if wait_for > 0:
                    await asyncio.sleep(wait_for)
                    now = time.monotonic()
                    cutoff = now - self.period
                    while self._timestamps and self._timestamps[0] <= cutoff:
                        self._timestamps.popleft()

            self._timestamps.append(time.monotonic())

    def penalize(self, seconds: float) -> None:
        """Push back the next allowed request by `seconds`."""
        if seconds <= 0:
            return
        target = time.monotonic() + seconds
        if target > self._blocked_until:
            self._blocked_until = target


def parse_retry_after(headers: Mapping[str, str], default: float = 5.0) -> float:
    """Extract wait duration from Retry-After or X-RateLimit-Retry-After headers."""
    for key in ("x-ratelimit-retry-after", "retry-after"):
        val = headers.get(key)
        if not val:
            # Case-insensitive fallback for plain dicts
            for h_key, h_val in headers.items():
                if h_key.lower() == key:
                    val = h_val
                    break
        if val is not None:
            try:
                num = float(val)
                # MangaDex X-RateLimit-Retry-After is sometimes an epoch timestamp
                if num > 1_000_000_000:
                    return max(1.0, num - time.time())
                return max(0.5, num)
            except ValueError:
                pass
    return default
