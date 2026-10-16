"""Auth flows: signup, login, wrong password, me, refresh rotation, quotas shape."""


def test_signup_login_me(client, auth_headers):
    r = client.get("/api/auth/me", headers=auth_headers)
    assert r.status_code == 200
    me = r.json()
    assert me["email_verified"] is False
    assert me["quota"]["chats"] == 50  # free plan
    assert "verification_link" in client.post("/api/auth/signup", json={
        "email": "pytest2@vitalens.app", "password": "TestPass123!",
    }).json()  # dev exposes link when SMTP is off


def test_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "pytest@vitalens.app", "password": "wrong-pass"})
    assert r.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/chat/threads").status_code == 401


def test_refresh_rotation(client):
    r = client.post("/api/auth/signup", json={"email": "rotate@vitalens.app", "password": "TestPass123!"})
    refresh = r.json()["refresh_token"]
    r1 = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert r1.status_code == 200
    # single-use: the old token must now be rejected
    r2 = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert r2.status_code == 401


def test_password_reset_flow(client):
    client.post("/api/auth/signup", json={"email": "reset@vitalens.app", "password": "OldPass123!"})
    r = client.post("/api/auth/forgot-password", json={"email": "reset@vitalens.app"})
    assert r.status_code == 200
    # dev-only: issue a reset token directly through the accounts service
    from app.core.crypto import hmac_lookup
    from app.db.database import session_scope
    from app.db.models import User
    from app.services import accounts

    with session_scope() as db:
        u = db.query(User).filter(User.email_hmac == hmac_lookup("reset@vitalens.app")).first()
        token = accounts.issue_token(db, u.id, "reset_password", minutes=5)
    r = client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPass456!"})
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"email": "reset@vitalens.app", "password": "NewPass456!"}).status_code == 200
    # old password dead
    assert client.post("/api/auth/login", json={"email": "reset@vitalens.app", "password": "OldPass123!"}).status_code == 401


def test_email_verification(client):
    r = client.post("/api/auth/signup", json={"email": "verify@vitalens.app", "password": "TestPass123!"})
    link = r.json().get("verification_link", "")
    token = link.split("token=")[-1]
    r = client.get(f"/api/auth/verify-email", params={"token": token})
    assert r.status_code == 200 and r.json()["email_verified"] is True
    # single-use token
    assert client.get("/api/auth/verify-email", params={"token": token}).status_code == 400
