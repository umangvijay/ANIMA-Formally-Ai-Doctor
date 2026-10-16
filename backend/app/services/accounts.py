"""Token issuance/verification for email confirmation and password reset,
plus per-plan daily usage quotas enforced server-side."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import hmac_lookup  # reuse the keyed-hash for token storage
from app.db.models import EmailToken, UsageCounter, User

PLAN_LIMITS = {
    # plan: (chats/day, reports/day)
    "free": (50, 5),
    "bloom": (10_000, 40),
    "canopy": (100_000, 1_000),
}


def issue_token(db: Session, user_id: str, purpose: str, minutes: int) -> str:
    raw = secrets.token_urlsafe(32)
    row = EmailToken(
        user_id=user_id,
        token_hash=hashlib.sha256(raw.encode()).hexdigest(),
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=minutes),
    )
    db.add(row)
    return raw


def consume_token(db: Session, raw: str, purpose: str) -> str | None:
    """Returns the user_id if valid+unused, else None. Single-use."""
    h = hashlib.sha256(raw.encode()).hexdigest()
    row = (
        db.query(EmailToken)
        .filter(EmailToken.token_hash == h, EmailToken.purpose == purpose, EmailToken.used.is_(False))
        .first()
    )
    if row is None:
        return None
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        return None
    row.used = True
    return row.user_id


# ---------------------------------------------------------------- quotas
def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def check_quota(db: Session, user: User, kind: str) -> tuple[bool, int, int]:
    """Returns (allowed, used, limit) for 'chats' | 'reports'.

    Limits come from the DB (SettingKV plan_limits, admin-editable) with the
    in-code PLAN_LIMITS as fallback."""
    from app.services.kv import plan_limits as kv_plan_limits

    kv = kv_plan_limits(db)
    raw = kv.get(user.plan) or kv.get("free") or PLAN_LIMITS["free"]
    limits = (raw[0], raw[1]) if isinstance(raw, (list, tuple)) else (raw.get("chats", 50), raw.get("reports", 5))
    idx = 0 if kind == "chats" else 1
    limit = limits[idx]
    day = _today()
    row = db.query(UsageCounter).filter(UsageCounter.user_id == user.id, UsageCounter.day == day).first()
    used = getattr(row, kind) if row else 0
    return used < limit, used, limit


def bump_usage(db: Session, user_id: str, kind: str) -> None:
    day = _today()
    row = db.query(UsageCounter).filter(UsageCounter.user_id == user_id, UsageCounter.day == day).first()
    if not row:
        row = UsageCounter(user_id=user_id, day=day, chats=0, reports=0)
        db.add(row)
    setattr(row, kind, getattr(row, kind) + 1)


def plan_limits(user: User) -> dict:
    from app.db.database import session_scope
    from app.services.kv import plan_limits as kv_plan_limits

    with session_scope() as _db:
        kv = kv_plan_limits(_db)
    raw = kv.get(user.plan) or kv.get("free") or PLAN_LIMITS["free"]
    chats, reports = (raw[0], raw[1]) if isinstance(raw, (list, tuple)) else (raw.get("chats", 50), raw.get("reports", 5))
    day = _today()
    return {"chats": chats, "reports": reports, "day": day}
