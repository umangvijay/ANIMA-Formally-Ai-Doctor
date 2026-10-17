"""Automated backups — used by the CLI and the scheduler thread.

Copies the SQLite database and uploads into data/backups/backup_<stamp> and
prunes old snapshots beyond `keep`, so a nightly backup never fills the disk."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import logger


def run_backup(keep: int = 7) -> dict:
    s = get_settings()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest = Path(s.data_dir) / "backups" / f"backup_{stamp}"
    dest.mkdir(parents=True, exist_ok=True)

    db_file = Path(s.resolved_db_url.replace("sqlite:///", ""))
    copied = []
    if db_file.exists():
        shutil.copy2(db_file, dest / db_file.name)
        copied.append(db_file.name)
        for suffix in ("-wal", "-shm"):
            side = Path(str(db_file) + suffix)
            if side.exists():
                shutil.copy2(side, dest / (db_file.name + suffix))
    uploads = Path(s.data_dir) / "uploads"
    if uploads.exists() and any(uploads.iterdir()):
        shutil.copytree(uploads, dest / "uploads", dirs_exist_ok=True)
        copied.append("uploads/")

    # prune: keep the newest `keep` snapshots
    backup_root = Path(s.data_dir) / "backups"
    snaps = sorted(backup_root.glob("backup_*"), reverse=True)
    pruned = 0
    for old in snaps[keep:]:
        shutil.rmtree(old, ignore_errors=True)
        pruned += 1

    logger.info("backup: %s (%d pruned)", dest.name, pruned)
    return {"path": str(dest), "files": copied, "pruned": pruned}
