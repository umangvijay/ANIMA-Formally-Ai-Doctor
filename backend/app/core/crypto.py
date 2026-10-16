"""Field-level PHI encryption: AES-256-GCM envelope scheme.

- MASTER_ENCRYPTION_KEY (base64, 32 bytes) is the root key. In development a
  key is derived from SECRET_KEY so the app still boots.
- Every `encrypt()` call generates a fresh 96-bit nonce; output format:
    v1:<nonce_b64>:<ciphertext_b64>
- `hmac_lookup()` produces a deterministic HMAC for searchable encrypted
  columns (we never search over plaintext PHI).
"""
from __future__ import annotations

import base64
import hashlib
import hmac as hmac_mod
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

_PREFIX = "v1:"


def _master_key() -> bytes:
    s = get_settings()
    if s.master_encryption_key:
        raw = base64.b64decode(s.master_encryption_key)
        if len(raw) != 32:
            raise ValueError("MASTER_ENCRYPTION_KEY must decode to 32 bytes")
        return raw
    # Dev-only deterministic derivation. Rotate to a real key in production.
    return hashlib.sha256(("vitalens-dev-master:" + s.secret_key).encode()).digest()


def encrypt(plaintext: str | None) -> str | None:
    if plaintext is None or plaintext == "":
        return plaintext
    if isinstance(plaintext, bytes):
        plaintext = plaintext.decode("utf-8", "replace")
    nonce = os.urandom(12)
    ct = AESGCM(_master_key()).encrypt(nonce, plaintext.encode("utf-8"), b"vitalens")
    return _PREFIX + base64.b64encode(nonce).decode() + ":" + base64.b64encode(ct).decode()


def decrypt(token: str | None) -> str | None:
    if not token:
        return token
    if not token.startswith(_PREFIX):
        # Legacy/plaintext value — return as-is rather than crash.
        return token
    try:
        body = token[len(_PREFIX):]
        nonce_b64, ct_b64 = body.split(":", 1)
        nonce = base64.b64decode(nonce_b64)
        ct = base64.b64decode(ct_b64)
        pt = AESGCM(_master_key()).decrypt(nonce, ct, b"vitalens")
        return pt.decode("utf-8", "replace")
    except Exception:
        return None


def hmac_lookup(value: str) -> str:
    return hmac_mod.new(_master_key(), value.lower().encode(), hashlib.sha256).hexdigest()


def key_fingerprint() -> str:
    return hashlib.sha256(_master_key()).hexdigest()[:12]
