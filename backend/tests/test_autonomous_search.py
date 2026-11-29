"""Tests for Autonomous Search service."""
import pytest
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.autonomous_search import (
    AutonomousSearchConfig,
    SearchJob,
    SearchResult,
    SearchSchedule,
    SearchAnalytics,
    SearchFeedback,
    ApplicationWorkflow,
    SearchStatus,
    SearchStrategy,
    SearchFrequency,
)
from app.services.autonomous_search.service import (
    get_user_config,
    create_user_config,
    update_user_config,
    delete_user_config,
    create_search_job,
    get_search_job,
    get_search_job_by_uuid,
    list_search_jobs,
    update_search_job,
    start_search_job,
    complete_search_job,
    create_search_result,
    get_search_results,
    update_search_result,
    decide_search_result,
    create_workflow,
    get_workflow,
    update_workflow_step,
    approve_workflow,
    cancel_workflow,
    create_feedback,
    list_feedback,
    get_feedback_stats,
    get_user_search_stats,
    cleanup_old_data,
    get_active_jobs_for_user,
)


class TestAutonomousSearchConfig:
    """Tests for autonomous search configuration CRUD."""

    def test_create_config(self, db_session):
        """Test creating a new config."""
        payload = {
            "enabled": True,
            "max_jobs_per_search": 50,
            "default_keywords": ["python", "fastapi"],
            "search_frequency": SearchFrequency.DAILY,
        }
        config = create_user_config(db_session, user_id=1, payload=payload)

        assert config.user_id == 1
        assert config.enabled is True
        assert config.max_jobs_per_search == 50
        assert config.default_keywords == ["python", "fastapi"]
        assert config.search_frequency == SearchFrequency.DAILY

    def test_create_config_already_exists(self, db_session):
        """Test that creating a config for existing user raises error."""
        payload = {"enabled": True}
        create_user_config(db_session, user_id=1, payload=payload)

        with pytest.raises(ValueError, match="Configuration already exists"):
            create_user_config(db_session, user_id=1, payload={"enabled": False})

    def test_get_user_config(self, db_session):
        """Test retrieving user config."""
        payload = {"enabled": True}
        created = create_user_config(db_session, user_id=1, payload=payload)

        result = get_user_config(db_session, user_id=1)
        assert result.id == created.id
        assert result.enabled is True

    def test_get_user_config_not_found(self, db_session):
        """Test retrieving non-existent config returns None."""
        result = get_user_config(db_session, user_id=999)
        assert result is None

    def test_update_user_config(self, db_session):
        """Test updating user config."""
        payload = {"enabled": False, "max_jobs_per_search": 10}
        config = create_user_config(db_session, user_id=1, payload=payload)

        updated = update_user_config(db_session, user_id=1, payload={"enabled": True, "max_jobs_per_search": 25})
        assert updated.enabled is True
        assert updated.max_jobs_per_search == 25
        assert config.id == updated.id

    def test_update_user_config_not_found(self, db_session):
        """Test updating non-existent config raises error."""
        with pytest.raises(ValueError, match="No configuration found"):
            update_user_config(db_session, user_id=999, payload={"enabled": True})

    def test_delete_user_config(self, db_session):
        """Test deleting user config."""
        create_user_config(db_session, user_id=1, payload={"enabled": True})

        delete_user_config(db_session, user_id=1)

        result = get_user_config(db_session, user_id=1)
        assert result is None

    def test_delete_user_config_not_found(self, db_session):
        """Test deleting non-existent config does nothing."""
        # Should not raise
        delete_user_config(db_session, user_id=999)

    def test_strategy_weights_normalization(self, db_session):
        """Test that strategy weights are normalized to sum to 1.0."""
        payload = {
            "strategy_weights": {
                SearchStrategy.BROAD: 0.4,
                SearchStrategy.TARGETED: 0.3,
                SearchStrategy.EXPLORATORY: 0.2,
            }
        }
        config = create_user_config(db_session, user_id=1, payload=payload)

        total = sum(config.strategy_weights.values())
        assert 0.99 <= total <= 1.01


class TestSearchJob:
    """Tests for search job management."""

    def test_create_search_job(self, db_session):
        """Test creating a search job."""
        job = create_search_job(
            db=db_session,
            user_id=1,
            config_id=1,
            strategy=SearchStrategy.BROAD,
            payload={"keywords": ["python"], "locations": ["remote"]},
        )

        assert job.user_id == 1
        assert job.config_id == 1
        assert job.strategy == SearchStrategy.BROAD
        assert job.keywords == ["python"]
        assert job.locations == ["remote"]
        assert job.status == SearchStatus.ACTIVE

    def test_get_search_job_by_id(self, db_session):
        """Test retrieving search job by ID."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        result = get_search_job(db_session, job.id)
        assert result.id == job.id
        assert result.strategy == SearchStrategy.BROAD

    def test_get_search_job_by_uuid(self, db_session):
        """Test retrieving search job by UUID."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        result = get_search_job_by_uuid(db_session, job.job_id)
        assert result.id == job.id

    def test_list_search_jobs(self, db_session):
        """Test listing search jobs."""
        create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.TARGETED, payload={})

        jobs = list_search_jobs(db_session, user_id=1)
        assert len(jobs) == 2

    def test_list_search_jobs_with_filters(self, db_session):
        """Test filtering search jobs by status and strategy."""
        create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        create_search_job(db_session, user_id=2, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        jobs_user1 = list_search_jobs(db_session, user_id=1)
        assert len(jobs_user1) == 1

        jobs_broad = list_search_jobs(db_session, user_id=1, strategy=SearchStrategy.BROAD)
        assert len(jobs_broad) == 1

    def test_update_search_job(self, db_session):
        """Test updating a search job."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        updated = update_search_job(db_session, job.id, {"status": SearchStatus.COMPLETED, "jobs_found": 5})
        assert updated.status == SearchStatus.COMPLETED
        assert updated.jobs_found == 5

    def test_start_search_job(self, db_session):
        """Test marking a job as started."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        started = start_search_job(db_session, job.id)
        assert started.status == SearchStatus.ACTIVE
        assert started.started_at is not None

    def test_complete_search_job_success(self, db_session):
        """Test marking a job as completed with results."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        start_search_job(db_session, job.id)

        completed = complete_search_job(db_session, job.id, jobs_found=10, jobs_new=5)
        assert completed.status == SearchStatus.COMPLETED
        assert completed.jobs_found == 10
        assert completed.jobs_new == 5
        assert completed.completed_at is not None

    def test_complete_search_job_failure(self, db_session):
        """Test marking a job as failed."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        failed = complete_search_job(db_session, job.id, error_message="Scraping failed")
        assert failed.status == SearchStatus.FAILED
        assert "Scraping failed" in failed.error_message

    def test_get_active_jobs_for_user(self, db_session):
        """Test getting non-terminal jobs for a user."""
        job1 = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        job2 = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.TARGETED, payload={})
        complete_search_job(db_session, job1.id, jobs_found=5)

        active = get_active_jobs_for_user(db_session, user_id=1)
        assert len(active) == 1
        assert active[0].id == job2.id


class TestSearchResult:
    """Tests for search result management."""

    def test_create_search_result(self, db_session):
        """Test creating a search result."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        result = create_search_result(
            db=db_session,
            search_job_id=job.id,
            normalized_job_id=100,
            match_score=85.5,
        )

        assert result.search_job_id == job.id
        assert result.normalized_job_id == 100
        assert result.match_score == 85.5

    def test_create_search_result_duplicate_updates(self, db_session):
        """Test that creating duplicate result updates match score if higher."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})

        result1 = create_search_result(db_session, job.id, normalized_job_id=100, match_score=70.0)
        result2 = create_search_result(db_session, job.id, normalized_job_id=100, match_score=85.0)

        # Should update to higher score
        assert result2.id == result1.id
        assert result2.match_score == 85.0

    def test_get_search_results(self, db_session):
        """Test retrieving search results."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        create_search_result(db_session, job.id, 100, 85.0)
        create_search_result(db_session, job.id, 101, 90.0)

        results = get_search_results(db_session, job.id)
        assert len(results) == 2

    def test_get_search_results_with_min_score(self, db_session):
        """Test filtering results by minimum score."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        create_search_result(db_session, job.id, 100, 70.0)
        create_search_result(db_session, job.id, 101, 90.0)

        results = get_search_results(db_session, job.id, min_score=85.0)
        assert len(results) == 1
        assert results[0].normalized_job_id == 101

    def test_update_search_result(self, db_session):
        """Test updating a search result."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        updated = update_search_result(db_session, result.id, {"decision": "apply", "match_score": 95.0})
        assert updated.decision == "apply"
        assert updated.match_score == 95.0

    def test_decide_search_result(self, db_session):
        """Test recording a decision on a result."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        decided = decide_search_result(db_session, result.id, decision="apply", reason="Good match")
        assert decided.decision == "apply"
        assert decided.decision_reason == "Good match"
        assert decided.decided_at is not None


class TestApplicationWorkflow:
    """Tests for application workflow management."""

    def test_create_workflow(self, db_session):
        """Test creating an application workflow."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        steps = [
            {"name": "resume_tailor", "status": "pending"},
            {"name": "cover_letter", "status": "pending"},
            {"name": "submit", "status": "pending"},
        ]

        workflow = create_workflow(
            db=db_session,
            user_id=1,
            search_result_id=result.id,
            normalized_job_id=100,
            steps=steps,
            approval_required=True,
        )

        assert workflow.user_id == 1
        assert workflow.search_result_id == result.id
        assert workflow.current_step == 0
        assert workflow.total_steps == 3
        assert workflow.status == "pending"
        assert workflow.approval_required is True

    def test_update_workflow_step(self, db_session):
        """Test updating a workflow step."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)
        workflow = create_workflow(
            db=db_session,
            user_id=1,
            search_result_id=result.id,
            normalized_job_id=100,
            steps=[{"name": "step1", "status": "pending"}],
        )

        updated = update_workflow_step(db_session, workflow.id, 0, "completed", output_data={"resumed": True})
        assert updated.status == "completed"
        assert updated.steps[0]["output"] == {"resumed": True}
        assert updated.completed_at is not None

    def test_approve_workflow(self, db_session):
        """Test approving a workflow."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)
        workflow = create_workflow(
            db=db_session,
            user_id=1,
            search_result_id=result.id,
            normalized_job_id=100,
            steps=[{"name": "step1", "status": "pending"}],
            approval_required=True,
            status="awaiting_approval",
        )

        approved = approve_workflow(db_session, workflow.id, approved_by=1)
        assert approved.approval_required is False
        assert approved.approved_at is not None
        assert approved.approved_by == 1

    def test_cancel_workflow(self, db_session):
        """Test canceling a workflow."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)
        workflow = create_workflow(
            db=db_session,
            user_id=1,
            search_result_id=result.id,
            normalized_job_id=100,
            steps=[{"name": "step1", "status": "pending"}],
        )

        cancelled = cancel_workflow(db_session, workflow.id)
        assert cancelled.status == "cancelled"
        assert cancelled.completed_at is not None


class TestFeedback:
    """Tests for user feedback management."""

    def test_create_feedback(self, db_session):
        """Test creating feedback."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        feedback = create_feedback(
            db=db_session,
            user_id=1,
            payload={
                "search_result_id": result.id,
                "rating": 5,
                "feedback_type": "positive",
                "would_apply": True,
                "search_job_id": job.id,
            },
        )

        assert feedback.user_id == 1
        assert feedback.search_result_id == result.id
        assert feedback.rating == 5
        assert feedback.would_apply is True

    def test_list_feedback(self, db_session):
        """Test listing feedback for a user."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        create_feedback(db_session, 1, {"search_result_id": result.id, "rating": 4, "feedback_type": "neutral", "search_job_id": job.id})
        create_feedback(db_session, 1, {"search_result_id": result.id, "rating": 5, "feedback_type": "positive", "search_job_id": job.id})

        feedback_list = list_feedback(db_session, user_id=1)
        assert len(feedback_list) == 2

    def test_get_feedback_stats(self, db_session):
        """Test getting feedback statistics."""
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        result = create_search_result(db_session, job.id, 100, 85.0)

        create_feedback(db_session, 1, {"search_result_id": result.id, "rating": 5, "feedback_type": "positive", "would_apply": True, "search_job_id": job.id})
        create_feedback(db_session, 1, {"search_result_id": result.id, "rating": 4, "feedback_type": "neutral", "would_apply": False, "search_job_id": job.id})

        stats = get_feedback_stats(db_session, user_id=1)
        assert stats["total_feedback"] == 2
        assert stats["avg_rating"] == 4.5
        assert stats["would_apply_rate"] == 0.5


class TestStats:
    """Tests for statistics functions."""

    def test_get_user_search_stats(self, db_session):
        """Test getting user search statistics."""
        create_user_config(db_session, user_id=1, payload={"enabled": True})
        job = create_search_job(db_session, user_id=1, config_id=1, strategy=SearchStrategy.BROAD, payload={})
        complete_search_job(db_session, job.id, jobs_found=5)

        stats = get_user_search_stats(db_session, user_id=1)
        assert stats["config_enabled"] is True
        assert stats["total_search_jobs"] == 1
        assert stats["completed_jobs"] == 1
        assert stats["total_results"] == 0  # No results created


class TestCleanup:
    """Tests for cleanup functions."""

    def test_cleanup_old_data(self, db_session):
        """Test cleaning up old search data."""
        config = create_user_config(db_session, user_id=1, payload={"enabled": True, "keep_job_history_days": 30})
        job = create_search_job(db_session, user_id=1, config_id=config.id, strategy=SearchStrategy.BROAD, payload={})
        complete_search_job(db_session, job.id, jobs_found=5)

        # Clean up
        result = cleanup_old_data(db_session, user_id=1, config=config)
        assert result["jobs_deleted"] >= 0