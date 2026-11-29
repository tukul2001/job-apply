"""API endpoints for Job Discovery."""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.job_discovery import (
    DiscoveredJob,
    NormalizedJob,
    JobAlert,
    JobMonitorConfig,
    ScrapingJob,
    JobSource,
    JobType,
    JobLevel,
    JobStatus,
)
from app.schemas.job_discovery import (
    DiscoveredJobResponse,
    NormalizedJobResponse,
    NormalizedJobCreate,
    NormalizedJobUpdate,
    JobAlertResponse,
    JobAlertCreate,
    JobAlertUpdate,
    JobMonitorConfigResponse,
    JobMonitorConfigCreate,
    JobMonitorConfigUpdate,
    ScrapingJobResponse,
)
from app.services.auth.service import get_current_user
from app.models.models import User
from app.services.job_discovery.aggregator import JobAggregator
from app.services.job_discovery.normalizer import JobNormalizer
from app.services.job_discovery.monitor import JobMonitor

router = APIRouter(prefix="/job-discovery", tags=["job-discovery"])


# ── Discovered Jobs ────────────────────────────────────────────────

@router.get("/discovered", response_model=List[DiscoveredJobResponse])
def list_discovered_jobs(
    source: Optional[JobSource] = Query(default=None),
    normalized: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List discovered jobs with optional filters."""
    query = db.query(DiscoveredJob)
    if source:
        query = query.filter(DiscoveredJob.source == source)
    if normalized is not None:
        query = query.filter(DiscoveredJob.normalized == normalized)
    return query.order_by(DiscoveredJob.scraped_at.desc()).offset(offset).limit(limit).all()


@router.get("/discovered/{job_id}", response_model=DiscoveredJobResponse)
def get_discovered_job(
    job_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific discovered job."""
    job = db.query(DiscoveredJob).filter(DiscoveredJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Discovered job not found")
    return job


# ── Normalized Jobs ────────────────────────────────────────────────

@router.get("/jobs", response_model=List[NormalizedJobResponse])
def list_normalized_jobs(
    status: Optional[JobStatus] = Query(default=JobStatus.ACTIVE),
    job_type: Optional[JobType] = Query(default=None),
    job_level: Optional[JobLevel] = Query(default=None),
    remote_type: Optional[str] = Query(default=None),
    company: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List normalized jobs with filters."""
    query = db.query(NormalizedJob)

    if status:
        query = query.filter(NormalizedJob.status == status)
    if job_type:
        query = query.filter(NormalizedJob.job_type == job_type)
    if job_level:
        query = query.filter(NormalizedJob.job_level == job_level)
    if remote_type:
        query = query.filter(NormalizedJob.remote_type == remote_type)
    if company:
        query = query.filter(NormalizedJob.company_name.ilike(f"%{company}%"))
    if location:
        query = query.filter(NormalizedJob.location.ilike(f"%{location}%"))
    if search:
        query = query.filter(
            NormalizedJob.title.ilike(f"%{search}%") |
            NormalizedJob.company_name.ilike(f"%{search}%") |
            NormalizedJob.description.ilike(f"%{search}%")
        )

    return query.order_by(NormalizedJob.posted_date.desc().nullslast()).offset(offset).limit(limit).all()


@router.get("/jobs/{job_id}", response_model=NormalizedJobResponse)
def get_normalized_job(
    job_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific normalized job."""
    job = db.query(NormalizedJob).filter(NormalizedJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs", response_model=NormalizedJobResponse, status_code=201)
def create_normalized_job(
    payload: NormalizedJobCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Manually create a normalized job."""
    job = NormalizedJob(**payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.patch("/jobs/{job_id}", response_model=NormalizedJobResponse)
def update_normalized_job(
    job_id: int,
    payload: NormalizedJobUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a normalized job."""
    job = db.query(NormalizedJob).filter(NormalizedJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, field, value)

    db.commit()
    db.refresh(job)
    return job


@router.delete("/jobs/{job_id}")
def delete_normalized_job(
    job_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a normalized job (soft delete - mark as archived)."""
    job = db.query(NormalizedJob).filter(NormalizedJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = JobStatus.ARCHIVED
    db.commit()
    return {"message": "Job archived"}


# ── Job Scraping ──────────────────────────────────────────────────

@router.post("/scrape")
async def run_scraping_job(
    source: JobSource,
    keywords: Optional[List[str]] = Query(default=None),
    location: Optional[str] = Query(default=None),
    job_type: Optional[JobType] = Query(default=None),
    job_level: Optional[JobLevel] = Query(default=None),
    remote_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    company_name: Optional[str] = Query(default=None),
    career_url: Optional[str] = Query(default=None),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Run a scraping job for a specific source."""
    aggregator = JobAggregator(db)

    search_params = {
        "keywords": keywords,
        "location": location,
        "job_type": job_type.value if job_type else None,
        "job_level": job_level.value if job_level else None,
        "remote_only": remote_only,
        "page": page,
        "limit": limit,
    }

    if source == JobSource.COMPANY_CAREERS:
        if not company_name or not career_url:
            raise HTTPException(
                status_code=400,
                detail="company_name and career_url required for company careers source"
            )

    result = await aggregator.run_scraping_job(
        source=source,
        search_params=search_params,
        company_name=company_name,
        career_url=career_url,
    )

    return {
        "job_id": result.job_id,
        "source": result.source.value,
        "status": result.status,
        "jobs_found": result.jobs_found,
        "jobs_new": result.jobs_new,
        "jobs_updated": result.jobs_updated,
        "error_message": result.error_message,
    }


@router.post("/scrape/multi")
async def run_multi_source_scraping(
    sources: List[JobSource],
    keywords: Optional[List[str]] = Query(default=None),
    location: Optional[str] = Query(default=None),
    job_type: Optional[JobType] = Query(default=None),
    job_level: Optional[JobLevel] = Query(default=None),
    remote_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    company_configs: Optional[dict] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Run scraping across multiple sources."""
    aggregator = JobAggregator(db)

    search_params = {
        "keywords": keywords,
        "location": location,
        "job_type": job_type.value if job_type else None,
        "job_level": job_level.value if job_level else None,
        "remote_only": remote_only,
        "limit": limit,
    }

    results = await aggregator.scrape_multiple_sources(
        sources=sources,
        search_params=search_params,
        company_configs=company_configs,
    )

    return {
        source.value: {
            "status": result.status,
            "jobs_found": result.jobs_found,
            "error_message": result.error_message,
        }
        for source, result in results.items()
    }


@router.get("/scraping-history", response_model=List[ScrapingJobResponse])
def get_scraping_history(
    source: Optional[JobSource] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get scraping job history."""
    aggregator = JobAggregator(db)
    return aggregator.get_scraping_history(source=source, limit=limit, offset=offset)


# ── Job Normalization ─────────────────────────────────────────────

@router.post("/normalize/batch")
def normalize_discovered_jobs(
    discovered_job_ids: List[int],
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Normalize a batch of discovered jobs."""
    normalizer = JobNormalizer(db)
    discovered_jobs = db.query(DiscoveredJob).filter(DiscoveredJob.id.in_(discovered_job_ids)).all()

    stats = normalizer.process_batch(discovered_jobs)
    return stats


@router.post("/normalize/{discovered_job_id}")
def normalize_single_job(
    discovered_job_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Normalize a single discovered job."""
    normalizer = JobNormalizer(db)
    discovered = db.query(DiscoveredJob).filter(DiscoveredJob.id == discovered_job_id).first()

    if not discovered:
        raise HTTPException(status_code=404, detail="Discovered job not found")

    normalized = normalizer.process_discovered_job(discovered)
    return {"normalized_job_id": normalized.id, "status": "created"}


# ── Job Alerts ────────────────────────────────────────────────────

@router.get("/alerts", response_model=List[JobAlertResponse])
def list_job_alerts(
    active: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List user's job alerts."""
    query = db.query(JobAlert).filter(JobAlert.user_id == user.id)
    if active is not None:
        query = query.filter(JobAlert.active == active)
    return query.order_by(JobAlert.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/alerts/{alert_id}", response_model=JobAlertResponse)
def get_job_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific job alert."""
    alert = db.query(JobAlert).filter(
        JobAlert.id == alert_id,
        JobAlert.user_id == user.id
    ).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Job alert not found")
    return alert


@router.post("/alerts", response_model=JobAlertResponse, status_code=201)
def create_job_alert(
    payload: JobAlertCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a new job alert."""
    alert = JobAlert(**payload.model_dump(), user_id=user.id)
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


@router.patch("/alerts/{alert_id}", response_model=JobAlertResponse)
def update_job_alert(
    alert_id: int,
    payload: JobAlertUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a job alert."""
    alert = db.query(JobAlert).filter(
        JobAlert.id == alert_id,
        JobAlert.user_id == user.id
    ).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Job alert not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(alert, field, value)

    db.commit()
    db.refresh(alert)
    return alert


@router.delete("/alerts/{alert_id}")
def delete_job_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a job alert."""
    alert = db.query(JobAlert).filter(
        JobAlert.id == alert_id,
        JobAlert.user_id == user.id
    ).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Job alert not found")

    db.delete(alert)
    db.commit()
    return {"message": "Job alert deleted"}


@router.post("/alerts/{alert_id}/check")
async def check_job_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Manually check a job alert for new matches."""
    alert = db.query(JobAlert).filter(
        JobAlert.id == alert_id,
        JobAlert.user_id == user.id
    ).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Job alert not found")

    monitor = JobMonitor(db)
    matches = monitor.match_jobs_for_alert(alert)

    # Update last sent
    alert.last_sent_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "alert_id": alert_id,
        "matches_found": len(matches),
        "jobs": [{"id": j.id, "title": j.title, "company": j.company_name} for j in matches[:20]],
    }


# ── Job Monitor Configs ───────────────────────────────────────────

@router.get("/monitors", response_model=List[JobMonitorConfigResponse])
def list_monitor_configs(
    active: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List user's job monitor configurations."""
    query = db.query(JobMonitorConfig).filter(JobMonitorConfig.user_id == user.id)
    if active is not None:
        query = query.filter(JobMonitorConfig.active == active)
    return query.order_by(JobMonitorConfig.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/monitors/{config_id}", response_model=JobMonitorConfigResponse)
def get_monitor_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific monitor config."""
    config = db.query(JobMonitorConfig).filter(
        JobMonitorConfig.id == config_id,
        JobMonitorConfig.user_id == user.id
    ).first()
    if not config:
        raise HTTPException(status_code=404, detail="Monitor config not found")
    return config


@router.post("/monitors", response_model=JobMonitorConfigResponse, status_code=201)
def create_monitor_config(
    payload: JobMonitorConfigCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a new job monitor configuration."""
    config = JobMonitorConfig(**payload.model_dump(), user_id=user.id)
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


@router.patch("/monitors/{config_id}", response_model=JobMonitorConfigResponse)
def update_monitor_config(
    config_id: int,
    payload: JobMonitorConfigUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a monitor configuration."""
    config = db.query(JobMonitorConfig).filter(
        JobMonitorConfig.id == config_id,
        JobMonitorConfig.user_id == user.id
    ).first()
    if not config:
        raise HTTPException(status_code=404, detail="Monitor config not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(config, field, value)

    db.commit()
    db.refresh(config)
    return config


@router.delete("/monitors/{config_id}")
def delete_monitor_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a monitor configuration."""
    config = db.query(JobMonitorConfig).filter(
        JobMonitorConfig.id == config_id,
        JobMonitorConfig.user_id == user.id
    ).first()
    if not config:
        raise HTTPException(status_code=404, detail="Monitor config not found")

    db.delete(config)
    db.commit()
    return {"message": "Monitor config deleted"}


@router.post("/monitors/{config_id}/check")
async def check_monitor_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Manually check a monitor configuration."""
    config = db.query(JobMonitorConfig).filter(
        JobMonitorConfig.id == config_id,
        JobMonitorConfig.user_id == user.id
    ).first()
    if not config:
        raise HTTPException(status_code=404, detail="Monitor config not found")

    monitor = JobMonitor(db)
    new_jobs = await monitor._check_company(config)

    return {
        "config_id": config_id,
        "new_jobs_found": len(new_jobs),
        "jobs": [{"id": j.id, "title": j.title, "company": j.company_name} for j in new_jobs[:20]],
    }


# ── Scheduled Monitoring ──────────────────────────────────────────

@router.post("/monitor/run-checks")
async def run_scheduled_checks(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Run all scheduled monitoring checks (admin only in production)."""
    monitor = JobMonitor(db)
    results = await monitor.run_scheduled_checks()
    return results