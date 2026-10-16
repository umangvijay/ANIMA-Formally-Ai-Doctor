"""Test fixture: isolated data dir + fresh app per session."""
import os
import tempfile

import pytest

_TMP = tempfile.mkdtemp(prefix="vitalens_test_")
os.environ["DATA_DIR"] = _TMP
os.environ["ENVIRONMENT"] = "testing"
os.environ["RUN_BACKGROUND_LOOPS"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ["HF_TOKEN"] = ""
os.environ["SMTP_HOST"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth_headers(client):
    r = client.post("/api/auth/signup", json={
        "email": "pytest@vitalens.app", "password": "TestPass123!", "full_name": "Py Test",
    })
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
