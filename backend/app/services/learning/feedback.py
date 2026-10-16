"""RLHF-style feedback loop.

- Thumbs up/down on assistant messages becomes a reward signal for the bandit
  (provider routing RL) and per-provider EWMA stats.
- Feedback pairs are exported as DPO-style preference pairs for offline
  fine-tuning pipelines.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.models import ChatMessage, Feedback
from app.services.learning.bandit import bandit, feature_vector
from app.services.providers.router import router


def record_feedback(db: Session, user_id: str, message_id: str, rating: int, reason: str = "") -> dict:
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id, ChatMessage.user_id == user_id).first()
    if not msg:
        return {"ok": False, "error": "message not found"}
    meta = msg.meta_json or {}
    model_info = meta.get("model") or {}
    fb = Feedback(
        user_id=user_id,
        message_id=message_id,
        intent=meta.get("intent", "chat"),
        provider=model_info.get("provider", ""),
        model=model_info.get("model", ""),
        rating=1 if rating >= 0 else -1,
        reason=reason[:500],
    )
    db.add(fb)

    # prompt-version A/B: user rating is the reward for the prompt arm that served this answer
    try:
        from app.services.learning.prompt_bandit import prompt_bandit

        arm = meta.get("prompt_arm")
        if arm:
            prompt_bandit.update(db, arm, prompt_bandit.reward_from_rating(rating))
    except Exception:
        pass

    # reward the bandit arm that produced this answer
    arm = model_info.get("provider", "")
    features = meta.get("bandit_features")
    reward = 1.0 if rating >= 0 else 0.0
    if arm in ("gemini", "vertex", "hf", "local"):
        try:
            if features and len(features) == 9:
                import numpy as np

                x = np.array(features, dtype=float)
            else:
                x = feature_vector("chat", False, False, False, 400, time.localtime().tm_hour)
            # amplify: feedback is a strong signal — drives posterior + cooldowns
            shaped = 0.9 * reward + 0.1 * bandit.stats.get(arm, {}).get("ewma_reward", 0.5)
            bandit.update(arm, x, shaped, user_feedback=True)
            stats = router.providers[arm].status()
            logger.info("feedback applied", extra={"component": arm, "latency_ms": stats.get("consecutive_failures")})
        except Exception as e:
            logger.debug("bandit feedback update failed: %s", e)
    return {"ok": True, "provider": arm, "reward": reward}


def export_dpo_pairs(db: Session) -> dict:
    """Build DPO-style (prompt, chosen, rejected) pairs from contrasting feedback."""
    out_dir = Path(get_settings().data_dir) / "dpo"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = db.query(Feedback).order_by(Feedback.created_at.desc()).limit(2000).all()
    by_msg: dict[str, list[Feedback]] = {}
    for r in rows:
        by_msg.setdefault(r.message_id, []).append(r)
    pairs = []
    for message_id, fbs in by_msg.items():
        pos = [f for f in fbs if f.rating > 0]
        neg = [f for f in fbs if f.rating < 0]
        if pos and neg:
            pairs.append(
                {
                    "message_id": message_id,
                    "provider": fbs[0].provider,
                    "prompt_ref": message_id,
                    "chosen_score": 1,
                    "rejected_score": -1,
                    "reasons": [f.reason for f in fbs if f.reason],
                }
            )
    path = out_dir / f"dpo_pairs_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    with path.open("w") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    return {"pairs": len(pairs), "path": str(path)}


class FeedbackSummarizer(threading.Thread):
    """Periodically logs learning health (kept lightweight; runs every 10 min)."""

    daemon = True

    def run(self) -> None:
        while True:
            time.sleep(600)
            try:
                stats = bandit.stats_view()
                logger.info("bandit stats: %s", json.dumps(stats), extra={"component": "rl"})
            except Exception:
                pass
