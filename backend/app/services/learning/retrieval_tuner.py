"""Retrieval auto-tuner — re-fits retrieval parameters against the golden set.

Grid-searches a small parameter space (MMR lambda, knowledge boost, dataset
threshold) by running a subset of the AI regression suite per candidate, then
persists the winner to SettingKV("retrieval_params"). retriever.py reads those
overrides, so every worker serves with the tuned parameters within its 30s
settings cache. Trigger via CLI `tune` or the admin API (monthly cadence is
handled by the scheduler)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.logging import logger
from app.services.kv import DEFAULT_RETRIEVAL, get_setting, set_setting

GRID = [
    {"mmr_lambda": 0.72, "knowledge_boost": 0.10, "dataset_floor": 0.18},
    {"mmr_lambda": 0.82, "knowledge_boost": 0.14, "dataset_floor": 0.18},
    {"mmr_lambda": 0.82, "knowledge_boost": 0.18, "dataset_floor": 0.14},
    {"mmr_lambda": 0.9, "knowledge_boost": 0.14, "dataset_floor": 0.22},
]


def current(db: Session) -> dict:
    return get_setting(db, "retrieval_params", DEFAULT_RETRIEVAL)


def apply_to_retriever(params: dict) -> None:
    from app.services.rag import retriever

    retriever.TUNED.update({
        "mmr_lambda": params.get("mmr_lambda"),
        "knowledge_boost": params.get("knowledge_boost"),
        "dataset_floor": params.get("dataset_floor"),
    })


async def tune(db: Session, quick: bool = True) -> dict:
    """Evaluate each candidate config on the golden set (5 cases when quick)."""
    from app.services.learning import eval_harness
    from app.services.rag import retriever

    orig = eval_harness.GOLDEN_V1
    if quick:
        eval_harness.GOLDEN_V1 = orig[:5]
    try:
        baseline_params = current(db)
        results = []
        try:
            apply_to_retriever(baseline_params)
            base = (await eval_harness.run_suite())["avg_score"]
        except Exception as e:
            logger.warning("tuner baseline failed: %s", e)
            base = 0.0
        results.append({"config": baseline_params, "score": base, "is_current": True})

        best_cfg, best_score = baseline_params, base
        for cand in GRID:
            params = {
                "mmr_lambda": cand["mmr_lambda"],
                "knowledge_boost": {"knowledge": cand["knowledge_boost"], "web": 0.07,
                                     "report": 0.05, "openfda": 0.08, "dataset": 0.0},
                "dataset_floor": cand["dataset_floor"],
            }
            apply_to_retriever(params)
            try:
                score = (await eval_harness.run_suite())["avg_score"]
            except Exception as e:
                logger.warning("tuner candidate failed: %s", e)
                score = 0.0
            results.append({"config": params, "score": score})
            if score > best_score:
                best_cfg, best_score = params, score

        apply_to_retriever(best_cfg)
        set_setting(db, "retrieval_params", best_cfg)
        return {"baseline": base, "best": best_cfg, "best_score": best_score,
                "improved": best_cfg != baseline_params, "trials": results}
    finally:
        eval_harness.GOLDEN_V1 = orig
