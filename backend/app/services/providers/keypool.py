"""API key pools — many keys per provider with automatic rotation.

Load any number of keys (GEMINI_API_KEY plus GEMINI_API_KEYS=a,b,c — same for
HF_TOKEN/HF_TOKENS, OPEN_FDA_API_KEY(S)). The pool round-robins healthy keys;
when a call hits 429/403 the key is automatically benched (quota → 1h,
rate-limit → 5 min) and the request transparently retries on the next key
without the user ever seeing an error. A benched key returns automatically
when its cooldown lapses.
"""
from __future__ import annotations

import threading
import time

from app.core.logging import logger

QUOTA_COOLDOWN = 3600.0      # 429 — per-minute or daily quota hit
RATE_COOLDOWN = 300.0        # repeated failures / auth hiccups
AUTH_COOLDOWN = 86400.0      # 401/403 invalid key — bench for the day


def mask(key: str) -> str:
    return f"…{key[-4:]}" if len(key) > 8 else "…"


class KeyPool:
    def __init__(self, keys: list[str], name: str) -> None:
        self.name = name
        self.keys: list[str] = [k.strip() for k in keys if k and k.strip()]
        self._idx = 0
        self._lock = threading.Lock()
        self.state: dict[str, dict] = {
            k: {"failures": 0, "ok_calls": 0, "cooldown_until": 0.0, "last_error": None}
            for k in self.keys
        }

    def __len__(self) -> int:
        return len(self.keys)

    def candidates(self) -> list[str]:
        """Healthy keys first (round-robin start), benched keys excluded."""
        now = time.time()
        with self._lock:
            healthy = [k for k in self.keys if self.state[k]["cooldown_until"] <= now]
            if not healthy:
                return []
            start = self._idx % len(healthy)
            self._idx += 1
            return healthy[start:] + healthy[:start]

    def mark_ok(self, key: str) -> None:
        with self._lock:
            st = self.state.get(key)
            if st:
                st["failures"] = 0
                st["cooldown_until"] = 0.0
                st["last_error"] = None
                st["ok_calls"] += 1

    def mark_fail(self, key: str, status: int | None, err: str = "") -> None:
        with self._lock:
            st = self.state.get(key)
            if not st:
                return
            st["failures"] += 1
            st["last_error"] = f"{status or 'err'}: {err[:120]}"
            if status == 429:
                cooldown = QUOTA_COOLDOWN
            elif status in (401, 403):
                cooldown = AUTH_COOLDOWN
            else:
                cooldown = RATE_COOLDOWN
            st["cooldown_until"] = time.time() + cooldown
            healthy = sum(1 for s in self.state.values() if s["cooldown_until"] <= time.time())
            logger.warning(
                "keypool[%s] benched %s for %.0fs (%s) — %d/%d keys healthy",
                self.name, mask(key), cooldown, st["last_error"], healthy, len(self.keys),
            )

    def status(self) -> dict:
        now = time.time()
        with self._lock:
            return {
                "total": len(self.keys),
                "healthy": sum(1 for s in self.state.values() if s["cooldown_until"] <= now),
                "keys": [
                    {
                        "key": mask(k),
                        "ok_calls": s["ok_calls"],
                        "failures": s["failures"],
                        "benched": s["cooldown_until"] > now,
                        "cooldown_left_s": round(max(0, s["cooldown_until"] - now)),
                        "last_error": s["last_error"],
                    }
                    for k, s in self.state.items()
                ],
            }
