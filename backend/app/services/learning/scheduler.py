"""Scheduled automation threads: nightly AI quality eval, monthly retrieval
tuning, weekly self-training preparation. All loops honor their interval env
(0 disables) and run on the single background-loop instance only."""
from __future__ import annotations

from app.services.learning.worker import BackgroundWorker
import time

from app.core.config import get_settings
from app.core.logging import logger


def _run_eval() -> None:
    import asyncio

    from app.db.database import session_scope
    from app.services.learning.eval_harness import run_suite

    with session_scope() as db:
        pass  # warm engine
    summary = asyncio.run(run_suite())
    logger.info("scheduled eval: %.3f over %d cases", summary["avg_score"], summary["cases"])


def _run_tune() -> None:
    import asyncio

    from app.db.database import session_scope
    from app.services.learning.retrieval_tuner import tune

    with session_scope() as db:
        result = asyncio.run(tune(db, quick=True))
    logger.info("scheduled tune: improved=%s best=%.3f", result.get("improved"), result.get("best_score", 0))


def _run_email_digest() -> None:
    """Weekly 'your week in health' email for active users (SMTP required)."""
    import json as _json

    from app.core.crypto import decrypt
    from app.db.database import session_scope
    from app.db.models import DailyCheckIn as C
    from app.db.models import Report as R
    from app.db.models import User
    from app.services.email_service import send_email

    with session_scope() as db:
        users = db.query(User).filter(User.is_active.is_(True)).limit(500).all()
        sent = 0
        for u in users:
            reports = db.query(R).filter(R.user_id == u.id).count()
            checkins = db.query(C).filter(C.user_id == u.id).count()
            if reports == 0 and checkins == 0:
                continue
            latest = db.query(R).filter(R.user_id == u.id).order_by(R.created_at.desc()).first()
            flagged = []
            if latest:
                try:
                    analysis = _json.loads(decrypt(latest.analysis_json_enc) or "{}")
                    flagged = [x.get("parameter", "") for x in (analysis.get("abnormal_focus") or [])[:3]]
                except _json.JSONDecodeError:
                    pass
            html = (
                "<h2 style='font-family:Georgia,serif'>Your week in health</h2>"
                f"<p>You have <b>{reports}</b> report(s) on file"
                + (f" and <b>{checkins}</b> check-in(s)" if checkins else "")
                + ".</p>"
                + (f"<p>Last flagged values: <b>{', '.join(flagged)}</b></p>" if flagged else "<p>Nothing flagged — nice.</p>")
                + "<p style='color:#666'>AI-generated, informational only — always confirm with a clinician.</p>"
            )
            if send_email(decrypt(u.email) or "", "Your week in health — Auscula", html):
                sent += 1
    print(f"email digest sent to {sent} users")


def _run_backup() -> None:
    from app.services.backup import run_backup

    run_backup(keep=7)


def _run_train() -> None:
    import asyncio

    from app.db.database import session_scope
    from app.services.learning.trainer import run_pipeline

    with session_scope() as db:
        result = asyncio.run(run_pipeline(db, dry_run=True))
    logger.info("scheduled train prep: %s", result.get("status"))


class SchedulerThread(BackgroundWorker):
    daemon = True

    def run(self) -> None:
        s = get_settings()
        eval_s = s.eval_interval_hours * 3600
        next_eval = time.time() + 90  # let boot settle
        next_tune = time.time() + 3600 * 24
        next_train = time.time() + 3600 * 24 * 7
        next_backup = time.time() + 120  # first snapshot shortly after boot
        next_digest = time.time() + 3600 * 24 * 7
        while not self.stopping.is_set():
            now = time.time()
            try:
                if eval_s > 0 and now >= next_eval:
                    next_eval = now + eval_s
                    _run_eval()
                if now >= next_tune:
                    next_tune = now + 3600 * 24 * 30
                    _run_tune()
                if now >= next_train:
                    next_train = now + 3600 * 24 * 7
                    _run_train()
                if now >= next_backup:
                    next_backup = now + 3600 * 24
                    _run_backup()
                if now >= next_digest:
                    next_digest = now + 3600 * 24 * 7
                    _run_email_digest()
            except Exception:
                logger.exception("scheduler cycle failed")
            self.stopping.wait(max(1, 60))
