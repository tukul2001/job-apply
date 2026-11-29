"""Tests for Job Discovery module."""
import pytest
from datetime import datetime, timezone
from typing import Dict, Any, List
from unittest.mock import AsyncMock, MagicMock, patch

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
    NormalizedJobCreate,
    JobAlertCreate,
    JobMonitorConfigCreate,
)
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult
from app.services.job_discovery.scrapers.linkedin import LinkedInScraper
from app.services.job_discovery.scrapers.indeed import IndeedScraper
from app.services.job_discovery.scrapers.company_careers import CompanyCareersScraper
from app.services.job_discovery.aggregator import JobAggregator
from app.services.job_discovery.normalizer import JobNormalizer
from app.services.job_discovery.monitor import JobMonitor
from tests.utils import assert_response_ok, create_test_user


class DummyScraper(BaseScraper):
    """Dummy scraper for testing."""
    source = JobSource.LINKEDIN
    base_url = "https://test.com"

    async def search(self, **kwargs) -> ScrapingResult:
        result = ScrapingResult(source=self.source)
        result.scraped_jobs = [
            ScrapedJob(
                source=self.source,
                source_job_id="test_1",
                source_url="https://test.com/job/1",
                raw_title="Software Engineer",
                raw_company="Test Corp",
                raw_location="San Francisco, CA",
                raw_description="Python, React, AWS",
                raw_salary_min=120000,
                raw_salary_max=180000,
                raw_job_type="full-time",
                raw_job_level="senior",
            )
        ]
        result.jobs_found = 1
        result.status = "completed"
        return result

    async def get_job_details(self, job_url: str) -> ScrapedJob:
        return ScrapedJob(
            source=self.source,
            source_job_id="test_1",
            source_url=job_url,
            raw_title="Software Engineer",
            raw_company="Test Corp",
        )


class TestBaseScraper:
    """Test BaseScraper functionality."""

    @pytest.mark.asyncio
    async def test_rate_limiting(self):
        scraper = DummyScraper(rate_limit_per_minute=2, rate_limit_per_hour=10)
        # First two requests should pass
        assert scraper._check_rate_limits() is True
        scraper._increment_request_count()
        assert scraper._check_rate_limits() is True
        scraper._increment_request_count()
        # Third should fail
        assert scraper._check_rate_limits() is False

    @pytest.mark.asyncio
    async def test_normalize_job_type(self):
        scraper = DummyScraper()
        assert scraper._normalize_job_type("Full-time") == JobType.FULL_TIME
        assert scraper._normalize_job_type("PART TIME") == JobType.PART_TIME
        assert scraper._normalize_job_type("Contract") == JobType.CONTRACT
        assert scraper._normalize_job_type("Internship") == JobType.INTERNSHIP
        assert scraper._normalize_job_type("Temporary") == JobType.TEMPORARY
        assert scraper._normalize_job_type("Volunteer") == JobType.VOLUNTEER
        assert scraper._normalize_job_type("Unknown") is None

    @pytest.mark.asyncio
    async def test_normalize_job_level(self):
        scraper = DummyScraper()
        assert scraper._normalize_job_level("Entry") == JobLevel.ENTRY
        assert scraper._normalize_job_level("Junior") == JobLevel.JUNIOR
        assert scraper._normalize_job_level("Mid") == JobLevel.MID
        assert scraper._normalize_job_level("Senior") == JobLevel.SENIOR
        assert scraper._normalize_job_level("Lead") == JobLevel.LEAD
        assert scraper._normalize_job_level("Principal") == JobLevel.PRINCIPAL
        assert scraper._normalize_job_level("Director") == JobLevel.DIRECTOR
        assert scraper._normalize_job_level("VP") == JobLevel.VP
        assert scraper._normalize_job_level("CXO") == JobLevel.CXO
        assert scraper._normalize_job_level("Unknown") is None

    @pytest.mark.asyncio
    async def test_parse_salary(self):
        scraper = DummyScraper()
        min_s, max_s, curr = scraper._parse_salary("$100,000 - $150,000")
        assert min_s == 100000
        assert max_s == 150000
        assert curr == "USD"

        min_s, max_s, curr = scraper._parse_salary("€80k-120k")
        assert min_s == 80000
        assert max_s == 120000
        assert curr == "EUR"

        min_s, max_s, curr = scraper._parse_salary("£50000")
        assert min_s == 50000
        assert max_s == 50000
        assert curr == "GBP"


class TestJobNormalizer:
    """Test JobNormalizer functionality."""

    def test_normalize_job(self, db_session):
        normalizer = JobNormalizer(db_session)

        discovered = DiscoveredJob(
            source=JobSource.LINKEDIN,
            source_job_id="test_123",
            source_url="https://linkedin.com/jobs/view/123",
            raw_title="  Senior Python Developer  ",
            raw_company="  Test Corp Inc.  ",
            raw_location="San Francisco, CA (Remote)",
            raw_description="We need a Python developer with React and AWS experience.",
            raw_requirements="5+ years Python, 3+ years React",
            raw_salary_min=130000,
            raw_salary_max=170000,
            raw_salary_currency="USD",
            raw_job_type="full-time",
            raw_job_level="senior",
        )

        normalized = normalizer.normalize_job(discovered)

        assert normalized.title == "Senior Python Developer"
        assert normalized.company_name == "Test Corp"
        assert "Remote" not in normalized.location
        assert normalized.remote_type == "remote"
        assert normalized.job_type == JobType.FULL_TIME
        assert normalized.job_level == JobLevel.SENIOR
        assert normalized.salary_min == 130000
        assert normalized.salary_max == 170000
        assert "python" in (normalized.skills_required or [])
        assert "react" in (normalized.skills_required or [])
        assert "aws" in (normalized.skills_required or [])

    def test_find_duplicate_exact(self, db_session):
        normalizer = JobNormalizer(db_session)

        # Create existing normalized job
        existing = NormalizedJob(
            title="Software Engineer",
            company_name="Test Corp",
            source_count=1,
        )
        db_session.add(existing)
        db_session.flush()

        # Create discovered job linking to it
        discovered = DiscoveredJob(
            source=JobSource.LINKEDIN,
            source_job_id="existing_123",
            source_url="https://linkedin.com/jobs/view/123",
            raw_title="Software Engineer",
            raw_company="Test Corp",
        )
        db_session.add(discovered)
        db_session.flush()

        # Link them
        existing.discovered_jobs.append(discovered)
        db_session.commit()

        # Try to find duplicate for same source/job_id
        new_discovered = DiscoveredJob(
            source=JobSource.LINKEDIN,
            source_job_id="existing_123",
            source_url="https://linkedin.com/jobs/view/123",
            raw_title="Software Engineer",
            raw_company="Test Corp",
        )

        duplicate = normalizer.find_duplicate(new_discovered)
        assert duplicate is not None
        assert duplicate.id == existing.id

    def test_process_discovered_job_new(self, db_session):
        normalizer = JobNormalizer(db_session)

        discovered = DiscoveredJob(
            source=JobSource.LINKEDIN,
            source_job_id="new_123",
            source_url="https://linkedin.com/jobs/view/456",
            raw_title="Python Developer",
            raw_company="New Corp",
            raw_location="New York, NY",
            raw_description="Python, Django, PostgreSQL",
            raw_job_type="full-time",
            raw_job_level="mid",
        )
        db_session.add(discovered)
        db_session.commit()

        normalized = normalizer.process_discovered_job(discovered)

        assert normalized.id is not None
        assert normalized.title == "Python Developer"
        assert normalized.company_name == "New Corp"
        assert discovered.normalized is True
        assert discovered.normalized_job_id == normalized.id

    def test_process_discovered_job_merge(self, db_session):
        normalizer = JobNormalizer(db_session)

        # Create existing normalized job
        existing = NormalizedJob(
            title="Software Engineer",
            company_name="Test Corp",
            location="San Francisco, CA",
            description="Original description",
            salary_min=100000,
            salary_max=150000,
            skills_required=["python"],
            source_count=1,
            confidence_score=90.0,
        )
        db_session.add(existing)
        db_session.flush()

        # Create discovered job for same position
        discovered = DiscoveredJob(
            source=JobSource.INDEED,
            source_job_id="indeed_456",
            source_url="https://indeed.com/viewjob?jk=456",
            raw_title="Software Engineer",
            raw_company="Test Corp",
            raw_location="San Francisco, CA",
            raw_description="Better description with more details about Python and React",
            raw_requirements="Python, React, AWS required",
            raw_salary_min=120000,
            raw_salary_max=180000,
            raw_salary_currency="USD",
            raw_job_type="full-time",
            raw_job_level="senior",
        )
        db_session.add(discovered)
        db_session.commit()

        merged = normalizer.process_discovered_job(discovered)

        assert merged.id == existing.id
        assert merged.source_count == 2
        assert merged.salary_min == 100000  # Keeps existing min
        assert merged.salary_max == 150000  # Keeps existing max
        assert "react" in (merged.skills_required or [])
        assert "aws" in (merged.skills_required or [])
        assert merged.confidence_score > 90.0  # Increased


class TestJobAggregator:
    """Test JobAggregator functionality."""

    @pytest.mark.asyncio
    async def test_run_scraping_job(self, db_session):
        aggregator = JobAggregator(db_session)

        # Mock the scraper
        with patch.object(aggregator, 'get_scraper') as mock_get_scraper:
            mock_scraper = AsyncMock()
            mock_result = ScrapingResult(source=JobSource.LINKEDIN)
            mock_result.scraped_jobs = [
                ScrapedJob(
                    source=JobSource.LINKEDIN,
                    source_job_id="test_1",
                    source_url="https://linkedin.com/jobs/view/1",
                    raw_title="Software Engineer",
                    raw_company="Test Corp",
                )
            ]
            mock_result.jobs_found = 1
            mock_result.status = "completed"
            mock_scraper.search.return_value = mock_result
            mock_get_scraper.return_value = mock_scraper

            result = await aggregator.run_scraping_job(
                source=JobSource.LINKEDIN,
                search_params={"keywords": ["python"]},
            )

            assert result.status == "completed"
            assert result.jobs_found == 1

            # Check scraping job was recorded
            scraping_job = db_session.query(ScrapingJob).first()
            assert scraping_job is not None
            assert scraping_job.source == JobSource.LINKEDIN
            assert scraping_job.jobs_found == 1

    @pytest.mark.asyncio
    async def test_scrape_multiple_sources(self, db_session):
        aggregator = JobAggregator(db_session)

        with patch.object(aggregator, 'run_scraping_job') as mock_run:
            mock_run.return_value = ScrapingResult(
                source=JobSource.LINKEDIN,
                status="completed",
                jobs_found=5,
            )

            results = await aggregator.scrape_multiple_sources(
                sources=[JobSource.LINKEDIN, JobSource.INDEED],
                search_params={"keywords": ["python"]},
            )

            assert len(results) == 2
            assert JobSource.LINKEDIN in results
            assert JobSource.INDEED in results


class TestJobMonitor:
    """Test JobMonitor functionality."""

    def test_match_jobs_for_alert(self, db_session):
        monitor = JobMonitor(db_session)
        # Create test user directly
        from app.models.models import User
        user = User(email="test@example.com", hashed_password="testpass123")
        db_session.add(user)
        db_session.commit()

        # Create alert
        alert = JobAlert(
            user_id=user.id,
            name="Python Jobs",
            keywords=["python", "django"],
            locations=["San Francisco"],
            job_types=[JobType.FULL_TIME],
            salary_min=100000,
            remote_only=False,
            active=True,
        )
        db_session.add(alert)
        db_session.flush()

        # Create matching job
        job1 = NormalizedJob(
            title="Senior Python Developer",
            company_name="Tech Corp",
            location="San Francisco, CA",
            job_type=JobType.FULL_TIME,
            salary_min=120000,
            salary_max=180000,
            status=JobStatus.ACTIVE,
            posted_date=datetime.now(timezone.utc),
        )
        db_session.add(job1)

        # Create non-matching job (wrong location)
        job2 = NormalizedJob(
            title="Python Developer",
            company_name="Other Corp",
            location="New York, NY",
            job_type=JobType.FULL_TIME,
            salary_min=120000,
            status=JobStatus.ACTIVE,
            posted_date=datetime.now(timezone.utc),
        )
        db_session.add(job2)

        # Create non-matching job (wrong type)
        job3 = NormalizedJob(
            title="Python Contractor",
            company_name="Contract Corp",
            location="San Francisco, CA",
            job_type=JobType.CONTRACT,
            salary_min=120000,
            status=JobStatus.ACTIVE,
            posted_date=datetime.now(timezone.utc),
        )
        db_session.add(job3)
        db_session.commit()

        matches = monitor.match_jobs_for_alert(alert)

        assert len(matches) == 1
        assert matches[0].id == job1.id

    def test_match_jobs_exclude_keywords(self, db_session):
        monitor = JobMonitor(db_session)
        # Create test user directly
        from app.models.models import User
        user = User(email="test2@example.com", hashed_password="testpass123")
        db_session.add(user)
        db_session.commit()

        alert = JobAlert(
            user_id=user.id,
            name="Python Jobs",
            keywords=["python"],
            exclude_keywords=["junior", "entry"],
            active=True,
        )
        db_session.add(alert)
        db_session.flush()

        now = datetime.now(timezone.utc)
        # Matching job
        job1 = NormalizedJob(
            title="Senior Python Developer",
            company_name="Tech Corp",
            job_type=JobType.FULL_TIME,
            status=JobStatus.ACTIVE,
            posted_date=now,
        )
        db_session.add(job1)

        # Excluded by keyword
        job2 = NormalizedJob(
            title="Junior Python Developer",
            company_name="Other Corp",
            job_type=JobType.FULL_TIME,
            status=JobStatus.ACTIVE,
            posted_date=now,
        )
        db_session.add(job2)
        db_session.commit()

        matches = monitor.match_jobs_for_alert(alert)
        assert len(matches) == 1
        assert matches[0].id == job1.id


class TestJobDiscoveryEndpoints:
    """Test Job Discovery API endpoints."""

    def test_list_normalized_jobs(self, client, auth_headers, db_session):
        # Create test jobs
        job1 = NormalizedJob(
            title="Python Developer",
            company_name="Tech Corp",
            job_type=JobType.FULL_TIME,
            status=JobStatus.ACTIVE,
            posted_date=datetime.now(timezone.utc),
        )
        job2 = NormalizedJob(
            title="React Developer",
            company_name="Web Corp",
            job_type=JobType.FULL_TIME,
            status=JobStatus.ACTIVE,
            posted_date=datetime.now(timezone.utc),
        )
        db_session.add_all([job1, job2])
        db_session.commit()

        res = client.get("/api/v1/job-discovery/jobs", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 2

    def test_list_jobs_with_filters(self, client, auth_headers, db_session):
        job1 = NormalizedJob(
            title="Python Developer",
            company_name="Tech Corp",
            job_type=JobType.FULL_TIME,
            job_level=JobLevel.SENIOR,
            remote_type="remote",
            status=JobStatus.ACTIVE,
        )
        job2 = NormalizedJob(
            title="React Developer",
            company_name="Web Corp",
            job_type=JobType.CONTRACT,
            job_level=JobLevel.MID,
            remote_type="onsite",
            status=JobStatus.ACTIVE,
        )
        db_session.add_all([job1, job2])
        db_session.commit()

        # Filter by job_type
        res = client.get("/api/v1/job-discovery/jobs?job_type=full_time", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 1
        assert data[0]["title"] == "Python Developer"

        # Filter by remote_type
        res = client.get("/api/v1/job-discovery/jobs?remote_type=remote", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 1
        assert data[0]["remote_type"] == "remote"

    def test_create_job_alert(self, client, auth_headers, db_session):
        payload = {
            "name": "Python Jobs",
            "keywords": ["python", "django"],
            "locations": ["San Francisco"],
            "job_types": ["full_time"],
            "salary_min": 100000,
            "remote_only": True,
            "frequency": "daily",
        }
        res = client.post("/api/v1/job-discovery/alerts", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert data["name"] == "Python Jobs"
        assert data["keywords"] == ["python", "django"]
        assert data["remote_only"] is True

    def test_list_job_alerts(self, client, auth_headers, db_session):
        # Get the user created by auth_headers fixture by querying
        from app.models.models import User
        from app.services.auth.service import get_current_user
        # The auth_headers fixture already created a user
        user = db_session.query(User).filter(User.email.like("test_%@test.dev")).first()
        if not user:
            # Create one if not found
            user = User(email="alert_test@example.com", hashed_password="testpass123")
            db_session.add(user)
            db_session.commit()

        alert = JobAlert(user_id=user.id, name="Test Alert", active=True)
        db_session.add(alert)
        db_session.commit()

        res = client.get("/api/v1/job-discovery/alerts", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 1

    def test_create_monitor_config(self, client, auth_headers, db_session):
        payload = {
            "company_name": "Google",
            "career_page_url": "https://careers.google.com/jobs",
            "check_frequency_hours": 24,
            "notify_on_new": True,
        }
        res = client.post("/api/v1/job-discovery/monitors", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert data["company_name"] == "Google"
        assert data["check_frequency_hours"] == 24

    def test_get_scraping_history(self, client, auth_headers, db_session):
        scraping_job = ScrapingJob(
            source=JobSource.LINKEDIN,
            search_params={"keywords": ["python"]},
            status="completed",
            jobs_found=10,
            jobs_new=5,
        )
        db_session.add(scraping_job)
        db_session.commit()

        res = client.get("/api/v1/job-discovery/scraping-history", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 1
        assert data[0]["source"] == "linkedin"
        assert data[0]["jobs_found"] == 10