"""Scheduled automation threads: nightly AI quality eval, monthly retrieval
tuning, weekly self-training preparation. All loops honor their interval env
(0 disables) and run on the single background-loop instance only."""
from __future__ import annotations

import threading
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


class SchedulerThread(threading.Thread):
    daemon = True

    def run(self) -> None:
        s = get_settings()
        eval_s = s.eval_interval_hours * 3600
        next_eval = time.time() + 90  # let boot settle
        next_tune = time.time() + 3600 * 24
        next_train = time.time() + 3600 * 24 * 7
        next_backup = time.time() + 120  # first snapshot shortly after boot
        while True:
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
            except Exception:
                logger.exception("scheduler cycle failed")
            time.sleep(60)
