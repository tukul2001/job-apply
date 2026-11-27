import pathlib

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import engine, Base

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)

SAMPLE = (pathlib.Path(__file__).parent / "data" / "sample_jobs.json").read_text()

STATUS_COUNT = 13


def _token(email: str) -> str:
    client.post("/api/v1/auth/register", json={"email": email, "password": "s3cret!pass"})
    r = client.post("/api/v1/auth/token", data={"username": email, "password": "s3cret!pass"})
    return r.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _job_ids(token: str) -> dict:
    files = {"file": ("jobs.json", SAMPLE.encode(), "application/json")}
    client.post("/api/v1/jobs/ingest-file", headers=_h(token), files=files)
    listing = client.get("/api/v1/jobs", headers=_h(token)).json()
    return {j["external_id"]: j["id"] for j in listing}


def test_statuses_endpoint_lists_all_13_with_terminal_flags():
    token = _token("app_status@user.dev")
    r = client.get("/api/v1/applications/statuses", headers=_h(token))
    assert r.status_code == 200, r.text
    statuses = r.json()
    assert len(statuses) == STATUS_COUNT
    names = [s["name"] for s in statuses]
    assert {"HIRED", "REJECTED", "WITHDRAWN"} <= set(names)
    by_name = {s["name"]: s for s in statuses}
    assert by_name["HIRED"]["terminal"] is True
    assert by_name["APPLIED"]["terminal"] is False


def test_create_get_patch_delete_application_lifecycle():
    token = _token("app_lc@user.dev")
    ids = _job_ids(token)
    job = ids["acme-1001"]

    r = client.post(f"/api/v1/applications/{job}", headers=_h(token), json={"status": "APPLIED"})
    assert r.status_code == 201, r.text
    app_id = r.json()["id"]
    assert r.json()["status"] == "APPLIED"

    # one per (user, job): re-create updates, does not duplicate
    r2 = client.post(f"/api/v1/applications/{job}", headers=_h(token), json={"status": "SCREENING_CALL"})
    assert r2.json()["id"] == app_id
    assert r2.json()["status"] == "SCREENING_CALL"
    rows = [a for a in client.get("/api/v1/applications", headers=_h(token)).json() if a["job_id"] == job]
    assert len(rows) == 1

    # kanban drag = PATCH
    r3 = client.patch(f"/api/v1/applications/{app_id}", headers=_h(token), json={"status": "OFFER_RECEIVED"})
    assert r3.status_code == 200
    assert r3.json()["status"] == "OFFER_RECEIVED"

    assert client.delete(f"/api/v1/applications/{app_id}", headers=_h(token)).status_code == 204
    assert client.get(f"/api/v1/applications/{app_id}", headers=_h(token)).status_code == 404


def test_invalid_status_rejected():
    token = _token("app_bad@user.dev")
    ids = _job_ids(token)
    r = client.post(f"/api/v1/applications/{ids['acme-1001']}", headers=_h(token), json={"status": "VACATION"})
    assert r.status_code == 422
    r2 = client.get("/api/v1/applications", headers=_h(token), params={"status": "VACATION"})
    assert r2.status_code == 422


def test_board_renders_all_13_columns_and_table_filtering():
    token = _token("app_board@user.dev")
    ids = _job_ids(token)

    client.post(f"/api/v1/applications/{ids['acme-1001']}", headers=_h(token), json={"status": "APPLIED"})
    client.post(f"/api/v1/applications/{ids['acme-1002']}", headers=_h(token), json={"status": "TECHNICAL_INTERVIEW"})
    client.post(f"/api/v1/applications/{ids['globex-2001']}", headers=_h(token), json={})

    board = client.get("/api/v1/applications/board", headers=_h(token)).json()
    assert len(board["columns"]) == STATUS_COUNT
    assert board["total"] == 3
    assert len(board["columns"]["APPLIED"]) == 1
    assert len(board["columns"]["TECHNICAL_INTERVIEW"]) == 1
    assert board["columns"]["HIRED"] == []  # empty columns still present

    # table view with status filter
    filtered = client.get(
        "/api/v1/applications", headers=_h(token), params={"status": "APPLIED"}
    ).json()
    assert len(filtered) == 1 and filtered[0]["job_id"] == ids["acme-1001"]


def test_application_isolation_between_users():
    a = _token("app_iso_a@user.dev")
    b = _token("app_iso_b@user.dev")
    ids_a = _job_ids(a)
    ids_b = _job_ids(b)

    app_a = client.post(
        f"/api/v1/applications/{ids_a['acme-1001']}", headers=_h(a), json={"status": "APPLIED"}
    ).json()

    # B cannot read or mutate A's application
    assert client.get(f"/api/v1/applications/{app_a['id']}", headers=_h(b)).status_code == 404
    r = client.patch(f"/api/v1/applications/{app_a['id']}", headers=_h(b), json={"status": "HIRED"})
    assert r.status_code == 404

    # B cannot create an application for A's owned job...
    # but ingested jobs are shared (user_id NULL), so B can apply to the same
    # shared posting with their own row.
    app_b = client.post(
        f"/api/v1/applications/{ids_b['acme-1001']}", headers=_h(b), json={"status": "INTERESTED"}
    ).json()
    assert app_b["id"] != app_a["id"]
    board_b = client.get("/api/v1/applications/board", headers=_h(b)).json()
    assert board_b["total"] == 1
