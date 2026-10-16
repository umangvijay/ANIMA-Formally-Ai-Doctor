"""Rate limiter — in-memory sliding window by default; fixed-window Redis
backend when REDIS_URL is set (required for multi-instance deployments)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.config import get_settings
from app.core.logging import logger


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._last_gc = time.time()

    def check(self, key: str) -> tuple[bool, int, int]:
        """Returns (allowed, remaining, retry_after_seconds)."""
        s = get_settings()
        now = time.time()
        window = 60.0
        with self._lock:
            if now - self._last_gc > 300:
                self._gc(now, window)
            dq = self._hits[key]
            while dq and dq[0] <= now - window:
                dq.popleft()
            limit = s.rate_limit_per_minute
            if len(dq) >= limit:
                retry = int(window - (now - dq[0])) + 1
                return False, 0, retry
            dq.append(now)
            return True, limit - len(dq), 0

    def _gc(self, now: float, window: float) -> None:
        stale = [k for k, v in self._hits.items() if not v or v[-1] <= now - window * 2]
        for k in stale:
            del self._hits[k]
        self._last_gc = now


class RedisRateLimiter:
    def __init__(self, url: str) -> None:
        import redis  # optional dependency

        self._r = redis.Redis.from_url(url, decode_responses=True)
        logger.info("rate limiter: Redis backend enabled")

    def check(self, key: str) -> tuple[bool, int, int]:
        s = get_settings()
        limit = s.rate_limit_per_minute
        window_key = f"rl:{key}:{int(time.time() // 60)}"
        try:
            count = self._r.incr(window_key)
            if count == 1:
                self._r.expire(window_key, 70)
            if count > limit:
                retry = 60 - int(time.time() % 60) + 1
                return False, 0, retry
            return True, limit - count, 0
        except Exception:
            # Redis down → fail open rather than block all traffic
            return True, limit, 0


def _build():
    url = get_settings().redis_url
    if url:
        try:
            return RedisRateLimiter(url)
        except Exception as e:
            logger.warning("Redis limiter unavailable (%s) — using memory", e)
    return MemoryRateLimiter()


limiter = _build()
