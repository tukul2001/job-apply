import pathlib
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base
from app.services.browser import automation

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


def _application(token: str, status: str = "INTERESTED") -> int:
    files = {"file": ("jobs.json", SAMPLE.encode(), "application/json")}
    client.post("/api/v1/jobs/ingest-file", headers=_h(token), files=files)
    jobs = client.get("/api/v1/jobs", headers=_h(token)).json()
    job_id = {j["external_id"]: j["id"] for j in jobs}["acme-1001"]
    a = client.post(f"/api/v1/applications/{job_id}", headers=_h(token), json={"status": status}).json()
    return a["id"]


def _create_session(token: str, application_id: int) -> dict:
    r = client.post(
        "/api/v1/browser/sessions",
        headers=_h(token),
        json={"application_id": application_id, "url": "http://127.0.0.1:9/app"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_approval_gate_blocks_run_without_approval(monkeypatch):
    token = _token("gate@user.dev")
    app_id = _application(token)
    session = _create_session(token, app_id)
    assert session["status"] == "PENDING_APPROVAL"
    assert session["approval_token"]  # shown exactly once, at creation

    # running without approval is refused — even if the engine would succeed
    def never_called(url, facts, timeout_ms=15000):
        raise AssertionError("automation ran without approval")

    monkeypatch.setattr(automation, "run", never_called)
    r = client.post(f"/api/v1/browser/sessions/{session['id']}/run", headers=_h(token))
    assert r.status_code == 409

    # wrong token is refused
    bad = client.post(
        f"/api/v1/browser/sessions/{session['id']}/approve",
        headers=_h(token),
        json={"token": "not-the-token"},
    )
    assert bad.status_code == 403

    # correct one-time token approves
    ok = client.post(
        f"/api/v1/browser/sessions/{session['id']}/approve",
        headers=_h(token),
        json={"token": session["approval_token"]},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "APPROVED"

    # approved run executes, fills, stops BEFORE submit
    monkeypatch.setattr(
        automation,
        "run",
        lambda url, facts, timeout_ms=15000: {
            "status": "FILLED_READY_FOR_HUMAN",
            "blocked_reason": None,
            "steps": [{"ts": "t", "event": "filled", "detail": "'full name' = Ada"}],
            "error": None,
            "screenshot_bytes": b"png-bytes",
        },
    )
    run = client.post(f"/api/v1/browser/sessions/{session['id']}/run", headers=_h(token))
    assert run.status_code == 200, run.text
    assert run.json()["status"] == "FILLED_READY_FOR_HUMAN"

    # only after a run reached ready-state, a human confirmation applies
    denied = client.post(
        f"/api/v1/browser/sessions/{session['id']}/confirm",
        headers=_h(token),
        json={"confirmed_by_human": False},
    )
    assert denied.status_code == 400
    conf = client.post(f"/api/v1/browser/sessions/{session['id']}/confirm", headers=_h(token))
    assert conf.status_code == 200
    assert conf.json()["status"] == "COMPLETED"
    apps = client.get("/api/v1/applications", headers=_h(token)).json()
    assert [a for a in apps if a["id"] == app_id][0]["status"] == "APPLIED"


def test_blocked_run_cannot_be_confirmed_applied(monkeypatch):
    token = _token("blocked@user.dev")
    app_id = _application(token)
    session = _create_session(token, app_id)
    client.post(
        f"/api/v1/browser/sessions/{session['id']}/approve",
        headers=_h(token),
        json={"token": session["approval_token"]},
    )
    monkeypatch.setattr(
        automation,
        "run",
        lambda url, facts, timeout_ms=15000: {
            "status": "BLOCKED_EXTERNAL",
            "blocked_reason": "captcha",
            "steps": [{"ts": "t", "event": "blocker", "detail": "captcha"}],
            "error": None,
            "screenshot_bytes": b"",
        },
    )
    r = client.post(f"/api/v1/browser/sessions/{session['id']}/run", headers=_h(token))
    assert r.json()["status"] == "BLOCKED_EXTERNAL"
    assert r.json()["blocked_reason"] == "captcha"

    # automation stopped hard; nothing was submitted, confirm must refuse
    conf = client.post(f"/api/v1/browser/sessions/{session['id']}/confirm", headers=_h(token))
    assert conf.status_code == 409
    apps = client.get("/api/v1/applications", headers=_h(token)).json()
    assert [a for a in apps if a["id"] == app_id][0]["status"] == "INTERESTED"


def test_session_isolation_between_users():
    a = _token("iso_br_a@user.dev")
    b = _token("iso_br_b@user.dev")
    app_a = _application(a)
    session = _create_session(a, app_a)

    assert client.get(f"/api/v1/browser/sessions/{session['id']}", headers=_h(b)).status_code == 404
    r = client.post(
        f"/api/v1/browser/sessions/{session['id']}/approve", headers=_h(b), json={"token": session["approval_token"]}
    )
    assert r.status_code == 404
    assert client.get("/api/v1/browser/sessions", headers=_h(b)).json() == []


def test_cancel_prevents_run(monkeypatch):
    token = _token("cancel@user.dev")
    app_id = _application(token)
    session = _create_session(token, app_id)
    client.post(f"/api/v1/browser/sessions/{session['id']}/cancel", headers=_h(token))
    r = client.post(f"/api/v1/browser/sessions/{session['id']}/run", headers=_h(token))
    assert r.status_code == 409


# ---------------- real Playwright smoke test (local page, no internet) ----------------

FORM_PAGE = b"""<!doctype html><html><body>
<form method="post">
  <label for="fullname">Full name</label><input id="fullname" name="fullname">
  <label for="email">Email address</label><input id="email" name="email">
  <label for="why">Why do you want this job?</label><textarea id="why" name="why"></textarea>
  <button type="submit" name="submit" value="yes">Apply now</button>
</form></body></html>"""

SUBMITTED_PAGE = b"<html><body>SUBMITTED</body></html>"


class _Handler(BaseHTTPRequestHandler):
    submitted = False

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(FORM_PAGE)

    def do_POST(self):
        _Handler.submitted = True
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(SUBMITTED_PAGE)

    def log_message(self, *args):
        pass


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_real_playwright_fill_never_clicks_submit(tmp_path):
    """Proves the safety rules on a real browser + real form: fields get the
    candidate's own values, and the submit button is NOT clicked."""
    _Handler.submitted = False
    port = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        result = automation.run(
            f"http://127.0.0.1:{port}/",
            {"name": "Ada Lovelace", "email": "ada@example.dev", "summary": "I build FastAPI services.", "skills": ["Python"]},
        )
        assert result["status"] == "FILLED_READY_FOR_HUMAN", result
        assert result["screenshot_bytes"], "expected a screenshot"
        events = {s["event"] for s in result["steps"]}
        assert "filled" in events
        assert "submit-button-found" in events
        assert _Handler.submitted is False, "automation must never POST/submit the form"
    finally:
        server.shutdown()
        server.server_close()
