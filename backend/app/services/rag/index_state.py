"""Index build state — shared by CLI, startup hook, API and the Status UI."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from app.core.config import get_settings


class IndexState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._file = Path(get_settings().data_dir) / "index_state.json"
        self._state: dict = {
            "status": "empty",  # empty | building | ready | degraded
            "phase": "",
            "source": "",
            "chunks_indexed": 0,
            "sources_done": 0,
            "sources_total": 0,
            "started_at": None,
            "finished_at": None,
            "last_error": None,
        }
        self._load()

    def _load(self) -> None:
        try:
            if self._file.exists():
                raw = json.loads(self._file.read_text())
                if raw.get("status") == "building":  # crashed mid-build
                    raw["status"] = "degraded"
                    raw["last_error"] = "previous build was interrupted"
                self._state = raw
        except Exception:
            pass

    def _persist(self) -> None:
        try:
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._state, default=str))
            tmp.replace(self._file)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._state)

    def start(self, sources_total: int) -> None:
        with self._lock:
            self._state.update(
                status="building",
                phase="starting",
                chunks_indexed=0,
                sources_done=0,
                sources_total=sources_total,
                started_at=time.time(),
                finished_at=None,
                last_error=None,
            )
            self._persist()

    def phase(self, phase: str, source: str = "") -> None:
        with self._lock:
            self._state["phase"] = phase
            if source:
                self._state["source"] = source
            self._persist()

    def progress(self, chunks: int = 0, sources_done: int = 0) -> None:
        with self._lock:
            self._state["chunks_indexed"] += chunks
            if sources_done:
                self._state["sources_done"] = sources_done
            self._persist()

    def finish(self, ok: bool, error: str | None = None) -> None:
        with self._lock:
            self._state["status"] = "ready" if ok else "degraded"
            self._state["phase"] = "done"
            self._state["finished_at"] = time.time()
            if error:
                self._state["last_error"] = error
            self._persist()


index_state = IndexState()
