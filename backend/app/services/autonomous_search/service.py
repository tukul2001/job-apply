"""Autonomous Search service layer for automated job search workflows.

Provides CRUD operations and business logic for:
- AutonomousSearchConfig: User search preferences and configuration
- SearchJob: Individual search executions
- SearchResult: Jobs found by autonomous search
- ApplicationWorkflow: Multi-step application workflows
- SearchAnalytics: Performance metrics and tracking
- SearchSchedule: Cron-like scheduling configuration
- SearchFeedback: User feedback on results for learning
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models.autonomous_search import (
    ApplicationWorkflow,
    SearchAnalytics,
    SearchFeedback,
    SearchJob,
    SearchResult,
    SearchSchedule,
    SearchStatus,
    SearchStrategy,
    SearchFrequency,
    AutonomousSearchConfig,
)
from sqlalchemy.orm.attributes import flag_modified

logger = logging.getLogger(__name__)


# ============================================================================
# Configuration Management
# ============================================================================

def get_user_config(db: Session, user_id: int) -> Optional[AutonomousSearchConfig]:
    """Get autonomous search configuration for a user."""
    return db.query(AutonomousSearchConfig).filter(
        AutonomousSearchConfig.user_id == user_id
    ).first()


def create_user_config(db: Session, user_id: int, payload: Dict[str, Any]) -> AutonomousSearchConfig:
    """Create autonomous search configuration for a user."""
    existing = get_user_config(db, user_id)
    if existing:
        raise ValueError(f"Configuration already exists for user {user_id}")

    # Validate strategy weights sum to ~1.0
    strategy_weights = payload.get("strategy_weights")
    if strategy_weights:
        total = sum(strategy_weights.values())
        if not (0.99 <= total <= 1.01):
            logger.warning(f"Strategy weights sum to {total}, normalizing to 1.0")
            strategy_weights = {k: v / total for k, v in strategy_weights.items()}

    config = AutonomousSearchConfig(
        user_id=user_id,
        enabled=payload.get("enabled", False),
        max_concurrent_searches=payload.get("max_concurrent_searches", 3),
        max_jobs_per_search=payload.get("max_jobs_per_search", 50),
        max_applications_per_week=payload.get("max_applications_per_week", 10),
        default_keywords=payload.get("default_keywords"),
        default_locations=payload.get("default_locations"),
        default_job_types=payload.get("default_job_types"),
        default_job_levels=payload.get("default_job_levels"),
        default_salary_min=payload.get("default_salary_min"),
        default_remote_only=payload.get("default_remote_only", False),
        excluded_keywords=payload.get("excluded_keywords"),
        excluded_companies=payload.get("excluded_companies"),
        excluded_locations=payload.get("excluded_locations"),
        strategy_weights=strategy_weights,
        min_match_score=payload.get("min_match_score", 60.0),
        require_easy_apply=payload.get("require_easy_apply", False),
        exclude_recruiter_postings=payload.get("exclude_recruiter_postings", False),
        only_direct_company=payload.get("only_direct_company", False),
        auto_generate_cover_letters=payload.get("auto_generate_cover_letters", True),
        auto_tailor_resumes=payload.get("auto_tailor_resumes", True),
        auto_score_applications=payload.get("auto_score_applications", True),
        auto_submit_applications=payload.get("auto_submit_applications", False),
        require_human_approval=payload.get("require_human_approval", True),
        notify_on_new_matches=payload.get("notify_on_new_matches", True),
        notify_on_high_match=payload.get("notify_on_high_match", True),
        notify_on_application_submitted=payload.get("notify_on_application_submitted", True),
        notify_on_interview_scheduled=payload.get("notify_on_interview_scheduled", True),
        daily_digest=payload.get("daily_digest", True),
        weekly_summary=payload.get("weekly_summary", True),
        search_frequency=payload.get("search_frequency", SearchFrequency.DAILY),
        preferred_search_time=payload.get("preferred_search_time", "09:00"),
        timezone=payload.get("timezone", "UTC"),
        skip_weekends=payload.get("skip_weekends", False),
        max_requests_per_minute=payload.get("max_requests_per_minute", 10),
        max_requests_per_hour=payload.get("max_requests_per_hour", 100),
        respect_robots_txt=payload.get("respect_robots_txt", True),
        keep_job_history_days=payload.get("keep_job_history_days", 90),
        keep_application_history_days=payload.get("keep_application_history_days", 365),
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


def update_user_config(db: Session, user_id: int, payload: Dict[str, Any]) -> AutonomousSearchConfig:
    """Update autonomous search configuration for a user."""
    config = get_user_config(db, user_id)
    if not config:
        raise ValueError(f"No configuration found for user {user_id}")

    # Validate strategy weights if provided
    if "strategy_weights" in payload and payload["strategy_weights"]:
        total = sum(payload["strategy_weights"].values())
        if not (0.99 <= total <= 1.01):
            logger.warning(f"Strategy weights sum to {total}, normalizing to 1.0")
            payload["strategy_weights"] = {k: v / total for k, v in payload["strategy_weights"].items()}

    updateable_fields = [
        "enabled", "max_concurrent_searches", "max_jobs_per_search", "max_applications_per_week",
        "default_keywords", "default_locations", "default_job_types", "default_job_levels",
        "default_salary_min", "default_remote_only", "excluded_keywords", "excluded_companies",
        "excluded_locations", "strategy_weights", "min_match_score", "require_easy_apply",
        "exclude_recruiter_postings", "only_direct_company", "auto_generate_cover_letters",
        "auto_tailor_resumes", "auto_score_applications", "auto_submit_applications",
        "require_human_approval", "notify_on_new_matches", "notify_on_high_match",
        "notify_on_application_submitted", "notify_on_interview_scheduled", "daily_digest",
        "weekly_summary", "search_frequency", "preferred_search_time", "timezone",
        "skip_weekends", "max_requests_per_minute", "max_requests_per_hour",
        "respect_robots_txt", "keep_job_history_days", "keep_application_history_days",
    ]

    for field in updateable_fields:
        if field in payload and payload[field] is not None:
            setattr(config, field, payload[field])

    db.add(config)
    db.commit()
    db.refresh(config)
    return config


def delete_user_config(db: Session, user_id: int) -> None:
    """Delete autonomous search configuration for a user."""
    config = get_user_config(db, user_id)
    if config:
        db.delete(config)
        db.commit()


# ============================================================================
# Search Job Management
# ============================================================================

def create_search_job(
    db: Session,
    user_id: int,
    config_id: int,
    strategy: SearchStrategy,
    payload: Dict[str, Any],
    triggered_by: str = "manual",
    trigger_data: Optional[Dict[str, Any]] = None,
) -> SearchJob:
    """Create a new search job."""
    job = SearchJob(
        job_id=str(uuid.uuid4()),
        user_id=user_id,
        config_id=config_id,
        strategy=strategy,
        keywords=payload.get("keywords"),
        locations=payload.get("locations"),
        job_types=payload.get("job_types"),
        job_levels=payload.get("job_levels"),
        salary_min=payload.get("salary_min"),
        remote_only=payload.get("remote_only", False),
        company_filters=payload.get("company_filters"),
        triggered_by=triggered_by,
        trigger_data=trigger_data,
        status=SearchStatus.ACTIVE,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_search_job(db: Session, job_id: int) -> Optional[SearchJob]:
    """Get a search job by ID."""
    return db.query(SearchJob).filter(SearchJob.id == job_id).first()


def get_search_job_by_uuid(db: Session, job_uuid: str) -> Optional[SearchJob]:
    """Get a search job by UUID."""
    return db.query(SearchJob).filter(SearchJob.job_id == job_uuid).first()


def list_search_jobs(
    db: Session,
    user_id: int,
    status: Optional[SearchStatus] = None,
    strategy: Optional[SearchStrategy] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[SearchJob]:
    """List search jobs for a user with optional filters."""
    query = db.query(SearchJob).filter(SearchJob.user_id == user_id)
    if status:
        query = query.filter(SearchJob.status == status)
    if strategy:
        query = query.filter(SearchJob.strategy == strategy)
    return query.order_by(SearchJob.created_at.desc()).offset(offset).limit(limit).all()


def update_search_job(db: Session, job_id: int, payload: Dict[str, Any]) -> SearchJob:
    """Update a search job."""
    job = get_search_job(db, job_id)
    if not job:
        raise ValueError(f"Search job {job_id} not found")

    updateable_fields = [
        "status", "error_message", "error_count", "sources_searched", "sources_failed",
        "started_at", "completed_at", "duration_ms", "next_scheduled_at",
        "jobs_found", "jobs_new", "jobs_matching", "jobs_applied", "jobs_saved", "jobs_dismissed",
    ]

    for field in updateable_fields:
        if field in payload and payload[field] is not None:
            setattr(job, field, payload[field])

    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def start_search_job(db: Session, job_id: int) -> SearchJob:
    """Mark a search job as started."""
    return update_search_job(db, job_id, {
        "status": SearchStatus.ACTIVE,
        "started_at": datetime.now(timezone.utc),
    })


def complete_search_job(
    db: Session,
    job_id: int,
    jobs_found: int = 0,
    jobs_new: int = 0,
    jobs_matching: int = 0,
    sources_searched: Optional[List[Dict[str, Any]]] = None,
    sources_failed: Optional[List[Dict[str, Any]]] = None,
    error_message: Optional[str] = None,
) -> SearchJob:
    """Mark a search job as completed with results."""
    job = get_search_job(db, job_id)
    if not job:
        raise ValueError(f"Search job {job_id} not found")

    completed_at = datetime.now(timezone.utc)
    duration_ms = None
    if job.started_at:
        # Handle both timezone-aware and naive datetimes (SQLite may return naive)
        started_at = job.started_at
        if started_at.tzinfo is None:
            # Naive datetime - make it UTC for comparison
            started_at = started_at.replace(tzinfo=timezone.utc)
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

    status = SearchStatus.COMPLETED if not error_message else SearchStatus.FAILED

    return update_search_job(db, job_id, {
        "status": status,
        "completed_at": completed_at,
        "duration_ms": duration_ms,
        "jobs_found": jobs_found,
        "jobs_new": jobs_new,
        "jobs_matching": jobs_matching,
        "sources_searched": sources_searched,
        "sources_failed": sources_failed,
        "error_message": error_message,
        "error_count": job.error_count + (1 if error_message else 0),
        "last_error_at": completed_at if error_message else job.last_error_at,
    })


def get_pending_scheduled_jobs(db: Session, limit: int = 100) -> List[SearchJob]:
    """Get search jobs that are scheduled to run now or in the past."""
    now = datetime.now(timezone.utc)
    return db.query(SearchJob).filter(
        and_(
            SearchJob.status == SearchStatus.ACTIVE,
            SearchJob.next_scheduled_at.isnot(None),
            SearchJob.next_scheduled_at <= now,
        )
    ).order_by(SearchJob.next_scheduled_at).limit(limit).all()


def get_active_jobs_for_user(db: Session, user_id: int) -> List[SearchJob]:
    """Get all active (non-terminal) search jobs for a user."""
    terminal_statuses = [SearchStatus.COMPLETED, SearchStatus.FAILED, SearchStatus.ARCHIVED]
    return db.query(SearchJob).filter(
        and_(
            SearchJob.user_id == user_id,
            SearchJob.status.notin_(terminal_statuses),
        )
    ).all()


# ============================================================================
# Search Result Management
# ============================================================================

def create_search_result(
    db: Session,
    search_job_id: int,
    normalized_job_id: int,
    match_score: float,
    match_breakdown: Optional[Dict[str, float]] = None,
    match_reasons: Optional[List[str]] = None,
    match_concerns: Optional[List[str]] = None,
) -> SearchResult:
    """Create a search result (job match) for a search job."""
    # Check for duplicate
    existing = db.query(SearchResult).filter(
        and_(
            SearchResult.search_job_id == search_job_id,
            SearchResult.normalized_job_id == normalized_job_id,
        )
    ).first()

    if existing:
        # Update existing result with new match score if higher
        if match_score > existing.match_score:
            existing.match_score = match_score
            existing.match_breakdown = match_breakdown
            existing.match_reasons = match_reasons
            existing.match_concerns = match_concerns
            db.add(existing)
            db.commit()
            db.refresh(existing)
        return existing

    result = SearchResult(
        search_job_id=search_job_id,
        normalized_job_id=normalized_job_id,
        match_score=match_score,
        match_breakdown=match_breakdown,
        match_reasons=match_reasons,
        match_concerns=match_concerns,
        decision=None,
        decided_by="ai",
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def bulk_create_search_results(
    db: Session,
    search_job_id: int,
    results: List[Dict[str, Any]],
) -> Tuple[int, int]:
    """Bulk create search results, return (created_count, duplicate_count)."""
    created = 0
    duplicates = 0

    for result_data in results:
        try:
            create_search_result(
                db=db,
                search_job_id=search_job_id,
                normalized_job_id=result_data["normalized_job_id"],
                match_score=result_data["match_score"],
                match_breakdown=result_data.get("match_breakdown"),
                match_reasons=result_data.get("match_reasons"),
                match_concerns=result_data.get("match_concerns"),
            )
            created += 1
        except Exception:
            duplicates += 1

    return created, duplicates


def get_search_results(
    db: Session,
    search_job_id: int,
    min_score: Optional[float] = None,
    decision: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[SearchResult]:
    """Get search results for a search job with optional filters."""
    query = db.query(SearchResult).filter(SearchResult.search_job_id == search_job_id)
    if min_score is not None:
        query = query.filter(SearchResult.match_score >= min_score)
    if decision:
        query = query.filter(SearchResult.decision == decision)
    return query.order_by(SearchResult.match_score.desc()).offset(offset).limit(limit).all()


def update_search_result(db: Session, result_id: int, payload: Dict[str, Any]) -> SearchResult:
    """Update a search result."""
    result = db.query(SearchResult).filter(SearchResult.id == result_id).first()
    if not result:
        raise ValueError(f"Search result {result_id} not found")

    updateable_fields = [
        "match_score", "match_breakdown", "match_reasons", "match_concerns",
        "decision", "decision_reason", "decided_by", "decided_at",
        "cover_letter_generated", "resume_tailored", "application_submitted",
        "application_id", "user_rating", "user_feedback",
    ]

    for field in updateable_fields:
        if field in payload and payload[field] is not None:
            setattr(result, field, payload[field])

    if "decision" in payload and payload["decision"]:
        result.decided_at = datetime.now(timezone.utc)

    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def decide_search_result(
    db: Session,
    result_id: int,
    decision: str,
    decided_by: str = "user",
    reason: Optional[str] = None,
) -> SearchResult:
    """Record a decision on a search result."""
    return update_search_result(db, result_id, {
        "decision": decision,
        "decision_reason": reason,
        "decided_by": decided_by,
        "decided_at": datetime.now(timezone.utc),
    })


def get_high_match_results(
    db: Session,
    user_id: int,
    min_score: float = 80.0,
    days: int = 7,
    limit: int = 50,
) -> List[SearchResult]:
    """Get high-scoring search results for a user within a time window."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    return db.query(SearchResult).join(SearchJob).filter(
        and_(
            SearchJob.user_id == user_id,
            SearchResult.match_score >= min_score,
            SearchResult.created_at >= since,
            SearchResult.decision.is_(None),  # Undecided
        )
    ).order_by(SearchResult.match_score.desc()).limit(limit).all()


def get_results_for_feedback(
    db: Session,
    user_id: int,
    days: int = 30,
    limit: int = 100,
) -> List[SearchResult]:
    """Get search results that could benefit from user feedback."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    return db.query(SearchResult).join(SearchJob).filter(
        and_(
            SearchJob.user_id == user_id,
            SearchResult.created_at >= since,
            SearchResult.user_rating.is_(None),
        )
    ).order_by(SearchResult.created_at.desc()).limit(limit).all()


# ============================================================================
# Application Workflow Management
# ============================================================================

def create_workflow(
    db: Session,
    user_id: int,
    search_result_id: int,
    normalized_job_id: int,
    steps: List[Dict[str, Any]],
    approval_required: bool = True,
    status: str = "pending",
) -> ApplicationWorkflow:
    """Create an application workflow."""
    workflow = ApplicationWorkflow(
        workflow_id=str(uuid.uuid4()),
        user_id=user_id,
        search_result_id=search_result_id,
        normalized_job_id=normalized_job_id,
        steps=steps,
        current_step=0,
        total_steps=len(steps),
        status=status,
        approval_required=approval_required,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


def get_workflow(db: Session, workflow_id: int) -> Optional[ApplicationWorkflow]:
    """Get a workflow by ID."""
    return db.query(ApplicationWorkflow).filter(ApplicationWorkflow.id == workflow_id).first()


def get_workflow_by_uuid(db: Session, workflow_uuid: str) -> Optional[ApplicationWorkflow]:
    """Get a workflow by UUID."""
    return db.query(ApplicationWorkflow).filter(ApplicationWorkflow.workflow_id == workflow_uuid).first()


def list_workflows(
    db: Session,
    user_id: int,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[ApplicationWorkflow]:
    """List workflows for a user."""
    query = db.query(ApplicationWorkflow).filter(ApplicationWorkflow.user_id == user_id)
    if status:
        query = query.filter(ApplicationWorkflow.status == status)
    return query.order_by(ApplicationWorkflow.created_at.desc()).offset(offset).limit(limit).all()


def update_workflow_step(
    db: Session,
    workflow_id: int,
    step_index: int,
    status: str,
    input_data: Optional[Dict[str, Any]] = None,
    output_data: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> ApplicationWorkflow:
    """Update a workflow step's status and data."""
    workflow = get_workflow(db, workflow_id)
    if not workflow:
        raise ValueError(f"Workflow {workflow_id} not found")

    steps = workflow.steps or []
    if step_index >= len(steps):
        raise ValueError(f"Step index {step_index} out of range")

    step = steps[step_index]
    step["status"] = status
    if input_data:
        step["input"] = input_data
    if output_data:
        step["output"] = output_data
    if error:
        step["error"] = error

    now = datetime.now(timezone.utc).isoformat()
    if status == "running" and "started_at" not in step:
        step["started_at"] = now
    if status in ("completed", "failed"):
        step["completed_at"] = now

    workflow.steps = steps
    # Use flag_modified to ensure SQLAlchemy tracks JSON column changes
    flag_modified(workflow, 'steps')
    workflow.current_step = step_index

    # Update workflow status
    if status == "failed":
        workflow.status = "failed"
        workflow.failed_step = step_index
        workflow.error_message = error
    elif step_index == workflow.total_steps - 1 and status == "completed":
        workflow.status = "completed"
        workflow.completed_at = datetime.now(timezone.utc)
        if workflow.started_at:
            started_at = workflow.started_at
            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=timezone.utc)
            workflow.duration_ms = int((workflow.completed_at - started_at).total_seconds() * 1000)
    elif workflow.status == "pending":
        workflow.status = "running"
        workflow.started_at = datetime.now(timezone.utc)

    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


def approve_workflow(db: Session, workflow_id: int, approved_by: int) -> ApplicationWorkflow:
    """Approve a workflow awaiting human approval."""
    workflow = get_workflow(db, workflow_id)
    if not workflow:
        raise ValueError(f"Workflow {workflow_id} not found")

    workflow.approval_required = False
    workflow.approved_at = datetime.now(timezone.utc)
    workflow.approved_by = approved_by
    workflow.status = "running" if workflow.status == "awaiting_approval" else workflow.status

    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


def cancel_workflow(db: Session, workflow_id: int) -> ApplicationWorkflow:
    """Cancel a workflow."""
    workflow = get_workflow(db, workflow_id)
    if not workflow:
        raise ValueError(f"Workflow {workflow_id} not found")

    workflow.status = "cancelled"
    workflow.completed_at = datetime.now(timezone.utc)
    if workflow.started_at:
        workflow.duration_ms = int((workflow.completed_at - workflow.started_at).total_seconds() * 1000)

    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


# ============================================================================
# Analytics Calculation
# ============================================================================

def calculate_daily_analytics(db: Session, user_id: int, date: datetime) -> SearchAnalytics:
    """Calculate and store daily analytics for a user."""
    start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
    end_of_day = start_of_day + timedelta(days=1)

    # Get search jobs for the day
    jobs = db.query(SearchJob).filter(
        and_(
            SearchJob.user_id == user_id,
            SearchJob.created_at >= start_of_day,
            SearchJob.created_at < end_of_day,
        )
    ).all()

    searches_run = len(jobs)
    jobs_discovered = sum(j.jobs_found for j in jobs)
    jobs_new = sum(j.jobs_new for j in jobs)
    jobs_matching = sum(j.jobs_matching for j in jobs)

    # Application funnel
    applications_initiated = sum(1 for j in jobs for r in j.results if r.decision == "apply")
    applications_submitted = sum(j.jobs_applied for j in jobs)
    applications_approved = sum(1 for j in jobs for r in j.results if r.application_submitted and r.decided_by == "user")
    applications_rejected_by_user = sum(1 for j in jobs for r in j.results if r.decision == "dismiss")

    # Outcomes - would need to join with applications table for real data
    interviews_scheduled = 0
    offers_received = 0
    rejections_received = 0

    # Quality metrics
    all_results = []
    for job in jobs:
        all_results.extend(job.results)

    avg_match_score = None
    if all_results:
        scores = [r.match_score for r in all_results if r.match_score is not None]
        if scores:
            avg_match_score = sum(scores) / len(scores)

    # Strategy breakdown
    strategy_breakdown = {}
    for job in jobs:
        strategy = job.strategy.value
        if strategy not in strategy_breakdown:
            strategy_breakdown[strategy] = {"searches": 0, "matches": 0, "applications": 0}
        strategy_breakdown[strategy]["searches"] += 1
        strategy_breakdown[strategy]["matches"] += job.jobs_matching
        strategy_breakdown[strategy]["applications"] += job.jobs_applied

    # Source breakdown
    source_breakdown = {}
    for job in jobs:
        if job.sources_searched:
            for source_data in job.sources_searched:
                source = source_data.get("source", "unknown")
                if source not in source_breakdown:
                    source_breakdown[source] = {"found": 0, "matching": 0, "applied": 0}
                source_breakdown[source]["found"] += source_data.get("count", 0)
                source_breakdown[source]["matching"] += source_data.get("matching", 0)

    # Errors
    total_errors = sum(j.error_count for j in jobs)
    error_rate = total_errors / searches_run if searches_run > 0 else 0.0

    analytics = SearchAnalytics(
        user_id=user_id,
        date=start_of_day,
        searches_run=searches_run,
        jobs_discovered=jobs_discovered,
        jobs_new=jobs_new,
        jobs_matching=jobs_matching,
        applications_initiated=applications_initiated,
        applications_submitted=applications_submitted,
        applications_approved=applications_approved,
        applications_rejected_by_user=applications_rejected_by_user,
        interviews_scheduled=interviews_scheduled,
        offers_received=offers_received,
        rejections_received=rejections_received,
        avg_match_score=avg_match_score,
        strategy_breakdown=strategy_breakdown,
        source_breakdown=source_breakdown,
        total_errors=total_errors,
        error_rate=error_rate,
    )

    db.add(analytics)
    db.commit()
    db.refresh(analytics)
    return analytics


def get_user_analytics(
    db: Session,
    user_id: int,
    days: int = 30,
) -> List[SearchAnalytics]:
    """Get analytics for a user over a time period."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    return db.query(SearchAnalytics).filter(
        and_(
            SearchAnalytics.user_id == user_id,
            SearchAnalytics.date >= since,
        )
    ).order_by(SearchAnalytics.date.desc()).all()


def get_analytics_summary(db: Session, user_id: int, days: int = 30) -> Dict[str, Any]:
    """Get aggregated analytics summary for a user."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    analytics = db.query(SearchAnalytics).filter(
        and_(
            SearchAnalytics.user_id == user_id,
            SearchAnalytics.date >= since,
        )
    ).all()

    if not analytics:
        return {
            "period_days": days,
            "searches_run": 0,
            "jobs_discovered": 0,
            "jobs_matching": 0,
            "applications_submitted": 0,
            "interviews_scheduled": 0,
            "offers_received": 0,
            "avg_match_score": None,
            "error_rate": 0.0,
            "top_strategies": [],
            "top_sources": [],
        }

    total_searches = sum(a.searches_run for a in analytics)
    total_discovered = sum(a.jobs_discovered for a in analytics)
    total_matching = sum(a.jobs_matching for a in analytics)
    total_applied = sum(a.applications_submitted for a in analytics)
    total_interviews = sum(a.interviews_scheduled for a in analytics)
    total_offers = sum(a.offers_received for a in analytics)
    total_errors = sum(a.total_errors for a in analytics)

    scores = [a.avg_match_score for a in analytics if a.avg_match_score is not None]
    avg_score = sum(scores) / len(scores) if scores else None

    # Aggregate strategy breakdown
    strategy_totals = {}
    for a in analytics:
        if a.strategy_breakdown:
            for strategy, data in a.strategy_breakdown.items():
                if strategy not in strategy_totals:
                    strategy_totals[strategy] = {"searches": 0, "matches": 0, "applications": 0}
                strategy_totals[strategy]["searches"] += data.get("searches", 0)
                strategy_totals[strategy]["matches"] += data.get("matches", 0)
                strategy_totals[strategy]["applications"] += data.get("applications", 0)

    top_strategies = sorted(
        strategy_totals.items(),
        key=lambda x: x[1]["matches"],
        reverse=True
    )[:5]

    # Aggregate source breakdown
    source_totals = {}
    for a in analytics:
        if a.source_breakdown:
            for source, data in a.source_breakdown.items():
                if source not in source_totals:
                    source_totals[source] = {"found": 0, "matching": 0, "applied": 0}
                source_totals[source]["found"] += data.get("found", 0)
                source_totals[source]["matching"] += data.get("matching", 0)
                source_totals[source]["applied"] += data.get("applied", 0)

    top_sources = sorted(
        source_totals.items(),
        key=lambda x: x[1]["matching"],
        reverse=True
    )[:5]

    return {
        "period_days": days,
        "searches_run": total_searches,
        "jobs_discovered": total_discovered,
        "jobs_matching": total_matching,
        "applications_submitted": total_applied,
        "interviews_scheduled": total_interviews,
        "offers_received": total_offers,
        "avg_match_score": round(avg_score, 1) if avg_score else None,
        "error_rate": round(total_errors / total_searches, 3) if total_searches > 0 else 0.0,
        "top_strategies": [
            {"strategy": s, "searches": d["searches"], "matches": d["matches"], "applications": d["applications"]}
            for s, d in top_strategies
        ],
        "top_sources": [
            {"source": s, "found": d["found"], "matching": d["matching"], "applied": d["applied"]}
            for s, d in top_sources
        ],
    }


# ============================================================================
# Schedule Management
# ============================================================================

def create_schedule(
    db: Session,
    user_id: int,
    config_id: int,
    payload: Dict[str, Any],
) -> SearchSchedule:
    """Create a search schedule."""
    schedule = SearchSchedule(
        schedule_id=str(uuid.uuid4()),
        user_id=user_id,
        config_id=config_id,
        cron_expression=payload.get("cron_expression"),
        frequency=payload.get("frequency", SearchFrequency.DAILY),
        custom_interval_minutes=payload.get("custom_interval_minutes"),
        strategy=payload.get("strategy"),
        keywords=payload.get("keywords"),
        locations=payload.get("locations"),
        active_from=payload.get("active_from"),
        active_until=payload.get("active_until"),
        timezone=payload.get("timezone", "UTC"),
        exclude_holidays=payload.get("exclude_holidays", True),
        holiday_calendar=payload.get("holiday_calendar", "US"),
        max_consecutive_failures=payload.get("max_consecutive_failures", 5),
        active=True,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


def get_schedule(db: Session, schedule_id: int) -> Optional[SearchSchedule]:
    """Get a schedule by ID."""
    return db.query(SearchSchedule).filter(SearchSchedule.id == schedule_id).first()


def get_schedule_by_uuid(db: Session, schedule_uuid: str) -> Optional[SearchSchedule]:
    """Get a schedule by UUID."""
    return db.query(SearchSchedule).filter(SearchSchedule.schedule_id == schedule_uuid).first()


def list_schedules(
    db: Session,
    user_id: int,
    active_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> List[SearchSchedule]:
    """List schedules for a user."""
    query = db.query(SearchSchedule).filter(SearchSchedule.user_id == user_id)
    if active_only:
        query = query.filter(SearchSchedule.active == True)
    return query.order_by(SearchSchedule.created_at.desc()).offset(offset).limit(limit).all()


def update_schedule(db: Session, schedule_id: int, payload: Dict[str, Any]) -> SearchSchedule:
    """Update a search schedule."""
    schedule = get_schedule(db, schedule_id)
    if not schedule:
        raise ValueError(f"Schedule {schedule_id} not found")

    updateable_fields = [
        "cron_expression", "frequency", "custom_interval_minutes", "strategy",
        "keywords", "locations", "active_from", "active_until", "timezone",
        "exclude_holidays", "holiday_calendar", "active", "max_consecutive_failures",
    ]

    for field in updateable_fields:
        if field in payload and payload[field] is not None:
            setattr(schedule, field, payload[field])

    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


def delete_schedule(db: Session, schedule_id: int) -> None:
    """Delete a search schedule."""
    schedule = get_schedule(db, schedule_id)
    if schedule:
        db.delete(schedule)
        db.commit()


def get_due_schedules(db: Session, limit: int = 100) -> List[SearchSchedule]:
    """Get schedules that are due to run."""
    now = datetime.now(timezone.utc)
    return db.query(SearchSchedule).filter(
        and_(
            SearchSchedule.active == True,
            SearchSchedule.next_run_at.isnot(None),
            SearchSchedule.next_run_at <= now,
            or_(
                SearchSchedule.active_from.is_(None),
                SearchSchedule.active_from <= now,
            ),
            or_(
                SearchSchedule.active_until.is_(None),
                SearchSchedule.active_until >= now,
            ),
        )
    ).order_by(SearchSchedule.next_run_at).limit(limit).all()


def record_schedule_run(
    db: Session,
    schedule_id: int,
    success: bool,
    next_run_at: Optional[datetime] = None,
) -> SearchSchedule:
    """Record a schedule execution."""
    schedule = get_schedule(db, schedule_id)
    if not schedule:
        raise ValueError(f"Schedule {schedule_id} not found")

    schedule.last_run_at = datetime.now(timezone.utc)
    schedule.total_runs += 1

    if success:
        schedule.successful_runs += 1
        schedule.consecutive_failures = 0
    else:
        schedule.failed_runs += 1
        schedule.consecutive_failures += 1

        # Disable if too many consecutive failures
        if schedule.consecutive_failures >= schedule.max_consecutive_failures:
            schedule.active = False
            logger.warning(f"Schedule {schedule_id} disabled after {schedule.consecutive_failures} consecutive failures")

    if next_run_at:
        schedule.next_run_at = next_run_at

    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


# ============================================================================
# Feedback Processing
# ============================================================================

def create_feedback(
    db: Session,
    user_id: int,
    payload: Dict[str, Any],
) -> SearchFeedback:
    """Create user feedback on a search result."""
    # Infer strategy from search_job if not provided
    strategy = payload.get("strategy")
    if not strategy:
        search_job = db.query(SearchJob).filter(SearchJob.id == payload["search_job_id"]).first()
        if search_job:
            strategy = search_job.strategy
        else:
            strategy = SearchStrategy.BROAD  # Default

    feedback = SearchFeedback(
        user_id=user_id,
        search_result_id=payload["search_result_id"],
        rating=payload["rating"],
        feedback_type=payload["feedback_type"],
        feedback_text=payload.get("feedback_text"),
        would_apply=payload.get("would_apply"),
        reasons=payload.get("reasons"),
        search_job_id=payload["search_job_id"],
        strategy=strategy,
    )
    db.add(feedback)

    # Also update the search result with user rating
    result = db.query(SearchResult).filter(SearchResult.id == payload["search_result_id"]).first()
    if result:
        result.user_rating = payload["rating"]
        result.user_feedback = payload.get("feedback_text")
        db.add(result)

    db.commit()
    db.refresh(feedback)
    return feedback


def get_feedback(db: Session, feedback_id: int) -> Optional[SearchFeedback]:
    """Get feedback by ID."""
    return db.query(SearchFeedback).filter(SearchFeedback.id == feedback_id).first()


def list_feedback(
    db: Session,
    user_id: int,
    strategy: Optional[SearchStrategy] = None,
    feedback_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[SearchFeedback]:
    """List feedback for a user."""
    query = db.query(SearchFeedback).filter(SearchFeedback.user_id == user_id)
    if strategy:
        query = query.filter(SearchFeedback.strategy == strategy)
    if feedback_type:
        query = query.filter(SearchFeedback.feedback_type == feedback_type)
    return query.order_by(SearchFeedback.created_at.desc()).offset(offset).limit(limit).all()


def get_feedback_stats(db: Session, user_id: int, days: int = 30) -> Dict[str, Any]:
    """Get feedback statistics for a user."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    feedback_list = db.query(SearchFeedback).filter(
        and_(
            SearchFeedback.user_id == user_id,
            SearchFeedback.created_at >= since,
        )
    ).all()

    if not feedback_list:
        return {
            "total_feedback": 0,
            "avg_rating": None,
            "by_type": {},
            "by_strategy": {},
            "would_apply_rate": None,
        }

    total = len(feedback_list)
    avg_rating = sum(f.rating for f in feedback_list) / total

    by_type = {}
    for f in feedback_list:
        by_type[f.feedback_type] = by_type.get(f.feedback_type, 0) + 1

    by_strategy = {}
    for f in feedback_list:
        strategy = f.strategy.value
        by_strategy[strategy] = by_strategy.get(strategy, 0) + 1

    would_apply_count = sum(1 for f in feedback_list if f.would_apply is True)
    would_apply_rate = would_apply_count / total if total > 0 else None

    return {
        "total_feedback": total,
        "avg_rating": round(avg_rating, 1),
        "by_type": by_type,
        "by_strategy": by_strategy,
        "would_apply_rate": round(would_apply_rate, 2) if would_apply_rate else None,
    }


def get_learning_signals(db: Session, user_id: int, days: int = 90) -> Dict[str, Any]:
    """Extract learning signals from user feedback for improving search."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    feedback_list = db.query(SearchFeedback).filter(
        and_(
            SearchFeedback.user_id == user_id,
            SearchFeedback.created_at >= since,
        )
    ).all()

    # Collect negative feedback patterns
    negative_types = ["irrelevant", "wrong_level", "wrong_location", "wrong_salary", "duplicate", "spam"]
    negative_feedback = [f for f in feedback_list if f.feedback_type in negative_types]

    # Keywords to avoid
    avoid_keywords = []
    for f in negative_feedback:
        if f.reasons:
            avoid_keywords.extend(f.reasons)

    # Preferred strategies (from positive feedback)
    positive_feedback = [f for f in feedback_list if f.rating >= 4]
    preferred_strategies = {}
    for f in positive_feedback:
        strategy = f.strategy.value
        preferred_strategies[strategy] = preferred_strategies.get(strategy, 0) + 1

    # Feedback by source would require joining with search_job -> sources_searched

    return {
        "negative_feedback_count": len(negative_feedback),
        "negative_feedback_types": {t: sum(1 for f in negative_feedback if f.feedback_type == t) for t in negative_types},
        "avoid_keywords": list(set(avoid_keywords))[:20],
        "preferred_strategies": dict(sorted(preferred_strategies.items(), key=lambda x: x[1], reverse=True)),
        "total_feedback_analyzed": len(feedback_list),
    }


# ============================================================================
# Utility Functions
# ============================================================================

def cleanup_old_data(db: Session, user_id: int, config: AutonomousSearchConfig) -> Dict[str, int]:
    """Clean up old search data based on retention policy."""
    results_deleted = 0
    jobs_deleted = 0
    analytics_deleted = 0

    # Clean old search results
    job_cutoff = datetime.now(timezone.utc) - timedelta(days=config.keep_job_history_days)
    old_jobs = db.query(SearchJob).filter(
        and_(
            SearchJob.user_id == user_id,
            SearchJob.created_at < job_cutoff,
            SearchJob.status.in_([SearchStatus.COMPLETED, SearchStatus.FAILED, SearchStatus.ARCHIVED]),
        )
    ).all()

    for job in old_jobs:
        # Delete associated results
        results_deleted += db.query(SearchResult).filter(SearchResult.search_job_id == job.id).delete()
        db.delete(job)
        jobs_deleted += 1

    # Clean old analytics
    analytics_cutoff = datetime.now(timezone.utc) - timedelta(days=config.keep_application_history_days)
    analytics_deleted = db.query(SearchAnalytics).filter(
        and_(
            SearchAnalytics.user_id == user_id,
            SearchAnalytics.date < analytics_cutoff,
        )
    ).delete()

    db.commit()

    return {
        "results_deleted": results_deleted,
        "jobs_deleted": jobs_deleted,
        "analytics_deleted": analytics_deleted,
    }


def get_user_search_stats(db: Session, user_id: int) -> Dict[str, Any]:
    """Get comprehensive search statistics for a user."""
    config = get_user_config(db, user_id)

    total_jobs = db.query(SearchJob).filter(SearchJob.user_id == user_id).count()
    active_jobs = db.query(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchJob.status == SearchStatus.ACTIVE)
    ).count()
    completed_jobs = db.query(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchJob.status == SearchStatus.COMPLETED)
    ).count()
    failed_jobs = db.query(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchJob.status == SearchStatus.FAILED)
    ).count()

    total_results = db.query(SearchResult).join(SearchJob).filter(SearchJob.user_id == user_id).count()
    decided_results = db.query(SearchResult).join(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchResult.decision.isnot(None))
    ).count()
    applied_results = db.query(SearchResult).join(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchResult.application_submitted == True)
    ).count()

    # Recent activity (last 7 days)
    since = datetime.now(timezone.utc) - timedelta(days=7)
    recent_jobs = db.query(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchJob.created_at >= since)
    ).count()
    recent_results = db.query(SearchResult).join(SearchJob).filter(
        and_(SearchJob.user_id == user_id, SearchResult.created_at >= since)
    ).count()

    return {
        "config_enabled": config.enabled if config else False,
        "total_search_jobs": total_jobs,
        "active_jobs": active_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
        "total_results": total_results,
        "decided_results": decided_results,
        "applied_results": applied_results,
        "decision_rate": round(decided_results / total_results * 100, 1) if total_results > 0 else 0,
        "application_rate": round(applied_results / total_results * 100, 1) if total_results > 0 else 0,
        "recent_jobs_7d": recent_jobs,
        "recent_results_7d": recent_results,
    }