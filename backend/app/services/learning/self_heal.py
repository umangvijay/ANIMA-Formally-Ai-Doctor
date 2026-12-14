"""Self-healing loop.

A monitor thread checks every HEAL_INTERVAL_SECONDS:
  - vector index integrity (count matches mirrored KnowledgeChunk rows, test query works)
  - database writability
  - disk space for data dir
  - provider breakers (auto-reset after cooldown happens in base.Provider)
  - embedding backend liveness

Failures trigger automatic repair where possible (rebuild the collection from
the KnowledgeChunk mirror, re-open DB) and always leave a HealthEvent trail
surfaced on the Status page and /api/system/health.
"""
from __future__ import annotations

import copy
import threading
import shutil
from app.services.learning.worker import BackgroundWorker
import time
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import logger
from app.db.database import init_db, session_scope
from app.db.models import HealthEvent, KnowledgeChunk
from app.services.rag import store


_snapshot_lock = threading.Lock()
_last_report: dict | None = None


def health_snapshot() -> dict:
    """Read the last completed check without writes, pruning, or repairs."""
    with _snapshot_lock:
        return copy.deepcopy(_last_report) if _last_report is not None else {"ts": None, "checks": {}, "healthy": None, "repaired": []}


def _log(component: str, level: str, event: str, detail: str = "", auto_repaired: bool = False, resolved: bool = True):
    with session_scope() as db:
        db.add(HealthEvent(component=component, level=level, event=event, detail=detail[:1000],
                           auto_repaired=auto_repaired, resolved=resolved))
    logger.info("[%s] %s: %s (%s)", level, component, event, detail[:120], extra={"component": component})


def check_and_repair() -> dict:
    s = get_settings()
    report: dict = {"ts": time.time(), "checks": {}, "repaired": []}

    # 1) DB writability
    try:
        with session_scope() as db:
            db.add(HealthEvent(component="monitor", level="info", event="heartbeat", detail="periodic check", resolved=True))
        report["checks"]["database"] = "ok"
    except Exception as e:
        report["checks"]["database"] = f"fail: {e}"
        try:
            init_db()
            report["repaired"].append("database re-initialized")
            _log("monitor", "warning", "database re-initialized", str(e)[:200], auto_repaired=True)
        except Exception as e2:
            _log("monitor", "error", "database unrecoverable", str(e2)[:200])

    # 2) Vector index integrity
    try:
        mirrored = 0
        with session_scope() as db:
            mirrored = db.query(KnowledgeChunk.id).count()
        vector_count = store.count()
        # sanity probe
        if vector_count:
            store.query("health probe", k=1)
        drift = abs(vector_count - mirrored)
        if vector_count == 0 and mirrored > 0:
            n = _rebuild_index_from_mirror()
            report["checks"]["vector_index"] = "repaired"
            report["repaired"].append(f"vector store rebuilt from mirror ({n} docs)")
            _log("index", "warning", "vector store rebuilt from mirror", f"{n} docs", auto_repaired=True)
        elif drift > max(20, 0.15 * max(1, mirrored)):
            n = _rebuild_index_from_mirror()
            report["repaired"].append(f"index drift repaired ({vector_count} vs {mirrored})")
            _log("index", "warning", "index drift repaired", f"vector={vector_count} mirror={mirrored}", auto_repaired=True)
            report["checks"]["vector_index"] = "repaired"
        else:
            report["checks"]["vector_index"] = f"ok ({vector_count})"
    except Exception as e:
        report["checks"]["vector_index"] = f"fail: {e}"
        _log("index", "error", "vector index check failed", str(e)[:200])

    # 3) Disk space
    try:
        usage = shutil.disk_usage(s.data_dir)
        free_gb = usage.free / 1e9
        report["checks"]["disk_free_gb"] = round(free_gb, 2)
        if free_gb < 1.0:
            # prune old upload files beyond newest 200
            _prune_uploads()
            report["repaired"].append("pruned old uploads (low disk)")
            _log("storage", "warning", "low disk — uploads pruned", f"{free_gb:.2f}GB free", auto_repaired=True)
    except Exception as e:
        report["checks"]["disk_free_gb"] = f"fail: {e}"

    # 3.5) prune empty chat threads (crashed sessions) older than a day
    try:
        from datetime import timedelta as _td

        cutoff = datetime.now(timezone.utc) - _td(days=1)
        with session_scope() as db:
            from app.db.models import ChatMessage as _CM
            from app.db.models import ChatThread as _CT

            empties = [
                th.id for th in db.query(_CT).filter(_CT.created_at < cutoff).all()
                if not db.query(_CM.id).filter(_CM.thread_id == th.id).first()
            ]
            if empties:
                db.query(_CT).filter(_CT.id.in_(empties)).delete(synchronize_session=False)
                report["repaired"].append(f"pruned {len(empties)} empty threads")
    except Exception as e:
        logger.debug("thread prune failed: %s", e)

    # 4) Providers
    from app.services.providers.router import router as tier_router

    report["checks"]["providers"] = {
        name: {"available": p.available(), "breaker_open": p.breaker_open()}
        for name, p in tier_router.providers.items()
    }

    report["healthy"] = all(
        not str(v).startswith("fail") for v in report["checks"].values() if isinstance(v, str)
    )
    global _last_report
    with _snapshot_lock:
        _last_report = copy.deepcopy(report)
    return report


def _rebuild_index_from_mirror() -> int:
    """The KnowledgeChunk mirror lets us rebuild embeddings without refetching sources."""
    from app.services.rag import store as st

    st.reset_collection()
    buffer: list[dict] = []
    rebuilt = 0
    with session_scope() as db:
        rows = db.query(KnowledgeChunk).yield_per(200)
        for row in rows:
            buffer.append(
                {
                    "id": row.doc_key,
                    "text": row.content,
                    "metadata": {
                        "source": row.source,
                        "kind": row.kind,
                        "title": row.title,
                        "url": row.url,
                        "ingested_at": row.created_at.timestamp() if row.created_at else time.time(),
                    },
                }
            )
            if len(buffer) >= 128:
                st.upsert_chunks(buffer)
                rebuilt += len(buffer)
                buffer = []
    if buffer:
        st.upsert_chunks(buffer)
        rebuilt += len(buffer)
    return rebuilt


def _prune_uploads(keep: int = 200) -> None:
    uploads = Path(get_settings().data_dir) / "uploads"
    if not uploads.exists():
        return
    files = sorted(uploads.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in files[keep:]:
        try:
            stale.unlink()
        except OSError:
            pass


class MonitorThread(BackgroundWorker):
    daemon = True

    def run(self) -> None:
        interval = get_settings().heal_interval_seconds
        if self.stopping.wait(15):
            return
        while not self.stopping.is_set():
            try:
                check_and_repair()
            except Exception:
                logger.exception("self-heal cycle failed")
            self.stopping.wait(max(1, interval))


def bootstrap_event() -> None:
    _log("system", "info", "monitor started",
         detail=f"boot {datetime.now(timezone.utc).isoformat()}")
