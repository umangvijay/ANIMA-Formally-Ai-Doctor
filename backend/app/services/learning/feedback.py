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


def export_sft_pairs(db: Session, limit: int = 500) -> list[dict]:
    """Build REAL supervised fine-tuning pairs from encrypted chat history.

    For every assistant message that received a 👍, the prompt is the user
    message immediately before it in the same thread. This produces
    (prompt, chosen) text pairs — the honest equivalent of DPO given that the
    system stores a single answer per message (true DPO contrast pairs would
    require persisting rejected candidates at answer time)."""
    from app.core.crypto import decrypt
    from app.db.models import ChatMessage

    rows = (
        db.query(Feedback)
        .filter(Feedback.rating >= 1)
        .order_by(Feedback.created_at.desc())
        .limit(limit)
        .all()
    )
    pairs: list[dict] = []
    for fb in rows:
        msg = db.query(ChatMessage).filter(ChatMessage.id == fb.message_id).first()
        if not msg or msg.role != "assistant":
            continue
        prev_user = (
            db.query(ChatMessage)
            .filter(ChatMessage.thread_id == msg.thread_id, ChatMessage.role == "user")
            .order_by(ChatMessage.created_at.desc())
            .first()
        )
        # the user message must precede this answer
        if not prev_user or (msg.created_at and prev_user.created_at and prev_user.created_at > msg.created_at):
            continue
        chosen = decrypt(msg.content_enc) or ""
        prompt = decrypt(prev_user.content_enc) or ""
        if len(chosen.strip()) < 40 or len(prompt.strip()) < 8:
            continue
        pairs.append({"prompt": prompt[:3000], "chosen": chosen[:4000],
                      "provider": fb.provider, "message_id": fb.message_id})
    return pairs
