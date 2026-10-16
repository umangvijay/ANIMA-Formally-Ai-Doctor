"""Runtime-editable settings stored in the DB (SettingKV) — replaces hardcoded
constants. Plan limits and retrieval parameters live here; admins change them
via the admin API and every worker picks them up on next read."""
from __future__ import annotations

import threading
import time

from sqlalchemy.orm import Session

from app.core.logging import logger
from app.db.models import SettingKV

_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()
_TTL = 30.0  # seconds


def get_setting(db: Session, key: str, default: dict) -> dict:
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < _TTL:
            return hit[1]
    try:
        row = db.query(SettingKV).filter(SettingKV.key == key).first()
        val = (row.value if row and row.value else default)
    except Exception as e:
        logger.debug("setting %s read failed: %s", key, e)
        val = default
    with _lock:
        _cache[key] = (now, val)
    return val


def set_setting(db: Session, key: str, value: dict) -> None:
    row = db.query(SettingKV).filter(SettingKV.key == key).first()
    if row:
        row.value = value
    else:
        db.add(SettingKV(key=key, value=value))
    with _lock:
        _cache.pop(key, None)


DEFAULT_PLAN_LIMITS = {
    # plan: [chats/day, reports/day]
    "free": [50, 5],
    "bloom": [10_000, 40],
    "canopy": [100_000, 1_000],
}


def plan_limits(db: Session) -> dict:
    return get_setting(db, "plan_limits", DEFAULT_PLAN_LIMITS)


DEFAULT_RETRIEVAL = {
    "k": 10,
    "mmr_lambda": 0.82,
    "kind_boost": {"knowledge": 0.14, "web": 0.07, "report": 0.05, "openfda": 0.08, "dataset": 0.0},
}


def retrieval_params(db: Session) -> dict:
    return get_setting(db, "retrieval_params", DEFAULT_RETRIEVAL)
