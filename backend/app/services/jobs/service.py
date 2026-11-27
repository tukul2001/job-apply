"""Job ingestion, search, and per-user ownership service."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Job
from app.schemas.jobs import IngestIn, IngestResult, JobIn
from app.services.jobs.adapters import build_default_registry
from app.services.jobs.source import JobRecord, SourceRegistry

_sources = build_default_registry()


def available_sources() -> list[str]:
    return _sources.names


def _upsert_one(db: Session, user_id: int | None, rec: JobRecord) -> str:
    """Insert-or-update one record for THIS user's view. Returns
    'added' | 'updated' | 'skipped'. Upsert key: (user_id, external_id)."""
    q = db.query(Job).filter_by(external_id=rec.external_id)
    if user_id is None:
        q = q.filter(Job.user_id.is_(None))
    else:
        q = q.filter(Job.user_id == user_id)
    existing = q.first()
    if existing:
        existing.title = rec.title or existing.title
        existing.company = rec.company or existing.company
        existing.location = rec.location or existing.location
        existing.remote = rec.remote
        existing.description = rec.description or existing.description
        existing.url = rec.url or existing.url
        existing.salary_range = rec.salary_range or existing.salary_range
        existing.source = rec.source or existing.source
        if rec.raw:
            existing.raw_data = rec.raw
        db.commit()
        return "updated"

    db.add(
        Job(
            user_id=user_id,
            external_id=rec.external_id,
            title=rec.title,
            company=rec.company or None,
            location=rec.location or None,
            remote=rec.remote,
            description=rec.description or None,
            url=rec.url or None,
            salary_range=rec.salary_range or None,
            source=rec.source or "manual",
            raw_data=rec.raw or None,
        )
    )
    db.commit()
    return "added"


def create_job(db: Session, user_id: int, payload: JobIn) -> Job:
    """Manually enter a job. Always creates a new record (no dedupe —
    dedup happens at ingestion via external_id)."""
    job = Job(
        user_id=user_id,
        external_id=payload.external_id or None,
        title=payload.title,
        company=payload.company or None,
        location=payload.location or None,
        remote=payload.remote,
        description=payload.description or None,
        url=payload.url or None,
        salary_range=payload.salary_range or None,
        source=payload.source or "manual",
        raw_data=payload.model_dump(exclude_none=True),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def list_jobs(
    db: Session,
    user_id: int,
    search: str | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Job]:
    """User's jobs (their own + shared/manual), optionally filtered."""
    q = db.query(Job).filter(
        (Job.user_id == user_id) | (Job.user_id.is_(None))
    )
    if search:
        needle = f"%{search}%"
        q = q.filter(
            (Job.title.ilike(needle))
            | (Job.company.ilike(needle))
            | (Job.location.ilike(needle))
        )
    if source:
        q = q.filter(Job.source == source)
    return q.order_by(Job.created_at.desc()).offset(offset).limit(limit).all()


def get_job(db: Session, user_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    # Jobs are scoped: user's own, or system-shared (user_id IS NULL).
    if job.user_id is not None and job.user_id != user_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def delete_job(db: Session, user_id: int, job_id: int) -> None:
    job = get_job(db, user_id, job_id)
    if job.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cannot delete system job")
    db.delete(job)
    db.commit()


def ingest(db: Session, user_id: int, payload: IngestIn) -> IngestResult:
    adapter = _sources.get(payload.source)
    if adapter is None:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown source '{payload.source}'. Available: {available_sources()}",
        )
    try:
        records: list[JobRecord] = adapter.fetch(payload.url)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Source fetch failed: {exc}")

    counts = {"added": 0, "updated": 0, "skipped": 0}
    for rec in records[: payload.limit]:
        outcome = _upsert_one(db, user_id, rec)
        counts[outcome] += 1

    return IngestResult(
        source=payload.source,
        total=len(records),
        added=counts["added"],
        updated=counts["updated"],
        skipped=counts["skipped"],
    )


def load_sample_file(db: Session, user_id: int, file_content: bytes, filename: str) -> IngestResult:
    """Ingest from an uploaded JSON file (used by the browser form)."""
    try:
        data = json.loads(file_content)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}")

    items = data.get("jobs") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise HTTPException(
            status_code=400,
            detail="JSON must be a list of jobs or {'jobs': [...]} with title fields",
        )

    adapter = _sources.get("json_feed")
    records = [adapter._to_record(item) for item in items]

    counts = {"added": 0, "updated": 0, "skipped": 0}
    for rec in records:
        outcome = _upsert_one(db, user_id, rec)
        counts[outcome] += 1

    return IngestResult(
        source="json_file",
        total=len(records),
        added=counts["added"],
        updated=counts["updated"],
        skipped=counts["skipped"],
    )
