"""TierRouter — the tiered fallback brain.

Tier policy (per product spec):
  T1  Gemini + HuggingFace + OpenFDA + local   (primary: gemini)
  T2  HuggingFace + OpenFDA + local            (primary: hf)     — when Gemini
      is missing or its quota is exhausted
  T3  OpenFDA + local                          (primary: local)  — when HF is
      also missing/exhausted

The bandit orders candidates inside the available tier; the circuit breaker
demotes providers that keep failing; every call reports a reward back to the
bandit. OpenFDA and web evidence run alongside the LLM call (they are
*evidence* services, not fallbacks).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from app.core.logging import logger
from app.services.learning.bandit import bandit, feature_vector
from app.services.providers.base import BaseProvider, CallContext, Generated
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.hf_provider import HFProvider
from app.services.providers.local_provider import LocalProvider


@dataclass
class RoutingDecision:
    order: list[str]
    tier: int
    reason: str


class TierRouter:
    def __init__(self) -> None:
        self.gemini = GeminiProvider()
        from app.services.providers.vertex_provider import VertexProvider

        self.vertex = VertexProvider()
        self.hf = HFProvider()
        self.local = LocalProvider()
        self.providers: dict[str, BaseProvider] = {
            "gemini": self.gemini,
            "vertex": self.vertex,
            "hf": self.hf,
            "local": self.local,
        }
        self.calls: dict[str, dict] = {k: {"total": 0, "ok": 0, "fail": 0, "latency_sum": 0} for k in self.providers}

    # ------------------------------------------------------------------
    def _eligible(self, ctx: CallContext) -> list[str]:
        order = ["gemini", "vertex", "hf", "local"]
        out = []
        for name in order:
            p = self.providers[name]
            if not p.available():
                continue
            if p.breaker_open():
                continue
            if ctx.has_image and not p.supports_vision and name != "local":
                # vision-capable only, but keep local as last resort
                continue
            out.append(name)
        if "local" not in out:
            out.append("local")  # absolute safety net
        return out

    def decide(self, ctx: CallContext) -> RoutingDecision:
        eligible = self._eligible(ctx)
        x = feature_vector(ctx.intent, ctx.has_image, ctx.has_drug, ctx.is_emergency, ctx.prompt_chars, ctx.hour)
        chosen = bandit.select(eligible, x)
        rest = [a for a in eligible if a != chosen]
        order = [chosen, *rest]
        tier = self.providers[chosen].tier if chosen in self.providers else 3
        if not self.gemini.available() and not self.hf.available():
            tier = 3
        elif not self.gemini.available():
            tier = min(tier, 2) if chosen != "gemini" else tier
        reason = "bandit"
        if len(eligible) == 1:
            reason = "only_local_available"
        elif self.gemini.breaker_open():
            reason = "gemini_breaker_open"
        return RoutingDecision(order=order, tier=tier, reason=reason)

    # ------------------------------------------------------------------
    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> tuple[Generated, RoutingDecision]:
        decision = self.decide(ctx)
        last: Generated | None = None
        for name in decision.order:
            p = self.providers[name]
            self.calls[name]["total"] += 1
            gen = p.generate(system, messages, ctx)
            self.calls[name]["latency_sum"] += gen.latency_ms
            if gen.ok:
                self.calls[name]["ok"] += 1
                p.record_success()
                reward = self._reward(gen)
                self._learn(name, ctx, reward)
                gen.meta = {"routing": decision.__dict__, "reward": reward}  # type: ignore[attr-defined]
                return gen, decision
            self.calls[name]["fail"] += 1
            p.record_failure(gen.error or "failed")
            self._learn(name, ctx, 0.0)
            last = gen
            logger.warning("provider %s failed: %s — falling through", name, gen.error)
        assert last is not None
        return last, decision

    def generate_vision(self, system: str, prompt: str, image_b64: str, mime: str, ctx: CallContext) -> tuple[Generated, RoutingDecision]:
        decision = self.decide(ctx)
        last: Generated | None = None
        for name in decision.order:
            p = self.providers[name]
            self.calls[name]["total"] += 1
            try:
                gen = p.generate_vision(system, prompt, image_b64, mime, ctx)
            except Exception as e:
                gen = Generated("", p.name, "", p.tier, 0, error=str(e)[:200])
            if gen.ok:
                self.calls[name]["ok"] += 1
                self._learn(name, ctx, self._reward(gen))
                gen.meta = {"routing": decision.__dict__}  # type: ignore[attr-defined]
                return gen, decision
            self.calls[name]["fail"] += 1
            self._learn(name, ctx, 0.0)
            last = gen
        assert last is not None
        return last, decision

    def stream(self, system: str, messages: list[dict], ctx: CallContext):
        """Yield (provider_name, delta). Raises if every streaming provider fails.

        Failover only happens BEFORE any delta has been yielded — once partial
        content reached the user, failing over would concatenate two answers,
        so the error is raised and the caller decides how to finish."""
        decision = self.decide(ctx)
        for name in decision.order:
            p = self.providers[name]
            if not p.supports_stream:
                continue
            self.calls[name]["total"] += 1
            yielded = False
            try:
                first = True
                for delta in p.stream(system, messages, ctx):
                    if first:
                        self._learn(name, ctx, 0.8)  # streaming started
                        first = False
                    yielded = True
                    yield name, delta
                self.calls[name]["ok"] += 1
                return
            except Exception as e:
                self.calls[name]["fail"] += 1
                p.record_failure(str(e)[:200])
                logger.warning("stream via %s failed: %s", name, e)
                if yielded:
                    raise
                continue
        raise RuntimeError("all streaming providers failed")

    # ------------------------------------------------------------------
    @staticmethod
    def _reward(gen: Generated) -> float:
        speed = 1.0 if gen.latency_ms < 4000 else (0.6 if gen.latency_ms < 12000 else 0.3)
        length = 1.0 if len(gen.text) > 200 else 0.5
        return round(0.6 * 1.0 + 0.25 * speed + 0.15 * length, 3)

    def _learn(self, arm: str, ctx: CallContext, reward: float) -> None:
        try:
            x = feature_vector(ctx.intent, ctx.has_image, ctx.has_drug, ctx.is_emergency, ctx.prompt_chars, ctx.hour)
            bandit.update(arm, x, reward)
        except Exception as e:
            logger.debug("bandit update failed: %s", e)

    def status(self) -> dict:
        tier1 = self.gemini.available() or self.vertex.available()
        tier2 = self.hf.available()
        active = 1 if tier1 else (2 if tier2 else 3)
        serving = next(
            (name for name in ("gemini", "vertex", "hf", "local") if self.providers[name].available()),
            "local",
        )
        return {
            "active_tier": active,
            "serving_provider": serving,
            "tier_definition": {
                1: "Gemini/Vertex + HuggingFace + OpenFDA + local",
                2: "HuggingFace + OpenFDA + local",
                3: "OpenFDA + local",
            },
            "providers": [p.status() for p in self.providers.values()],
            "calls": self.calls,
            "bandit": bandit.stats_view(),
        }


router = TierRouter()
