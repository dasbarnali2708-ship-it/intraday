"""In-memory TTL cache and token-bucket rate limiter for market data adapters."""

import asyncio
import time
from typing import Any, Dict, Optional, Tuple

from app.core.exceptions import RateLimitExceededError


class TTLCache:
    """Thread/async-safe simple TTL key-value cache."""

    def __init__(self, default_ttl_seconds: int = 15) -> None:
        self.default_ttl_seconds = default_ttl_seconds
        self._store: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def get_with_stale(self, key: str, max_stale_seconds: int = 600) -> Tuple[Optional[Any], bool]:
        """Return (value, is_stale) supporting Stale-While-Revalidate up to max_stale_seconds."""
        entry = self._store.get(key)
        if not entry:
            return None, False
        expires_at, value = entry
        now = time.monotonic()
        if now < expires_at:
            return value, False
        if now < expires_at + max_stale_seconds:
            return value, True
        self._store.pop(key, None)
        return None, False

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else ttl_seconds
        self._store[key] = (time.monotonic() + max(0, ttl), value)

    def clear(self) -> None:
        self._store.clear()


class TokenBucketRateLimiter:
    """Per-provider token-bucket rate limiter."""

    def __init__(self, provider: str, capacity: int, refill_per_second: float) -> None:
        self.provider = provider
        self.capacity = float(capacity)
        self.tokens = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    @property
    def remaining(self) -> int:
        now = time.monotonic()
        elapsed = max(0.0, now - self._last_refill)
        current = min(self.capacity, self.tokens + elapsed * self.refill_per_second)
        return int(current)

    async def acquire(self, cost: float = 1.0) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self._last_refill)
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_second)
            self._last_refill = now
            if self.tokens < cost:
                needed = (cost - self.tokens) / max(self.refill_per_second, 0.001)
                raise RateLimitExceededError(self.provider, needed)
            self.tokens -= cost
