"""Shared FastAPI dependencies."""
from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import AuthError, RateLimitError
from app.core.ratelimit import limiter
from app.core.security import decode_token
from app.db.database import get_db
from app.db.models import User


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(request: Request) -> None:
    allowed, remaining, retry = limiter.check(f"{client_ip(request)}:{request.url.path.split('/')[2] if len(request.url.path.split('/')) > 2 else 'root'}")
    if not allowed:
        raise RateLimitError(retry)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise AuthError()
    payload = decode_token(auth[7:])
    if not payload or payload.get("typ") != "access":
        raise AuthError("Invalid or expired token")
    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user or not user.is_active:
        raise AuthError("User not found or disabled")
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return None
    payload = decode_token(auth[7:])
    if not payload or payload.get("typ") != "access":
        return None
    return db.query(User).filter(User.id == payload["sub"]).first()
