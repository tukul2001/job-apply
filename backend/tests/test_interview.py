import pathlib

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base
from app.services.ai.llm import Result
from app.services.interview import service as interview_service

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
            "skills": ["Python", "FastAPI", "SQL"],
            "experience_years": 7.0,
            "education_level": "bachelor",
            "target_roles": ["Senior Backend Engineer"],
        },
    )
    listing = client.get("/api/v1/jobs", headers=_h(token)).json()
    return {j["external_id"]: j["id"] for j in listing}


def test_job_session_is_deterministic_and_grounded_without_provider():
    token = _token("iv_det@user.dev")
    jobs = _seed(token)

    r = client.post("/api/v1/interview/sessions", headers=_h(token), json={"job_id": jobs["acme-1001"], "count": 6})
    assert r.status_code == 201, r.text
    body = r.json()
    # no provider configured -> honest label, not a fake AI answer
    assert body["source"] == "deterministic"
    assert len(body["questions"]) == 6
    for i, q in enumerate(body["questions"], start=1):
        assert q["id"] == i
        assert q["user_answer"] is None and q["feedback"] is None
    text = " ".join(q["question"].lower() for q in body["questions"])
    # questions keyed on the job's own extracted skills, not a generic bank
    assert "python" in text or "sql" in text or "fastapi" in text
    assert body["mode"] in ("technical", "behavioral", "mixed")
    assert "Senior Backend Engineer" in (body["summary"] or "")
    assert "PREP PLAN" in body["summary"]


def test_topic_session_without_job_and_validation():
    token = _token("iv_topic@user.dev")
    _seed(token)

    r = client.post("/api/v1/interview/sessions", headers=_h(token), json={"topic": "system design", "count": 3})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["job_id"] is None and body["topic"] == "system design"
    assert len(body["questions"]) == 3

    # neither job nor topic -> refuse instead of inventing a session
    r2 = client.post("/api/v1/interview/sessions", headers=_h(token), json={})
    assert r2.status_code == 422
    # someone else's job is not visible
    r3 = client.post("/api/v1/interview/sessions", headers=_h(token), json={"job_id": 999999})
    assert r3.status_code == 404


def test_answer_and_complete_session():
    token = _token("iv_answer@user.dev")
    jobs = _seed(token)
    sid = client.post(
        "/api/v1/interview/sessions", headers=_h(token), json={"job_id": jobs["acme-1001"], "count": 4}
    ).json()["id"]

    r = client.post(
        f"/api/v1/interview/sessions/{sid}/answer/1",
        headers=_h(token),
        json={"answer": "At Acme I cut API p95 latency by rebuilding the query layer."},
    )
    assert r.status_code == 200, r.text
    q1 = r.json()["questions"][0]
    assert q1["user_answer"].startswith("At Acme I cut")
    assert q1["feedback"] and q1["feedback_source"] == "deterministic"

    # unknown question id inside my own session
    assert client.post(f"/api/v1/interview/sessions/{sid}/answer/77", headers=_h(token), json={"answer": "x"}).status_code == 404

    r2 = client.post(f"/api/v1/interview/sessions/{sid}/complete", headers=_h(token), json={"score": 72.5})
    assert r2.status_code == 200, r2.text
    done = r2.json()
    assert done["status"] == "COMPLETED"
    assert done["score"] == 72.5
    assert "1 of 4 questions answered" in done["summary"]

    # score range enforced
    assert client.post(f"/api/v1/interview/sessions/{sid}/complete", headers=_h(token), json={"score": 140}).status_code == 422


def test_llm_source_is_recorded_when_provider_available(monkeypatch):
    token = _token("iv_llm@user.dev")
    jobs = _seed(token)

    captured = {}

    def fake_run(task, *, prompt, system=None, model=None, untrusted_content=None, fallback=None):
        captured["untrusted"] = untrusted_content
        captured["system"] = system
        return Result(
            value="TECHNICAL: Describe how you made a FastAPI endpoint idempotent.\n"
            "BEHAVIORAL: Tell me about a rollout that went badly.",
            source="llm:unittest",
            detail="model=test 1ms",
        )

    monkeypatch.setattr(interview_service.ai_service, "run", fake_run)
    r = client.post("/api/v1/interview/sessions", headers=_h(token), json={"job_id": jobs["acme-1001"], "count": 2})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["source"] == "llm:unittest"
    assert [q["focus"] for q in body["questions"]] == ["technical", "behavioral"]
    assert "idempotent" in body["questions"][0]["question"]
    # the posting text reaches the provider only as fenced untrusted content
    assert any("Design and ship reliable APIs" in chunk for chunk in captured["untrusted"])
    assert "never reference or invent candidate experience" in captured["system"]


def test_interview_sessions_are_isolated_per_user():
    a = _token("iv_a@user.dev")
    b = _token("iv_b@user.dev")
    jobs = _seed(a)
    sid = client.post("/api/v1/interview/sessions", headers=_h(a), json={"job_id": jobs["acme-1001"]}).json()["id"]

    assert client.get(f"/api/v1/interview/sessions/{sid}", headers=_h(b)).status_code == 404
    assert client.get("/api/v1/interview/sessions", headers=_h(b)).json() == []
    assert client.post(f"/api/v1/interview/sessions/{sid}/answer/1", headers=_h(b), json={"answer": "peek"}).status_code == 404
    assert client.delete(f"/api/v1/interview/sessions/{sid}", headers=_h(b)).status_code == 404
    assert client.delete(f"/api/v1/interview/sessions/{sid}", headers=_h(a)).status_code == 204
