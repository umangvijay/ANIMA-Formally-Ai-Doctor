"""Provider abstraction shared by all tiers."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Generated:
    text: str
    provider: str
    model: str
    tier: int
    latency_ms: int
    finish_reason: str = "stop"
    json_mode: bool = False
    error: str | None = None

    @property
    def ok(self) -> bool:
        return bool(self.text) and self.error is None


@dataclass
class CallContext:
    """Features describing the call — used by the bandit and for rewards."""
    intent: str = "chat"            # chat | report | extract | summarize | vision
    has_image: bool = False
    has_drug: bool = False
    is_emergency: bool = False
    prompt_chars: int = 0
    hour: int = 12
    json_mode: bool = False
    max_tokens: int = 2048
    temperature: float = 0.4
    meta: dict = field(default_factory=dict)


class ProviderError(Exception):
    pass


class BaseProvider(ABC):
    name: str = "base"
    tier: int = 9
    supports_vision: bool = False
    supports_json: bool = False
    supports_stream: bool = False

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> Generated: ...

    def generate_vision(self, system: str, prompt: str, image_b64: str, mime: str, ctx: CallContext) -> Generated:
        raise ProviderError(f"{self.name} does not support vision")

    def stream(self, system: str, messages: list[dict], ctx: CallContext):
        """Yield text deltas. Default: single delta from generate()."""
        gen = self.generate(system, messages, ctx)
        if gen.ok:
            yield gen.text
        else:
            raise ProviderError(gen.error or f"{self.name} generation failed")

    # ---- circuit breaker plumbing (shared) ----
    def __init__(self) -> None:
        self.failures = 0
        self.opened_at: float | None = None
        self.last_error: str | None = None
        self.last_success_ts: float | None = None

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None
        self.last_success_ts = time.time()

    def record_failure(self, err: str) -> None:
        from app.core.config import get_settings

        self.failures += 1
        self.last_error = err[:300]
        if self.failures >= get_settings().breaker_failure_threshold:
            self.opened_at = time.time()

    def breaker_open(self) -> bool:
        if self.opened_at is None:
            return False
        cooldown = __import__("app.core.config", fromlist=["get_settings"]).get_settings().breaker_cooldown_seconds
        if time.time() - self.opened_at >= cooldown:
            self.opened_at = None  # half-open: allow a probe
            return False
        return True

    def status(self) -> dict:
        return {
            "provider": self.name,
            "tier": self.tier,
            "available": self.available(),
            "breaker_open": self.opened_at is not None,
            "consecutive_failures": self.failures,
            "last_error": self.last_error,
            "last_success_ts": self.last_success_ts,
            "supports_vision": self.supports_vision,
            "supports_stream": self.supports_stream,
        }
