"""Authentication: signup, login, refresh rotation, me, logout."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.core.crypto import decrypt, encrypt, hmac_lookup
from app.core.errors import ApiError, AuthError
from app.core.logging import logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.database import get_db
from app.db.models import AuditLog, RefreshToken, User
from app.services import accounts
from app.services.email_service import (
    send_password_reset,
    send_verification_email,
    smtp_configured,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    code: str = Field(default="", max_length=8)


class RefreshIn(BaseModel):
    refresh_token: str


def _audit(db: Session, user_id: str | None, action: str, ip: str, detail: str = "") -> None:
    db.add(AuditLog(user_id=user_id, action=action, ip=ip[:60], detail=detail[:500]))


def _token_pair(db: Session, user: User) -> dict:
    access, _ = create_access_token(user.id, user.role)
    refresh, exp, refresh_hash = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=exp))
    db.commit()  # persist immediately — a rolled-back token breaks session refresh
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": 1800,
        "user": {"id": user.id, "email": decrypt(user.email) or "", "full_name": user.full_name, "plan": user.plan, "role": user.role, "email_verified": user.email_verified},
    }


@router.post("/signup")
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)):
    hmac_email = hmac_lookup(body.email)
    if db.query(User.id).filter(User.email_hmac == hmac_email).first():
        raise ApiError(409, "email_taken", "An account with this email already exists.")
    user = User(
        email=encrypt(body.email.lower()) or "",
        email_hmac=hmac_email,
        password_hash=hash_password(body.password),
        full_name=body.full_name[:200],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _audit(db, user.id, "signup", client_ip(request))
    verify_token = accounts.issue_token(db, user.id, "verify_email", minutes=60 * 48)
    db.commit()
    sent = send_verification_email(body.email, verify_token)
    logger.info("signup", extra={"user_id": user.id})
    pair = _token_pair(db, user)
    from app.core.config import get_settings as _gs

    if not sent and not smtp_configured() and _gs().environment != "production":
        pair["verification_link"] = f"{_gs().frontend_url}/verify-email?token={verify_token}"
    return pair


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_hmac == hmac_lookup(body.email)).first()
    if not user or not verify_password(body.password, user.password_hash):
        # audit stores only the domain — never the (unencrypted) local part
        domain = body.email.rsplit("@", 1)[-1][:50] if "@" in body.email else ""
        _audit(db, None, "login_failed", client_ip(request), domain)
        db.commit()
        raise AuthError("Incorrect email or password")
    if not user.is_active:
        raise AuthError("Account disabled")
    if user.two_factor_enabled:
        from app.core.totp import verify as totp_verify
        from app.db.models import TwoFactor

        row = db.query(TwoFactor).filter(TwoFactor.user_id == user.id).first()
        if not body.code:
            raise ApiError(401, "two_factor_required", "Enter the 6-digit code from your authenticator app.")
        if not row or not totp_verify(row.secret, body.code):
            raise AuthError("Invalid two-factor code")
    _audit(db, user.id, "login", client_ip(request))
    db.commit()
    return _token_pair(db, user)


@router.post("/refresh")
def refresh(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    payload = decode_token(body.refresh_token)
    if not payload or payload.get("typ") != "refresh":
        raise AuthError("Invalid refresh token")
    token_hash = hash_token(body.refresh_token)
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    expires = row.expires_at if row else None
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if not row or row.revoked or (expires and expires < datetime.now(timezone.utc)):
        raise AuthError("Refresh token expired or revoked")
    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user or not user.is_active:
        raise AuthError("User not found")
    row.revoked = True  # rotation: single use
    _audit(db, user.id, "token_refresh", client_ip(request))
    db.commit()
    return _token_pair(db, user)


@router.post("/logout")
def logout(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    payload = decode_token(creds.credentials) if creds else None
    if payload and payload.get("typ") == "access":
        # revoke all refresh tokens for this user
        db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False)).update(
            {"revoked": True}
        )
    _audit(db, user.id, "logout", client_ip(request))
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": decrypt(user.email) or "",
        "full_name": user.full_name,
        "plan": user.plan,
        "role": user.role,
        "email_verified": user.email_verified,
        "quota": accounts.plan_limits(user),
    }


# ---------------------------------------------------------------- email verification
@router.post("/send-verification")
def send_verification(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.email_verified:
        return {"ok": True, "already_verified": True}
    raw = accounts.issue_token(db, user.id, "verify_email", minutes=60 * 48)
    db.commit()
    email = decrypt(user.email) or ""
    sent = send_verification_email(email, raw)
    out: dict = {"ok": True, "sent": sent}
    from app.core.config import get_settings as _gs

    if not smtp_configured() and _gs().environment != "production":
        out["verification_link"] = f"{_gs().frontend_url}/verify-email?token={raw}"
    return out


@router.get("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    user_id = accounts.consume_token(db, token, "verify_email")
    if not user_id:
        raise ApiError(400, "invalid_token", "This verification link is invalid or has expired.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ApiError(404, "not_found", "Account not found")
    user.email_verified = True
    db.commit()
    return {"ok": True, "email_verified": True}


# ---------------------------------------------------------------- password reset
class ForgotIn(BaseModel):
    email: EmailStr


@router.post("/forgot-password")
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_hmac == hmac_lookup(body.email)).first()
    raw: str | None = None
    # always 200 — never reveal whether an account exists
    if user and user.is_active:
        raw = accounts.issue_token(db, user.id, "reset_password", minutes=30)
        db.commit()
        send_password_reset(decrypt(user.email) or "", raw)
    from app.core.config import get_settings as _gs

    out: dict = {"ok": True, "message": "If that email has an account, a reset link is on its way."}
    if _gs().environment != "production" and user and not smtp_configured():
        if raw is None:  # issue exactly one dev token even across both branches
            raw = accounts.issue_token(db, user.id, "reset_password", minutes=30)
            db.commit()
        out["reset_link"] = f"{_gs().frontend_url}/reset-password?token={raw}"
    return out


class ResetIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    user_id = accounts.consume_token(db, body.token, "reset_password")
    if not user_id:
        raise ApiError(400, "invalid_token", "This reset link is invalid or has expired.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ApiError(404, "not_found", "Account not found")
    user.password_hash = hash_password(body.new_password)
    # revoke all sessions after a reset
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    _audit(db, user.id, "password_reset", client_ip(request))
    db.commit()
    return {"ok": True, "message": "Password updated — sign in with your new password."}
