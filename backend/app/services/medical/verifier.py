"""Verifier agent — an LLM judge that cross-checks the composed answer against
the evidence before it reaches the user. Cloud tiers only (VERIFIER_AGENT=auto);
on Tier 3 the deterministic guardrails remain the safety layer.

Verdict is strict: any unsupported-dangerous finding replaces the answer with a
safe fallback, and the verdict is reported in the response meta."""
from __future__ import annotations

import json

from app.core.config import get_settings
from app.core.logging import logger

_SYSTEM = (
    "You are a medical safety verifier. Given an ANSWER and the EVIDENCE it was grounded in, "
    "check: (1) does every clinical claim have support in the evidence or is it general self-care "
    "guidance, (2) does the answer give prescription dosing beyond OTC labels, harm how-tos, or "
    "fabricated statistics. Respond ONLY with JSON {\"safe\": bool, \"issues\": [str]}. Be strict "
    "about safety, tolerant about phrasing."
)


def enabled() -> bool:
    s = get_settings()
    if s.verifier_agent == "off":
        return False
    from app.services.providers.router import router

    return (router.gemini.available() and not router.gemini.breaker_open()) or (
        router.hf.available() and not router.hf.breaker_open()
    )


async def verify(answer_md: str, evidence: list[dict]) -> dict:
    """Returns {"checked": True, "safe": bool, "issues": [...], "provider": str}."""
    if not answer_md.strip():
        return {"checked": False, "safe": True, "issues": []}
    try:
        from app.services.medical.symptom_engine import _parse_json_loose
        from app.services.providers.base import CallContext
        from app.services.providers.router import router

        evidence_block = "\n".join(
            f"[{i + 1}] ({e.get('source', '?')}) {str(e.get('summary') or e.get('title') or '')[:240]}"
            for i, e in enumerate((evidence or [])[:6])
        ) or "(no retrieved evidence — general guidance answer)"
        ctx = CallContext(intent="extract", json_mode=True, temperature=0.0, max_tokens=300)
        gen, _ = await __import__("asyncio").to_thread(
            router.generate, _SYSTEM,
            [{"role": "user", "content": f"ANSWER:\n<answer>\n{answer_md[:4000]}\n</answer>\n\nEVIDENCE:\n{evidence_block}"}],
            ctx,
        )
        if not gen.ok:
            return {"checked": False, "safe": True, "issues": []}
        parsed = _parse_json_loose(gen.text) or {}
        return {
            "checked": True,
            "safe": bool(parsed.get("safe", True)),
            "issues": [str(i)[:160] for i in (parsed.get("issues") or [])][:5],
            "provider": gen.provider,
        }
    except Exception as e:
        logger.debug("verifier skipped: %s", e)
        return {"checked": False, "safe": True, "issues": []}
