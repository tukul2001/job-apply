"""API endpoints for Job Discovery Integrations."""
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.integrations import JobProvider, IntegrationCredential, JobSyncLog
from app.schemas.integrations import (
    JobProviderResponse,
    JobProviderCreate,
    JobProviderUpdate,
    IntegrationCredentialResponse,
    IntegrationCredentialCreate,
    IntegrationCredentialUpdate,
    JobSyncLogResponse,
    SyncProviderRequest,
    SyncAllProvidersRequest,
    ProviderSyncStats,
)
from app.services.auth.service import get_current_user
from app.models.models import User
from app.services.integrations.sync_service import SyncService
from app.services.integrations.credential_service import CredentialService
from app.services.integrations.provider_factory import ProviderFactory
from app.services.integrations.scheduler import IntegrationScheduler

router = APIRouter(prefix="/integrations", tags=["integrations"])

# Store scheduler instance for lifespan management
_scheduler_instance: Optional[IntegrationScheduler] = None


def get_scheduler(db: Session = Depends(get_db)) -> IntegrationScheduler:
    """Get or create scheduler instance."""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = IntegrationScheduler(db)
    return _scheduler_instance


# ── Job Providers ─────────────────────────────────────────────────────

@router.get("/providers", response_model=List[JobProviderResponse])
def list_providers(
    enabled: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List all job providers."""
    query = db.query(JobProvider)
    if enabled is not None:
        query = query.filter(JobProvider.enabled == enabled)
    return query.order_by(JobProvider.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/providers/{provider_id}", response_model=JobProviderResponse)
def get_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific job provider."""
    provider = db.query(JobProvider).filter(JobProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@router.post("/providers", response_model=JobProviderResponse, status_code=201)
def create_provider(
    payload: JobProviderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a new job provider configuration."""
    # Check if provider with this source_type already exists
    existing = db.query(JobProvider).filter(
        JobProvider.source_type == payload.source_type
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Provider with source_type '{payload.source_type}' already exists"
        )

    provider = JobProvider(**payload.model_dump())
    db.add(provider)
    db.commit()
    db.refresh(provider)

    # Schedule sync if enabled
    if provider.enabled:
        scheduler = get_scheduler(db)
        scheduler.add_provider_sync_job(provider)

    return provider


@router.patch("/providers/{provider_id}", response_model=JobProviderResponse)
def update_provider(
    provider_id: int,
    payload: JobProviderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a job provider configuration."""
    provider = db.query(JobProvider).filter(JobProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    was_enabled = provider.enabled

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(provider, field, value)

    db.commit()
    db.refresh(provider)

    # Handle scheduler updates
    scheduler = get_scheduler(db)
    if was_enabled and not provider.enabled:
        scheduler.remove_provider_sync_job(provider_id)
    elif not was_enabled and provider.enabled:
        scheduler.add_provider_sync_job(provider)
    elif provider.enabled:
        scheduler.reschedule_provider(provider)

    return provider


@router.delete("/providers/{provider_id}")
def delete_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a job provider configuration."""
    provider = db.query(JobProvider).filter(JobProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    scheduler = get_scheduler(db)
    scheduler.remove_provider_sync_job(provider_id)

    db.delete(provider)
    db.commit()
    return {"message": "Provider deleted"}


@router.get("/providers/available/types", response_model=List[Dict[str, str]])
def get_available_provider_types():
    """Get list of available provider types that can be configured."""
    factory = ProviderFactory()
    return [
        {"type": pt, "name": pt.replace("_", " ").title()}
        for pt in factory.get_available_providers()
    ]


# ── Integration Credentials ───────────────────────────────────────────

@router.get("/credentials", response_model=List[IntegrationCredentialResponse])
def list_credentials(
    provider_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List user's integration credentials."""
    cred_service = CredentialService(db)
    return cred_service.list_user_credentials(
        user_id=user.id,
        provider_id=provider_id,
        limit=limit,
        offset=offset
    )


@router.get("/credentials/{credential_id}", response_model=IntegrationCredentialResponse)
def get_credential(
    credential_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get a specific credential (without decrypted value)."""
    cred_service = CredentialService(db)
    cred = cred_service.get_credential(credential_id, user.id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    return cred


@router.post("/credentials", response_model=IntegrationCredentialResponse, status_code=201)
def create_credential(
    payload: IntegrationCredentialCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a new encrypted credential for a provider."""
    cred_service = CredentialService(db)

    # Verify provider exists
    provider = db.query(JobProvider).filter(JobProvider.id == payload.provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    cred = cred_service.create_credential(
        user_id=user.id,
        provider_id=payload.provider_id,
        credential_type=payload.credential_type,
        key_name=payload.key_name,
        value=payload.value
    )
    return cred


@router.patch("/credentials/{credential_id}", response_model=IntegrationCredentialResponse)
def update_credential(
    credential_id: int,
    payload: IntegrationCredentialUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a credential."""
    cred_service = CredentialService(db)
    cred = cred_service.update_credential(credential_id, user.id, payload.value)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found or access denied")
    return cred


@router.delete("/credentials/{credential_id}")
def delete_credential(
    credential_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a credential."""
    cred_service = CredentialService(db)
    success = cred_service.delete_credential(credential_id, user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Credential not found or access denied")
    return {"message": "Credential deleted"}


# ── Sync Operations ───────────────────────────────────────────────────

@router.post("/sync", response_model=JobSyncLogResponse)
async def sync_provider(
    payload: SyncProviderRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Sync jobs from a specific provider."""
    sync_service = SyncService(db)
    cred_service = CredentialService(db)

    # Get the API key from credentials
    api_key = cred_service.get_provider_credential(user.id, payload.provider_id)
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="No credentials found for this provider. Please add credentials first."
        )

    # Run sync
    sync_log = sync_service.sync_provider(
        provider_id=payload.provider_id,
        search_params=payload.search_params,
        credentials={"api_key": api_key}
    )

    return sync_log


@router.post("/sync/all", response_model=List[JobSyncLogResponse])
async def sync_all_providers(
    payload: SyncAllProvidersRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Sync jobs from all enabled providers with user credentials."""
    sync_service = SyncService(db)
    results = sync_service.sync_all_providers(
        search_params=payload.search_params,
        user_id=user.id
    )
    return results


@router.get("/sync/history/{provider_id}", response_model=List[JobSyncLogResponse])
def get_sync_history(
    provider_id: int,
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get sync history for a provider."""
    sync_service = SyncService(db)
    return sync_service.get_sync_history(provider_id, limit)


@router.get("/sync/stats/{provider_id}", response_model=ProviderSyncStats)
def get_provider_sync_stats(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get sync statistics for a provider."""
    sync_service = SyncService(db)
    logs = sync_service.get_sync_history(provider_id, limit=100)

    if not logs:
        return ProviderSyncStats(
            provider_id=provider_id,
            total_syncs=0,
            successful_syncs=0,
            failed_syncs=0,
            total_jobs_found=0,
            total_jobs_new=0,
            total_jobs_updated=0,
            avg_sync_duration_ms=0,
            last_sync_at=None,
            last_sync_status=None,
        )

    total = len(logs)
    successful = sum(1 for l in logs if l.status == "completed")
    failed = sum(1 for l in logs if l.status == "failed")
    total_jobs_found = sum(l.jobs_found or 0 for l in logs)
    total_jobs_new = sum(l.jobs_new or 0 for l in logs)
    total_jobs_updated = sum(l.jobs_updated or 0 for l in logs)
    durations = [l.sync_duration_ms for l in logs if l.sync_duration_ms]
    avg_duration = sum(durations) / len(durations) if durations else 0

    return ProviderSyncStats(
        provider_id=provider_id,
        total_syncs=total,
        successful_syncs=successful,
        failed_syncs=failed,
        total_jobs_found=total_jobs_found,
        total_jobs_new=total_jobs_new,
        total_jobs_updated=total_jobs_updated,
        avg_sync_duration_ms=int(avg_duration),
        last_sync_at=logs[0].created_at if logs else None,
        last_sync_status=logs[0].status if logs else None,
    )


# ── Scheduler Management ──────────────────────────────────────────────

@router.get("/scheduler/status")
def get_scheduler_status(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get scheduler status and scheduled jobs."""
    scheduler = get_scheduler(db)
    jobs = scheduler.scheduler.get_jobs()

    job_list = []
    for job in jobs:
        job_list.append({
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger),
        })

    return {
        "running": scheduler.is_running(),
        "jobs": job_list,
    }


@router.post("/scheduler/start")
def start_scheduler(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Start the integration scheduler."""
    scheduler = get_scheduler(db)
    if not scheduler.is_running():
        scheduler.start()
        # Re-add all enabled providers
        providers = db.query(JobProvider).filter(JobProvider.enabled == True).all()
        for provider in providers:
            scheduler.add_provider_sync_job(provider)
    return {"message": "Scheduler started", "running": scheduler.is_running()}


@router.post("/scheduler/stop")
def stop_scheduler(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Stop the integration scheduler."""
    global _scheduler_instance
    if _scheduler_instance:
        _scheduler_instance.stop()
        _scheduler_instance = None
    return {"message": "Scheduler stopped", "running": False}


@router.get("/scheduler/next-sync/{provider_id}")
def get_next_sync_time(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get the next scheduled sync time for a provider."""
    scheduler = get_scheduler(db)
    next_time = scheduler.get_next_sync_time(provider_id)
    return {"provider_id": provider_id, "next_sync": next_time.isoformat() if next_time else None}