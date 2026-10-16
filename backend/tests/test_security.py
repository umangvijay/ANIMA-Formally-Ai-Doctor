"""Crypto roundtrip + bandit learning + upload scanning."""
import numpy as np

from app.core.crypto import decrypt, encrypt, hmac_lookup


def test_aes_roundtrip():
    secret = "patient hemoglobin 10.5 g/dL — PHI"
    assert decrypt(encrypt(secret)) == secret
    assert encrypt(None) is None
    assert "hemoglobin" not in encrypt(secret)


def test_hmac_deterministic():
    assert hmac_lookup("a@b.co") == hmac_lookup("a@b.co")
    assert hmac_lookup("a@b.co") != hmac_lookup("b@a.co")


def test_bandit_learns_from_feedback():
    from app.services.learning.bandit import bandit, feature_vector

    x = feature_vector("chat", False, False, False, 400, 12)
    before = bandit.stats["local"]["alpha"]
    bandit.update("local", x, 1.0, user_feedback=True)
    assert bandit.stats["local"]["alpha"] > before


def test_bandit_cooldown_after_dislikes():
    from app.services.learning.bandit import bandit, feature_vector

    x = feature_vector("chat", False, False, False, 400, 12)
    for _ in range(3):
        bandit.update("hf", x, 0.0, user_feedback=True)
    from app.services.learning.bandit import bandit as b2

    assert b2.stats["hf"]["cooldown_until"] > __import__("time").time()


def test_upload_scan_rejects_mismatch():
    from app.services.upload_scan import validate_upload

    ok, _ = validate_upload(b"%PDF-1.7 fake", ".txt", "evil.txt")
    assert not ok
    ok, _ = validate_upload(b"%PDF-1.7 real pdf", ".pdf", "ok.pdf")
    assert ok


def test_rate_limiter_blocks_flood():
    from app.core.ratelimit import MemoryRateLimiter

    rl = MemoryRateLimiter()
    results = [rl.check("test-key")[0] for _ in range(80)]
    assert not all(results)  # eventually blocked
    assert rl.check("other-key")[0]  # other keys unaffected
