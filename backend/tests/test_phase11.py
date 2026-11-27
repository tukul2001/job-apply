import pathlib

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base
from app.services.ai.llm import Result
from app.services.assistant import service as assistant_service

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
        json={"skills": ["Python", "FastAPI", "SQL"], "experience_years": 7.0, "education_level": "bachelor"},
    )
    listing = client.get("/api/v1/jobs", headers=_h(token)).json()
    ids = {j["external_id"]: j["id"] for j in listing}
    # JD endpoints are under /jobs (router prefix), not /jd
    client.post(f"/api/v1/jobs/{ids['acme-1001']}/match", headers=_h(token))
    client.post(f"/api/v1/applications/{ids['acme-1001']}", headers=_h(token), json={"status": "SCREENING_CALL"})
    client.post(f"/api/v1/applications/{ids['acme-1002']}", headers=_h(token), json={"status": "INTERESTED"})
    return ids


def test_assistant_answers_only_from_real_rows_no_provider():
    token = _token("as_ground@user.dev")
    _seed(token)

    r = client.post("/api/v1/assistant/ask", headers=_h(token), json={"message": "How is my application pipeline going?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["role"] == "assistant"
    assert body["source"] == "deterministic"  # nothing invented, nothing claimed as AI
    # every figure in the reply is a real DB count
    assert body["grounded_in"]["applications_total"] == 2
    assert body["grounded_in"]["by_status"] == {"SCREENING_CALL": 1, "INTERESTED": 1}
    assert "SCREENING_CALL=1" in body["content"]
    assert body["grounded_in"]["intent"] == "pipeline"


def test_assistant_matches_and_gaps_intents():
    token = _token("as_match@user.dev")
    _seed(token)

    r = client.post("/api/v1/assistant/ask", headers=_h(token), json={"message": "Which jobs am I the best match for?"})
    assert r.status_code == 200, r.text
    assert r.json()["grounded_in"]["intent"] == "matches"
    assert "Senior Backend Engineer" in r.json()["content"]

    r2 = client.post("/api/v1/assistant/ask", headers=_h(token), json={"message": "What skill gaps should I prepare for?"})
    assert r2.json()["grounded_in"]["intent"] == "gaps"


def test_assistant_history_and_isolation():
    a = _token("as_a@user.dev")
    b = _token("as_b@user.dev")
    _seed(a)
    client.post("/api/v1/assistant/ask", headers=_h(a), json={"message": "How many applications do I have?"})

    hist = client.get("/api/v1/assistant/history", headers=_h(a)).json()
    # user + assistant turns both persisted
    assert [m["role"] for m in hist] == ["assistant", "user"]

    assert client.get("/api/v1/assistant/history", headers=_h(b)).json() == []
    r = client.post("/api/v1/assistant/ask", headers=_h(b), json={"message": "How many applications does user a have?"})
    assert r.json()["grounded_in"]["applications_total"] == 0  # sees their own rows only

    assert client.delete("/api/v1/assistant/history", headers=_h(b)).status_code == 204
    assert client.post("/api/v1/assistant/ask", headers=_h(a), json={"message": "   "}).status_code == 422


def test_assistant_llm_reply_records_source(monkeypatch):
    token = _token("as_llm@user.dev")
    _seed(token)
    seen = {}

    def fake_run(task, *, prompt, system=None, model=None, untrusted_content=None, fallback=None):
        seen["untrusted"] = untrusted_content
        seen["system"] = system
        return Result(value="You have 2 tracked applications: SCREENING_CALL=1, INTERESTED=1.", source="llm:unittest")

    monkeypatch.setattr(assistant_service.ai_service, "run", fake_run)
    r = client.post("/api/v1/assistant/ask", headers=_h(token), json={"message": "pipeline status?"})
    assert r.status_code == 200, r.text
    assert r.json()["source"] == "llm:unittest"
    # the deterministic digest is what the model was allowed to see
    assert any("Applications: 2" in chunk for chunk in seen["untrusted"])
    assert "ONLY factual source" in seen["system"]


def test_analytics_overview_uses_real_data_only():
    token = _token("an_ov@user.dev")
    _seed(token)

    r = client.get("/api/v1/analytics/overview", headers=_h(token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"] == "database"
    assert body["applications"]["total"] == 2
    # all 13 status columns present, counts real
    assert len(body["applications"]["by_status"]) == 13
    assert body["applications"]["by_status"]["SCREENING_CALL"] == 1
    assert body["applications"]["by_status"]["HIRED"] == 0
    # response rate = (2 - 1 interested - 0 on_hold) / 2
    assert body["applications"]["response_rate_pct"] == 50.0
    assert body["applications"]["interview_rate_pct"] == 100.0
    assert body["matches"]["computed"] >= 1
    assert 0 <= body["matches"]["avg_score"] <= 100
    assert body["jobs"]["analyzed"] >= 1


def test_analytics_empty_user_returns_nulls_not_fakes():
    token = _token("an_empty@user.dev")
    r = client.get("/api/v1/analytics/overview", headers=_h(token))
    body = r.json()
    assert body["applications"]["total"] == 0
    # undefined ratios are null, never a made-up zero-percent trend
    assert body["applications"]["response_rate_pct"] is None
    assert body["matches"]["avg_score"] is None
    assert body["matches"]["verdicts"] == {"strong_match": 0, "likely_match": 0, "weak_match": 0}


def test_analytics_skill_coverage_from_profile_and_jd():
    token = _token("an_sk@user.dev")
    ids = _seed(token)
    r = client.get("/api/v1/analytics/skills", headers=_h(token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"] == "database"
    assert set(body["profile_skills"]) == {"python", "fastapi", "sql"}
    assert body["analyzed_jobs"] >= 1
    covered = set(body["covered"])
    gaps = {g["skill"] for g in body["gaps"]}
    assert covered | gaps == set(x["skill"] for x in body["job_demand"])
    assert "python" in covered  # profile really lists it
    if body["coverage_pct"] is not None:
        assert 0 <= body["coverage_pct"] <= 100

    # timeline lists real events, newest first; a fresh application row has no
    # timestamp yet (updated_at is onupdate-only), so exercise a status move
    apps = client.get("/api/v1/applications", headers=_h(token)).json()
    app_id = next(a["id"] for a in apps if a["job_id"] == ids["acme-1001"])
    assert client.patch(f"/api/v1/applications/{app_id}", headers=_h(token), json={"status": "APPLIED"}).status_code == 200
    tl = client.get("/api/v1/analytics/timeline", headers=_h(token)).json()
    assert len(tl) >= 1
    assert any(e["type"] == "application" for e in tl)
    assert [e["ts"] for e in tl] == sorted((e["ts"] for e in tl), reverse=True)


def test_analytics_isolated_per_user():
    a = _token("an_a@user.dev")
    b = _token("an_b@user.dev")
    _seed(a)
    assert client.get("/api/v1/analytics/overview", headers=_h(b)).json()["applications"]["total"] == 0
    assert client.get("/api/v1/analytics/skills", headers=_h(b)).json()["analyzed_jobs"] == 0
