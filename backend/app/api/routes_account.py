"""Account security & personal-data routes: 2FA (TOTP), active sessions,
report sharing links, daily check-ins, notifications, developer API keys,
the personal summary and the appointment pack."""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.crypto import decrypt, hmac_lookup
from app.core.errors import ApiError, NotFoundError
from app.core.totp import new_secret, otpauth_url, verify as totp_verify
from app.db.models import (AuditLog, DailyCheckIn, Notification, Report,
                           ShareLink, TwoFactor, User)
from app.db.database import get_db

router = APIRouter(tags=["account"])


# ---------------------------------------------------------------- 2FA
class TwoFactorInit(BaseModel):
    pass


@router.post("/api/account/2fa/init")
def two_factor_init(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import TwoFactor

    if user.two_factor_enabled:
        raise ApiError(400, "already_enabled", "Two-factor is already active")
    secret = new_secret()
    row = db.query(TwoFactor).filter(TwoFactor.user_id == user.id).first()
    email = decrypt(user.email) or ""
    if row:
        row.secret, row.confirmed = secret, False
    else:
        db.add(TwoFactor(user_id=user.id, secret=secret, confirmed=False))
    db.commit()
    return {"secret": secret, "otpauth": otpauth_url(secret, email)}


class TwoFactorConfirm(BaseModel):
    code: str


@router.post("/api/account/2fa/confirm")
def two_factor_confirm(body: TwoFactorConfirm, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import TwoFactor

    row = db.query(TwoFactor).filter(TwoFactor.user_id == user.id).first()
    if not row:
        raise NotFoundError("Enrolment")
    if not totp_verify(row.secret, body.code):
        raise ApiError(400, "bad_code", "That code is not valid — try the next one.")
    row.confirmed = True
    user.two_factor_enabled = True
    db.add(AuditLog(user_id=user.id, action="2fa_enabled", ip="", detail="totp"))
    db.commit()
    return {"ok": True}


class TwoFactorDisable(BaseModel):
    code: str


@router.post("/api/account/2fa/disable")
def two_factor_disable(body: TwoFactorDisable, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import TwoFactor

    if not user.two_factor_enabled:
        raise ApiError(400, "not_enabled", "Two-factor is not active")
    row = db.query(TwoFactor).filter(TwoFactor.user_id == user.id).first()
    if not row or not totp_verify(row.secret, body.code):
        raise ApiError(400, "bad_code", "That code is not valid.")
    user.two_factor_enabled = False
    db.query(TwoFactor).filter(TwoFactor.user_id == user.id).delete()
    db.add(AuditLog(user_id=user.id, action="2fa_disabled", ip="", detail="totp"))
    db.commit()
    return {"ok": True}


@router.get("/api/account/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Recent logins from the audit log — the 'active devices' view."""
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id, AuditLog.action.in_(["login", "sso_login"]))
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    seen, out = set(), []
    for r in rows:
        key = (r.ip, r.created_at.date().isoformat() if r.created_at else "")
        if key in seen:
            continue
        seen.add(key)
        out.append({"ip": r.ip or "unknown", "at": r.created_at.isoformat() if r.created_at else None})
    return {"sessions": out, "two_factor_enabled": user.two_factor_enabled}


@router.post("/api/account/sessions/revoke-all")
def revoke_all_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import RefreshToken

    n = db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False)).update({"revoked": True})
    db.add(AuditLog(user_id=user.id, action="sessions_revoked", ip="", detail=f"{n} sessions"))
    db.commit()
    return {"ok": True, "revoked": n}


# ---------------------------------------------------------------- check-ins
class CheckInIn(BaseModel):
    feeling: str
    note: str = ""


@router.post("/api/checkins")
def create_checkin(body: CheckInIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.feeling not in ("better", "same", "worse"):
        raise ApiError(422, "bad_feeling", "feeling must be better | same | worse")
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    existing = db.query(DailyCheckIn).filter(DailyCheckIn.user_id == user.id, DailyCheckIn.day == day).first()
    if existing:
        existing.feeling, existing.note = body.feeling, body.note[:500]
        db.commit()
        return {"ok": True, "updated": True}
    db.add(DailyCheckIn(user_id=user.id, day=day, feeling=body.feeling, note=body.note[:500]))
    db.commit()
    return {"ok": True, "updated": False}


@router.get("/api/checkins/recent")
def recent_checkins(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(DailyCheckIn)
        .filter(DailyCheckIn.user_id == user.id)
        .order_by(DailyCheckIn.day.desc())
        .limit(30)
        .all()
    )
    # streak: consecutive days ending today or yesterday (UTC)
    days = {r.day for r in rows}
    streak = 0
    cursor = datetime.now(timezone.utc).date()
    if cursor.strftime("%Y-%m-%d") not in days:
        cursor -= timedelta(days=1)
    while cursor.strftime("%Y-%m-%d") in days:
        streak += 1
        cursor -= timedelta(days=1)
    return {"checkins": [{"day": r.day, "feeling": r.feeling, "note": r.note} for r in rows], "streak": streak}


# ---------------------------------------------------------------- notifications
@router.get("/api/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )
    unread = sum(1 for r in rows if not r.read)
    return {"notifications": [
        {"id": r.id, "kind": r.kind, "title": r.title, "body": r.body,
         "read": r.read, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in rows
    ], "unread": unread}


@router.post("/api/notifications/read")
def mark_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import Notification as N

    db.query(N).filter(N.user_id == user.id, N.read.is_(False)).update({"read": True})
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- sharing
class ShareIn(BaseModel):
    report_id: str
    days: int = 7


@router.post("/api/reports/share")
def create_share(body: ShareIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.core.security import hash_token

    report = db.query(Report).filter(Report.id == body.report_id, Report.user_id == user.id).first()
    if not report:
        raise NotFoundError("Report")
    days = max(1, min(30, body.days))
    raw = secrets.token_urlsafe(24)
    db.add(ShareLink(
        report_id=report.id, owner_id=user.id, token_hash=hash_token(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=days),
    ))
    db.commit()
    base = get_settings().frontend_url.rstrip("/")
    return {"ok": True, "url": f"{base}/share/{raw}", "expires_in_days": days}


@router.get("/api/share/{token}")
def shared_report(token: str, db: Session = Depends(get_db)):
    """Public, read-only, expiring view of one shared report."""
    from app.core.security import hash_token

    link = db.query(ShareLink).filter(ShareLink.token_hash == hash_token(token), ShareLink.revoked.is_(False)).first()
    expires = link.expires_at if link else None
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)  # SQLite returns naive datetimes
    if not link or not expires or expires < datetime.now(timezone.utc):
        raise ApiError(410, "link_expired", "This sharing link has expired or does not exist.")
    report = db.query(Report).filter(Report.id == link.report_id).first()
    if not report:
        raise NotFoundError("Report")
    try:
        analysis = json.loads(decrypt(report.analysis_json_enc) or "null")
    except json.JSONDecodeError:
        analysis = None
    try:
        params = json.loads(decrypt(report.params_json_enc) or "[]")
    except json.JSONDecodeError:
        params = []
    return {
        "filename": report.filename, "kind": report.kind,
        "created_at": report.created_at.isoformat() if report.created_at else None,
        "analysis": analysis, "parameters": params,
        "note": "Shared read-only via Auscula Vedastra — AI-generated, informational only.",
    }


# ---------------------------------------------------------------- developer API keys
class ApiKeyIn(BaseModel):
    label: str = ""


@router.post("/api/account/api-keys")
def create_api_key(body: ApiKeyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import ApiKey as K

    raw = "ak_" + secrets.token_urlsafe(24)
    row = K(owner_id=user.id, label=body.label[:80], key_hash=hashlib.sha256(raw.encode()).hexdigest(),
            prefix=raw[:8])
    db.add(row)
    db.commit()
    return {"ok": True, "key": raw, "prefix": row.prefix, "note": "Store it now — it is not shown again."}


@router.get("/api/account/api-keys")
def list_api_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import ApiKey as K

    rows = db.query(K).filter(K.owner_id == user.id, K.revoked.is_(False)).all()
    return {"keys": [{"id": r.id, "label": r.label, "prefix": r.prefix,
                      "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]}


@router.delete("/api/account/api-keys/{key_id}")
def revoke_api_key(key_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import ApiKey as K

    row = db.query(K).filter(K.id == key_id, K.owner_id == user.id).first()
    if not row:
        raise NotFoundError("Key")
    row.revoked = True
    db.commit()
    return {"ok": True}
