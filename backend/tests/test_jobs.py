import pathlib

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)

SAMPLE = (pathlib.Path(__file__).parent / "data" / "sample_jobs.json").read_text()


def _token(email: str = "jobs@user.dev") -> str:
    client.post("/api/v1/auth/register", json={"email": email, "password": "s3cret!pass"})
    r = client.post("/api/v1/auth/token", data={"username": email, "password": "s3cret!pass"})
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_jobs_require_auth():
    assert client.get("/api/v1/jobs").status_code == 401


def test_create_and_list_jobs():
    token = _token()
    r = client.post(
        "/api/v1/jobs",
        headers=_h(token),
        json={"title": "Backend Dev", "company": "Local Co", "location": "Remote", "remote": True},
    )
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["remote"] is True
    assert job["source"] == "manual"

    listing = client.get("/api/v1/jobs", headers=_h(token))
    assert listing.status_code == 200
    assert any(j["id"] == job["id"] for j in listing.json())

    got = client.get(f"/api/v1/jobs/{job['id']}", headers=_h(token))
    assert got.status_code == 200
    assert got.json()["title"] == "Backend Dev"

    search = client.get("/api/v1/jobs", headers=_h(token), params={"search": "local"})
    assert any(j["id"] == job["id"] for j in search.json())


def test_ingest_json_feed_file_and_idempotent_upsert():
    token = _token(email="ingest@user.dev")
    files = {"file": ("jobs.json", SAMPLE.encode(), "application/json")}
    r = client.post("/api/v1/jobs/ingest-file", headers=_h(token), files=files)
    assert r.status_code == 200, r.text
    assert r.json()["added"] == 3
    assert r.json()["total"] == 3

    # Re-ingest the same feed: nothing added, everything updated.
    r2 = client.post("/api/v1/jobs/ingest-file", headers=_h(token), files=files)
    assert r2.json()["added"] == 0
    assert r2.json()["updated"] == 3

    listing = client.get("/api/v1/jobs", headers=_h(token))
    assert len(listing.json()) == 3
    assert {j["external_id"] for j in listing.json()} == {"acme-1001", "acme-1002", "globex-2001"}


def test_ingest_unknown_source_rejected():
    token = _token(email="badsrc@user.dev")
    r = client.post(
        "/api/v1/jobs/ingest",
        headers=_h(token),
        json={"source": "indeed_scraper", "url": "x"},
    )
    assert r.status_code == 400


def test_list_sources():
    token = _token(email="src@user.dev")
    r = client.get("/api/v1/jobs/sources", headers=_h(token))
    assert r.status_code == 200
    assert {"json_feed", "manual"} <= set(r.json()["sources"])


def test_cross_user_job_isolation():
    a = _token(email="iso_a@user.dev")
    b = _token(email="iso_b@user.dev")
    created = client.post(
        "/api/v1/jobs", headers=_h(a), json={"title": "Private Job", "company": "A Inc"}
    )
    job_id = created.json()["id"]
    # User B cannot read or delete user A's job.
    assert client.get(f"/api/v1/jobs/{job_id}", headers=_h(b)).status_code == 404
    assert client.delete(f"/api/v1/jobs/{job_id}", headers=_h(b)).status_code == 404
    # User A can.
    assert client.delete(f"/api/v1/jobs/{job_id}", headers=_h(a)).status_code == 204
    assert client.get(f"/api/v1/jobs/{job_id}", headers=_h(a)).status_code == 404
