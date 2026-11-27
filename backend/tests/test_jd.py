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
    """Ingest the sample feed, create profile + resume, return ids."""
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


def test_jd_analysis_deterministic_and_cached():
    token = _token("jd@user.dev")
    seed = _seed(token)
    job = seed["backend"]

    r = client.get(f"/api/v1/jobs/{job['id']}/jd-analysis", headers=_h(token))
    assert r.status_code == 200, r.text
    a = r.json()
    lowered = {s.lower() for s in a["job_skills"]}
    assert {"python", "fastapi"} <= lowered, a["job_skills"]
    assert a["seniority"] == "senior"
    assert a["source"] == "deterministic"

    # second read without force returns the cached row (same id)
    r2 = client.get(f"/api/v1/jobs/{job['id']}/jd-analysis", headers=_h(token))
    assert r2.json()["id"] == a["id"]


def test_match_returns_full_breakdown():
    token = _token("match@user.dev")
    seed = _seed(token)

    r = client.post(
        f"/api/v1/jobs/{seed['backend']['id']}/match",
        headers=_h(token),
        json={"resume_id": seed["resume_id"]},
    )
    assert r.status_code == 200, r.text
    m = r.json()
    assert 0 <= m["score"] <= 100
    assert set(m["breakdown"]) == {
        "tech", "experience", "responsibility", "role", "location", "education", "other"
    }
    assert m["verdict"] in ("strong_match", "likely_match", "weak_match")
    # every breakdown cell carries a human-readable detail (no black-box scores)
    for cell in m["breakdown"].values():
        assert "detail" in cell and cell["detail"]

    # history is recorded
    h = client.get(f"/api/v1/jobs/{seed['backend']['id']}/match-history", headers=_h(token))
    assert h.status_code == 200
    assert len(h.json()) >= 1


def test_match_resumes_skills_improve_tech_score():
    token = _token("match2@user.dev")
    seed = _seed(token)

    with_resume = client.post(
        f"/api/v1/jobs/{seed['data']['id']}/match",
        headers=_h(token),
        json={"resume_id": seed["resume_id"]},
    ).json()
    no_resume = client.post(
        f"/api/v1/jobs/{seed['data']['id']}/match", headers=_h(token), json={}
    ).json()
    assert with_resume["breakdown"]["tech"]["score"] >= no_resume["breakdown"]["tech"]["score"]


def test_match_weights_are_configurable():
    token = _token("match3@user.dev")
    seed = _seed(token)

    r = client.post(
        f"/api/v1/jobs/{seed['backend']['id']}/match",
        headers=_h(token),
        json={
            "resume_id": seed["resume_id"],
            "weights": {"tech": 50, "experience": 25, "responsibility": 0, "role": 0, "location": 0, "education": 0, "other": 0},
        },
    )
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["weights"]["tech"] == 50.0
    assert m["weights"]["experience"] == 25.0
    assert m["weights"]["responsibility"] == 0.0


def test_match_rejects_foreign_resume():
    a = _token("iso_jd_a@user.dev")
    b = _token("iso_jd_b@user.dev")
    seed_a = _seed(a)
    files = {"file": ("x.txt", b"python sql\n", "text/plain")}
    client.post("/api/v1/resumes", headers=_h(a), files=files, params={"title": "A"})
    ra = client.get("/api/v1/resumes", headers=_h(a)).json()[0]["id"]
    b_job = _seed(b)  # user B has their own copy of the feed

    r = client.post(
        f"/api/v1/jobs/{b_job['backend']['id']}/match",
        headers=_h(b),
        json={"resume_id": ra},
    )
    # resume belongs to user A -> 404 from the ownership check
    assert r.status_code == 404
