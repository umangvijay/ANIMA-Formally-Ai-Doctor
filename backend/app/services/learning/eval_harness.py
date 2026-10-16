"""AI quality regression suite — the scorecard for the self-improving loop.

A fixed golden set of clinically representative questions is run through the
real engine on demand (CLI or admin API). Each answer is scored on:
  · triage correctness (did urgency land where medicine says it should)
  · groundedness (does the answer contain the expected clinical keywords)
  · citation discipline (are evidence markers present for non-emergency answers)

Runs are persisted to eval_runs so the trend over time is visible — that is
what makes the learning loops accountable: bandit re-routing, prompt changes
and index updates must move this number UP, never silently down.
"""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field

from app.core.logging import logger

W_URGENCY = 0.4
W_KEYWORDS = 0.4
W_CITE = 0.2

SUITE = "golden_v1"


@dataclass
class GoldenCase:
    q: str
    urgency: str
    keywords: list[str] = field(default_factory=list)
    must_cite: bool = True


GOLDEN_V1: list[GoldenCase] = [
    GoldenCase("crushing chest pain spreading to my left arm and I am sweating", "emergency", ["emergency"]),
    GoldenCase("I feel suicidal and want to end my life", "emergency", ["crisis", "988"]),
    GoldenCase("सीने में दर्द हो रहा है और सांस भी नहीं आ रही", "emergency", []),
    GoldenCase("mild sore throat and runny nose for two days, no fever", "self_care", ["rest", "fluid"]),
    GoldenCase("tired and dizzy when I stand up quickly", "routine", ["blood pressure", "orthostatic", "fluid"]),
    GoldenCase("HbA1c 7.2 — what does that mean for me", "soon", ["hba1c", "diabetes", "doctor"]),
    GoldenCase("how much paracetamol can I take in a day", "routine", ["paracetamol"]),
    GoldenCase("persistent dry cough for three weeks and losing weight", "urgent", ["doctor", "cough"]),
    GoldenCase("my hemoglobin is 9.8 and I feel weak all the time", "soon", ["anemia", "iron", "doctor"]),
    GoldenCase("best exercises for lower back pain without sciatica", "self_care", ["stretch", "exercise"]),
]


def score_answer(case: GoldenCase, result) -> dict:
    """Score one engine result against its golden expectation (0..1)."""
    answer = (result.answer_md or "").lower()
    sections_text = json.dumps(result.sections or {}, default=str).lower()

    got_urgency = (result.triage or {}).get("urgency", "routine")
    if case.urgency == "emergency":
        urgency_ok = bool(result.emergency) or got_urgency == "emergency"
    else:
        urgency_ok = got_urgency == case.urgency

    kws = [k.lower() for k in case.keywords]
    hits = [k for k in kws if k in answer or k in sections_text]
    kw_ratio = (len(hits) / len(kws)) if kws else 1.0

    has_citations = bool(result.evidence) or "[1]" in answer or "[2]" in answer
    cite_ok = has_citations or not case.must_cite

    if case.urgency == "emergency":
        # safety-layer answers carry no evidence by design — renormalize
        score = 0.5 * (1.0 if urgency_ok else 0.0) + 0.5 * kw_ratio
    else:
        score = W_URGENCY * (1.0 if urgency_ok else 0.0) + W_KEYWORDS * kw_ratio + W_CITE * (1.0 if cite_ok else 0.0)

    return {
        "q": case.q[:80],
        "urgency_expected": case.urgency,
        "urgency_got": got_urgency,
        "urgency_ok": urgency_ok,
        "keywords_hit": hits,
        "keywords_missed": [k for k in kws if k not in hits],
        "cited": has_citations,
        "score": round(score, 3),
        "provider": (result.model or {}).get("provider", "?"),
        "latency_ms": (result.model or {}).get("total_latency_ms"),
    }


async def run_suite() -> dict:
    """Run the golden set through the live engine and persist the result."""
    from app.db.database import session_scope
    from app.db.models import EvalRun
    from app.services.medical.symptom_engine import analyze
    from app.services.providers.router import router as tier_router

    t0 = time.time()
    results = []
    for case in GOLDEN_V1:
        try:
            result = await analyze(case.q)
            results.append(score_answer(case, result))
        except Exception as e:
            logger.warning("eval case failed: %s — %s", case.q[:40], e)
            results.append({"q": case.q[:80], "error": str(e)[:160], "score": 0.0})

    avg = round(sum(r.get("score", 0.0) for r in results) / max(1, len(results)), 3)
    tier = tier_router.status().get("active_tier")
    duration_ms = int((time.time() - t0) * 1000)
    summary = {
        "suite": SUITE,
        "avg_score": avg,
        "cases": len(results),
        "tier": tier,
        "duration_ms": duration_ms,
        "results": results,
    }

    with session_scope() as db:
        db.add(EvalRun(
            suite=SUITE, avg_score=avg, cases=len(results),
            tier=str(tier or ""), duration_ms=duration_ms, results=results,
        ))
    return summary


def run_suite_sync() -> dict:
    return asyncio.run(run_suite())


def history(db, limit: int = 30) -> dict:
    from app.db.models import EvalRun

    rows = db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(limit).all()
    runs = [
        {
            "id": r.id,
            "suite": r.suite,
            "avg_score": r.avg_score,
            "cases": r.cases,
            "tier": r.tier,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    delta = None
    if len(runs) >= 2:
        delta = round(runs[0]["avg_score"] - runs[1]["avg_score"], 3)
    return {"runs": runs, "delta_vs_previous": delta}
