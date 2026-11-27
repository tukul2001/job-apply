import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def _token(email: str = "resume@user.dev", password: str = "s3cret!pass") -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    r = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_upload_and_parse_txt_resume():
    token = _token()
    content = (
        "Jane Doe\n\nSKILLS\nPython, FastAPI, SQLAlchemy, Docker\n\n"
        "EXPERIENCE\nSenior Engineer at Corp (2020-present)\n\n"
        "EDUCATION\nBSc Computer Science, 2020\n"
    ).encode()
    r = client.post(
        "/api/v1/resumes",
        headers=_h(token),
        files={"file": ("jane.txt", content, "text/plain")},
        params={"title": "Jane - Main Resume"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["title"] == "Jane - Main Resume"
    assert "python" in body["parsed_skills"]
    assert "fastapi" in body["parsed_skills"]
    assert "docker" in body["parsed_skills"]

    rid = body["id"]
    pr = client.post(f"/api/v1/resumes/{rid}/parse", headers=_h(token))
    assert pr.status_code == 200
    assert pr.json()["parser"] == "plain-text"
    assert "experience" in pr.json()["sections"] or "EXPERIENCE" in pr.json()["sections"]


def test_resume_versions_and_export():
    token = _token(email="versions@user.dev")
    content = b"plain text resume"
    r = client.post(
        "/api/v1/resumes",
        headers=_h(token),
        files={"file": ("plain.txt", content, "text/plain")},
    )
    rid = r.json()["id"]

    v1 = client.post(
        f"/api/v1/resumes/{rid}/versions",
        headers=_h(token),
        json={"content_text": "Tailored version 1", "note": "for backend role"},
    )
    assert v1.status_code == 201
    assert v1.json()["version"] == 1

    export = client.get(f"/api/v1/resumes/{rid}/export", headers=_h(token), params={"version": 1})
    assert export.status_code == 200
    assert export.text == "Tailored version 1"

    versions = client.get(f"/api/v1/resumes/{rid}/versions", headers=_h(token))
    assert len(versions.json()) == 1


def test_resume_isolation_between_users():
    token_a = _token(email="user_a@iso.dev")
    token_b = _token(email="user_b@iso.dev")
    up = client.post(
        "/api/v1/resumes",
        headers=_h(token_a),
        files={"file": ("a.txt", b"resume a", "text/plain")},
    )
    rid = up.json()["id"]
    # User B cannot read or delete User A's resume.
    assert client.get(f"/api/v1/resumes/{rid}", headers=_h(token_b)).status_code == 404
    assert client.delete(f"/api/v1/resumes/{rid}", headers=_h(token_b)).status_code == 404
    assert client.get(f"/api/v1/resumes/{rid}", headers=_h(token_a)).status_code == 200
