import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

# Fresh SQLite per test run
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def _register(email: str, password: str = "s3cret!pass") -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Test User"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _login(email: str, password: str = "s3cret!pass") -> str:
    r = client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": password},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_register_and_login_roundtrip():
    _register("new@user.dev")
    token = _login("new@user.dev")
    me = client.get("/api/v1/auth/me", headers=_auth(token))
    assert me.status_code == 200
    assert me.json()["email"] == "new@user.dev"


def test_login_rejects_wrong_password():
    _register("wrong@pw.dev")
    r = client.post("/api/v1/auth/token", data={"username": "wrong@pw.dev", "password": "nope"})
    assert r.status_code == 401


def test_duplicate_registration_conflict():
    _register("dup@user.dev")
    r = client.post("/api/v1/auth/register", json={"email": "dup@user.dev", "password": "x1"})
    assert r.status_code == 409


def test_profile_upsert_and_read():
    _register("prof@user.dev")
    token = _login("prof@user.dev")
    payload = {
        "summary": "Senior Python developer",
        "skills": ["python", "fastapi", "sqlalchemy"],
        "experience_years": 7.5,
        "location_preference": "Remote",
        "remote_preference": True,
        "target_roles": ["backend engineer", "platform engineer"],
    }
    r = client.put("/api/v1/profiles", json=payload, headers=_auth(token))
    assert r.status_code == 200, r.text
    prof = r.json()
    assert prof["skills"] == payload["skills"]
    assert prof["target_roles"] == payload["target_roles"]

    r2 = client.get("/api/v1/profiles", headers=_auth(token))
    assert r2.status_code == 200
    assert r2.json()["summary"] == "Senior Python developer"


def test_profile_requires_auth():
    r = client.get("/api/v1/profiles")
    assert r.status_code == 401
