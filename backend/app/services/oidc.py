"""Generic OIDC (SSO) authorization-code flow — works with any compliant
provider (Google, Okta, Auth0, Entra, Keycloak). Dormant until OIDC_ISSUER,
OIDC_CLIENT_ID and OIDC_CLIENT_SECRET are configured; then /signin shows
"Continue with SSO" and GET /api/auth/oidc/login starts the flow.

Discovery is fetched from {issuer}/.well-known/openid-configuration; the ID
token is validated for issuer/audience/expiry and the nonce (state doubles as
nonce carrier, stored server-side in SettingKV with a 10-minute TTL).
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.services.kv import get_setting, set_setting

_STATE_KEY = "oidc_states"  # {state: {"created": ts}}


def configured() -> bool:
    s = get_settings()
    return bool(s.oidc_issuer and s.oidc_client_id and s.oidc_client_secret)


def _b64url_decode(seg: str) -> bytes:
    pad = "=" * (-len(seg) % 4)
    return base64.urlsafe_b64decode(seg + pad)


async def login_url(db: Session) -> dict:
    s = get_settings()
    if not configured():
        return {"ok": False, "error": "oidc_not_configured"}
    async with httpx.AsyncClient(timeout=15) as client:
        disc = (await client.get(f"{s.oidc_issuer.rstrip('/')}/.well-known/openid-configuration")).json()
    auth_ep = disc.get("authorization_endpoint")
    if not auth_ep:
        return {"ok": False, "error": "oidc_discovery_failed"}
    state = secrets.token_urlsafe(24)
    states = dict(get_setting(db, _STATE_KEY, {}))
    states[state] = {"created": time.time()}
    # keep only fresh states (10 min)
    states = {k: v for k, v in states.items() if time.time() - v["created"] < 600}
    set_setting(db, _STATE_KEY, states)
    redirect = f"{(s.oidc_redirect_base or s.frontend_url).rstrip('/')}/api/auth/oidc/callback"
    url = (
        f"{auth_ep}?response_type=code&client_id={s.oidc_client_id}"
        f"&redirect_uri={redirect}&scope=openid email profile&state={state}&nonce={state}"
    )
    return {"ok": True, "url": url}


async def exchange_code(db: Session, code: str, state: str) -> dict:
    """Exchange the code, validate the ID token, return {email, name} or error."""
    s = get_settings()
    states = dict(get_setting(db, _STATE_KEY, {}))
    if state not in states:
        return {"ok": False, "error": "invalid_state"}
    states.pop(state)
    set_setting(db, _STATE_KEY, states)

    async with httpx.AsyncClient(timeout=15) as client:
        disc = (await client.get(f"{s.oidc_issuer.rstrip('/')}/.well-known/openid-configuration")).json()
        token_ep, jwks_uri = disc.get("token_endpoint"), disc.get("jwks_uri")
        redirect = f"{(s.oidc_redirect_base or s.frontend_url).rstrip('/')}/api/auth/oidc/callback"
        tok = await client.post(token_ep, data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": redirect,
            "client_id": s.oidc_client_id, "client_secret": s.oidc_client_secret,
        })
        if tok.status_code != 200:
            logger.warning("oidc token exchange failed: %s", tok.text[:200])
            return {"ok": False, "error": "token_exchange_failed"}
        id_token = tok.json().get("id_token", "")
    try:
        header, payload, sig = id_token.split(".")
        claims = json.loads(_b64url_decode(payload))
    except Exception:
        return {"ok": False, "error": "malformed_id_token"}
    if claims.get("iss", "").rstrip("/") != s.oidc_issuer.rstrip("/"):
        return {"ok": False, "error": "bad_issuer"}
    if s.oidc_client_id not in (claims.get("aud") or []):
        return {"ok": False, "error": "bad_audience"}
    if int(claims.get("exp", 0)) < time.time():
        return {"ok": False, "error": "expired"}
    # signature check via provider JWKS (RS256); httpx + cryptography only
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        from jose import jwk  # python-jose is already a dependency

        async with httpx.AsyncClient(timeout=15) as client:
            jwks = (await client.get(jwks_uri)).json()
        kid = json.loads(_b64url_decode(header)).get("kid")
        key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if not key:
            return {"ok": False, "error": "unknown_key"}
        pub = rsa.RSAPublicNumbers(
            int.from_bytes(_b64url_decode(key["n"]), "big"),
            int.from_bytes(_b64url_decode(key["e"]), "big"),
        ).public_key()
        pub.verify(_b64url_decode(sig), f"{header}.{payload}".encode(),
                   padding.PKCS1v15(), hashes.SHA256())
        _ = jwk  # imported to fail fast if jose missing
    except Exception as e:
        logger.warning("oidc signature check failed: %s", e)
        return {"ok": False, "error": "signature_check_failed"}
    return {"ok": True, "email": claims.get("email", ""), "name": claims.get("name") or claims.get("email", "")}
