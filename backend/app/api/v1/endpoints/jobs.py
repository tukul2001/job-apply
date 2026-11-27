from fastapi import APIRouter, Depends, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Job, User
from app.schemas.jobs import IngestIn, JobIn, JobOut
from app.services.auth.service import get_current_user
from app.services.jobs import service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/sources")
def list_sources(user: User = Depends(get_current_user)):
    return {"sources": service.available_sources()}


@router.post("", response_model=JobOut, status_code=201)
def create_job(
    payload: JobIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.create_job(db, user.id, payload)


@router.get("", response_model=list[JobOut])
def list_jobs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    search: str | None = Query(None, max_length=200),
    source: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return service.list_jobs(db, user.id, search, source, limit, offset)


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.get_job(db, user.id, job_id)


@router.delete("/{job_id}", status_code=204)
def delete_job(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service.delete_job(db, user.id, job_id)


@router.post("/ingest", status_code=200)
def ingest_feed(
    payload: IngestIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest jobs from a JSON feed source (local path or URL)."""
    return service.ingest(db, user.id, payload)


@router.post("/ingest-file")
def ingest_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest jobs from an uploaded JSON file."""
    content = file.file.read()
    return service.load_sample_file(db, user.id, content, file.filename or "upload.json")
