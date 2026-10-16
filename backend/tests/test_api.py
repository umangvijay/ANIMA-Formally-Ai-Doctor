"""API surface: content, health, legal pages seeded, quota enforcement works."""
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_legal_content_seeded(client):
    r = client.get("/api/content/privacy")
    assert r.status_code == 200 and "Privacy Policy" in r.json()["title"]
    assert client.get("/api/content/terms").status_code == 200


def test_pricing_content(client):
    r = client.get("/api/content/pricing")
    plans = r.json()["meta"]
    assert any(p["plan"] == "Bloom" for p in plans)


def test_contact_endpoint(client):
    r = client.post("/api/contact", json={"name": "A", "email": "a@b.co", "subject": "Hi", "message": "Hello there"})
    assert r.status_code == 200


def test_demo_rate_limited(client):
    import time as _t

    from app.api.routes_demo import _demo_allowed

    ip = "1.2.3.4"
    allowed = [_demo_allowed(ip)[0] for _ in range(8)]
    assert allowed[:6] == [True] * 6 and not all(allowed)  # 6 per 5 min
