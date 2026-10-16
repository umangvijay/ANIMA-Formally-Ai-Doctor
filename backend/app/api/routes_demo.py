"""Anonymous demo endpoint — real dynamic AI answers on the landing page.

Strict per-IP rate limiting (in addition to the global limiter), no persistence,
history-less single-turn analysis. Uses the same engine as authenticated chat.
"""
from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.ratelimit import limiter
from app.services.medical.symptom_engine import analyze

router = APIRouter(prefix="/api/demo", tags=["demo"])


class DemoIn(BaseModel):
    message: str = Field(min_length=8, max_length=600)


# 6 demos per 5 minutes per IP
_demo_hits: dict[str, list[float]] = {}


def _demo_allowed(ip: str) -> tuple[bool, int]:
    now = time.time()
    # prune stale IPs so the table cannot grow without bound under bot traffic
    if len(_demo_hits) > 4096:
        for stale_ip in [k for k, v in _demo_hits.items() if not v or now - v[-1] > 300]:
            del _demo_hits[stale_ip]
    hits = [t for t in _demo_hits.get(ip, []) if now - t < 300]
    _demo_hits[ip] = hits
    if len(hits) >= 6:
        return False, int(300 - (now - hits[0])) + 1
    hits.append(now)
    return True, 0


@router.post("/analyze")
async def demo_analyze(body: DemoIn, request: Request):
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "unknown"
    )
    allowed, retry = _demo_allowed(ip)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"error": {"code": "rate_limited", "message": f"Demo limit reached — create a free account to continue. Retry in {retry}s."}},
        )
    result = await analyze(body.message)
    return {
        "answer_md": result.answer_md,
        "sections": result.sections,
        "triage": result.triage,
        "evidence": result.evidence[:4],
        "model": result.model,
        "disclaimer": result.disclaimer,
        "emergency": result.emergency,
    }
