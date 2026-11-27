import pathlib

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)

SAMPLE = (pathlib.Path(__file__).parent / "data" / "sample_jobs.json").read_text()


def _token(email: str) -> str:
    client.post("/api/v1/auth/register", json={"email": email, "password": "s3cret!pass"})
    r = client.post("/api/v1/auth/token", data={"username": email, "password": "s3cret!pass"})
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _seed(token: str) -> dict:
    files = {"file": ("jobs.json", SAMPLE.encode(), "application/json")}
    client.post("/api/v1/jobs/ingest-file", headers=_h(token), files=files)
    client.put(
        "/api/v1/profiles",
        headers=_h(token),
        json={
            "skills": ["Python", "FastAPI", "SQL", "Spark", "Airflow", "dbt", "AWS"],
            "experience_years": 7.0,
            "education_level": "bachelor",
            "location_preference": "Austin, TX",
            "remote_preference": True,
            "target_roles": ["Senior Backend Engineer", "Data Engineer"],
        },
    )
    resume = client.post(
        "/api/v1/resumes",
        headers=_h(token),
        files={"file": ("cv.txt", b"Python FastAPI SQL Spark Airflow AWS\n", "text/plain")},
        params={"title": "My Resume"},
    )
    listing = client.get("/api/v1/jobs", headers=_h(token)).json()
    by_ext = {j["external_id"]: j for j in listing}
    return {"backend": by_ext["acme-1001"], "data": by_ext["acme-1002"], "resume_id": resume.json()["id"]}


def test_tailor_resume_deterministic_no_provider():
    token = _token("tailor@user.dev")
    seed = _seed(token)

    r = client.post(
        f"/api/v1/resumes/{seed['resume_id']}/tailor/{seed['backend']['id']}",
        headers=_h(token),
    )
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["source"] == "deterministic"  # no LLM provider configured
    assert v["job_id"] == seed["backend"]["id"]
    assert v["version"] == 1
    text = v["content_text"]
    # grounded: lists the user's own JD-matched skills, with the no-fabrication note
    assert "TAILORED RESUME" in text
    assert "python" in text.lower()
    assert "No employers, projects, or credentials were added" in text
    assert "Original Resume (unchanged)" in text

    # a second tailor run increments the version
    r2 = client.post(
        f"/api/v1/resumes/{seed['resume_id']}/tailor/{seed['data']['id']}",
        headers=_h(token),
    )
    assert r2.json()["version"] == 2

    # versions endpoint sees both tailored versions
    versions = client.get(f"/api/v1/resumes/{seed['resume_id']}/versions", headers=_h(token)).json()
    assert [v["version"] for v in versions] == [1, 2]


def test_tailor_rejects_foreign_job_or_resume():
    a = _token("tailor_iso_a@user.dev")
    b = _token("tailor_iso_b@user.dev")
    seed_a = _seed(a)
    seed_b = _seed(b)

    # user B tailoring against user B's own resume but user A's job -> 404
    r = client.post(
        f"/api/v1/resumes/{seed_b['resume_id']}/tailor/{seed_a['backend']['id']}",
        headers=_h(b),
    )
    assert r.status_code == 404

    # user B tailoring user A's resume -> 404
    r2 = client.post(
        f"/api/v1/resumes/{seed_a['resume_id']}/tailor/{seed_b['backend']['id']}",
        headers=_h(b),
    )
    assert r2.status_code == 404


def test_cover_letter_deterministic_and_crud():
    token = _token("cover@user.dev")
    seed = _seed(token)

    r = client.post(
        f"/api/v1/resumes/{seed['resume_id']}/cover-letter/{seed['backend']['id']}",
        headers=_h(token),
    )
    assert r.status_code == 200, r.text
    letter = r.json()
    assert letter["source"] == "deterministic"
    body = letter["body"]
    # grounded in the profile facts only
    assert "Senior Backend Engineer" in body  # job title
    assert "Acme" in body or "acme" in body.lower()  # company
    assert "7 years of experience" in body  # profile.experience_years
    assert "Austin, TX" in body  # location preference
    assert "have not claimed any experience or credential I do not have" in body

    # list / get / filter / delete
    letters = client.get("/api/v1/resumes/cover-letters", headers=_h(token)).json()
    assert len(letters) == 1
    assert client.get(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(token)).json()["id"] == letter["id"]
    assert client.get(
        "/api/v1/resumes/cover-letters", headers=_h(token), params={"job_id": seed["data"]["id"]}
    ).json() == []
    assert client.delete(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(token)).status_code == 204
    assert client.get(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(token)).status_code == 404


def test_cover_letter_isolation():
    a = _token("cover_iso_a@user.dev")
    b = _token("cover_iso_b@user.dev")
    seed_a = _seed(a)
    seed_b = _seed(b)

    letter = client.post(
        f"/api/v1/resumes/{seed_a['resume_id']}/cover-letter/{seed_a['backend']['id']}",
        headers=_h(a),
    ).json()

    # user B cannot read or delete user A's letter
    assert client.get(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(b)).status_code == 404
    assert client.delete(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(b)).status_code == 404
    assert client.get(f"/api/v1/resumes/cover-letters/{letter['id']}", headers=_h(a)).status_code == 200
