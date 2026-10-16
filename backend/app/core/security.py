"""Authentication & token security: bcrypt password hashing, JWT access/refresh."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

_BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    # bcrypt accepts at most 72 bytes; pre-hash longer secrets deterministically
    pw = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        pw = password.encode("utf-8")[:72]
        return bcrypt.checkpw(pw, hashed.encode())
    except Exception:
        return False


def _b64url_secret() -> str:
    """JWT secret as a stable base64 string derived from SECRET_KEY."""
    return get_settings().secret_key


def create_access_token(user_id: str, role: str = "user") -> tuple[str, datetime]:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.access_token_expire_minutes)
    payload = {
        "sub": user_id,
        "role": role,
        "typ": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _b64url_secret(), algorithm="HS256")
    return token, exp


def create_refresh_token(user_id: str) -> tuple[str, datetime, str]:
    """Returns (token, expires_at, sha256_hash_to_store)."""
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(days=s.refresh_token_expire_days)
    payload = {
        "sub": user_id,
        "typ": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _b64url_secret(), algorithm="HS256")
    return token, exp, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def decode_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token, _b64url_secret(), algorithms=["HS256"], options={"require_exp": True}
        )
        return payload
    except JWTError:
        return None


def new_api_key() -> str:
    return "vl_" + secrets.token_urlsafe(32)
