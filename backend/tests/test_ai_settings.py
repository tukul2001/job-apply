import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def _token(email: str = "aisettings@user.dev") -> str:
    client.post("/api/v1/auth/register", json={"email": email, "password": "s3cret!pass"})
    r = client.post("/api/v1/auth/token", data={"username": email, "password": "s3cret!pass"})
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_ai_providers_endpoint_lists_all():
    r = client.get("/api/v1/ai/providers")
    assert r.status_code == 200
    names = {p["name"] for p in r.json()}
    assert {"openai", "anthropic", "gemini", "ollama", "openai_compatible"} <= names


def test_ai_settings_providers_and_update():
    token = _token()
    r = client.get("/api/v1/ai/providers", headers=_h(token))
    assert r.status_code == 200
    for row in r.json():
        assert "configured" in row
        assert "enabled" in row

    up = client.put(
        "/api/v1/ai/providers/ollama",
        headers=_h(token),
        json={"enabled": False, "preferred_model": "llama3.1"},
    )
    assert up.status_code == 200, up.text
    assert up.json()["enabled"] is False
    assert up.json()["preferred_model"] == "llama3.1"


def test_task_routing_update_and_read():
    token = _token(email="routing@user.dev")
    r = client.put("/api/v1/ai/routing", headers=_h(token), json={"task": "cover_letter", "provider_name": "ollama"})
    assert r.status_code == 200, r.text
    assert r.json()["provider_name"] == "ollama"

    got = client.get("/api/v1/ai/routing", headers=_h(token))
    assert got.json()["cover_letter"] == "ollama"

    bad = client.put("/api/v1/ai/routing", headers=_h(token), json={"task": "not_a_task", "provider_name": "ollama"})
    assert bad.status_code == 400


def test_settings_endpoints_require_auth():
    assert client.get("/api/v1/ai/providers").status_code in (200,)  # health-style, public
    # provider config is auth-protected
    assert client.put("/api/v1/ai/providers/ollama", json={"enabled": False}).status_code == 401
