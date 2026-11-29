"""Tests for Phase 19: Job Discovery Integrations - BaseProvider and Adapters."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List, Optional

from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData
from app.services.integrations.linkedin import LinkedInProvider
from app.services.integrations.indeed import IndeedProvider
from app.services.integrations.glassdoor import GlassdoorProvider
from app.services.integrations.hackerrank import HackerRankProvider
from app.models.job_discovery import JobType, JobLevel


class TestProviderConfig:
    """Tests for ProviderConfig."""

    def test_provider_config_creation(self):
        """Test creating a ProviderConfig."""
        config = ProviderConfig(
            api_key="test_key",
            base_url="https://api.example.com",
            auth_type="api_key",
            rate_limit_per_minute=30,
            rate_limit_per_hour=1000,
            config={"version": "v1"}
        )
        assert config.api_key == "test_key"
        assert config.base_url == "https://api.example.com"
        assert config.auth_type == "api_key"
        assert config.rate_limit_per_minute == 30
        assert config.rate_limit_per_hour == 1000
        assert config.config == {"version": "v1"}

    def test_provider_config_defaults(self):
        """Test ProviderConfig with defaults."""
        config = ProviderConfig(api_key="test_key", base_url="https://api.example.com")
        assert config.rate_limit_per_minute == 10
        assert config.rate_limit_per_hour == 100
        assert config.auth_type == "api_key"
        assert config.config == {}


class TestNormalizedJobData:
    """Tests for NormalizedJobData."""

    def test_normalized_job_data_creation(self):
        """Test creating NormalizedJobData."""
        job = NormalizedJobData(
            source_job_id="12345",
            source_url="https://example.com/job/12345",
            title="Software Engineer",
            company_name="Tech Corp",
            location="San Francisco, CA",
            description="Job description",
            job_type=JobType.FULL_TIME,
            job_level=JobLevel.SENIOR,
            salary_min=100000,
            salary_max=150000,
            skills_required=["python", "aws"]
        )
        assert job.source_job_id == "12345"
        assert job.title == "Software Engineer"
        assert job.company_name == "Tech Corp"
        assert job.job_type == JobType.FULL_TIME
        assert job.job_level == JobLevel.SENIOR
        assert job.salary_min == 100000
        assert job.skills_required == ["python", "aws"]

    def test_normalized_job_data_defaults(self):
        """Test NormalizedJobData with defaults."""
        job = NormalizedJobData(
            source_job_id="12345",
            source_url="https://example.com/job/12345",
            title="Software Engineer",
            company_name="Tech Corp",
            location="San Francisco, CA"
        )
        assert job.source_job_id == "12345"
        assert job.job_type == JobType.FULL_TIME  # Default
        assert job.job_level is None
        assert job.salary_min is None
        assert job.salary_max is None
        assert job.skills_required == []
        assert job.description is None


class MockProvider(BaseProvider):
    """Mock provider for testing BaseProvider functionality."""

    def __init__(self, config: ProviderConfig, jobs_to_return: List[NormalizedJobData] = None, should_fail: bool = False):
        super().__init__(config)
        self.source_name = "mock"
        self.jobs_to_return = jobs_to_return or []
        self.should_fail = should_fail
        self.call_count = 0

    async def search_jobs(
        self,
        keywords: List[str],
        location: Optional[str] = None,
        job_type: Optional[str] = None,
        job_level: Optional[str] = None,
        remote_only: bool = False,
        page: int = 1,
        limit: int = 50
    ) -> List[NormalizedJobData]:
        self.call_count += 1
        if self.should_fail:
            raise Exception("API Error")
        return self.jobs_to_return

    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        return None


class TestBaseProvider:
    """Tests for BaseProvider abstract class."""

    def test_provider_creation(self):
        """Test creating a provider instance."""
        config = ProviderConfig(
            api_key="test_key",
            base_url="https://api.example.com"
        )
        provider = MockProvider(config)
        assert provider.config == config
        assert provider.source_name == "mock"

    def test_name_property(self):
        """Test the name property."""
        config = ProviderConfig(api_key="test_key", base_url="https://api.example.com")
        provider = MockProvider(config)
        # name property returns source_name
        assert provider.name == "mock"

    def test_rate_limiting(self):
        """Test rate limiting logic."""
        config = ProviderConfig(
            api_key="test_key",
            base_url="https://api.example.com",
            rate_limit_per_minute=2,
            rate_limit_per_hour=10
        )
        provider = MockProvider(config)

        # First call should not wait
        import time
        start = time.time()
        provider._wait_for_rate_limit()
        elapsed = time.time() - start
        assert elapsed < 0.1  # Should be nearly instant

        # Make a few more calls
        provider._wait_for_rate_limit()
        provider._wait_for_rate_limit()

    def test_search_jobs_returns_jobs(self):
        """Test that search_jobs returns the configured jobs."""
        config = ProviderConfig(api_key="test_key", base_url="https://api.example.com")
        provider = MockProvider(config, jobs_to_return=[])
        import asyncio
        jobs = asyncio.run(provider.search_jobs(["python"], "SF"))
        assert jobs == []

    def test_search_jobs_raises_on_failure(self):
        """Test that search_jobs raises on failure."""
        config = ProviderConfig(api_key="test_key", base_url="https://api.example.com")
        provider = MockProvider(config, should_fail=True)
        import asyncio
        with pytest.raises(Exception, match="API Error"):
            asyncio.run(provider.search_jobs(["python"], "SF"))


class TestLinkedInProvider:
    """Tests for LinkedInProvider."""

    def test_linkedin_provider_creation(self):
        """Test creating LinkedIn provider."""
        config = ProviderConfig(
            api_key="test_linkedin_key",
            base_url="https://api.linkedin.com/v2"
        )
        provider = LinkedInProvider(config)
        assert provider.source_name == "linkedin"
        assert provider.config.api_key == "test_linkedin_key"

    def test_linkedin_name_property(self):
        """Test LinkedIn provider name property."""
        config = ProviderConfig(api_key="test", base_url="https://api.linkedin.com/v2")
        provider = LinkedInProvider(config)
        assert provider.name == "linkedin"

    def test_search_jobs_returns_list(self):
        """Test that search_jobs returns a list."""
        config = ProviderConfig(api_key="placeholder", base_url="https://api.linkedin.com/v2")
        provider = LinkedInProvider(config)
        import asyncio
        jobs = asyncio.run(provider.search_jobs(["python"], "San Francisco"))
        assert isinstance(jobs, list)


class TestIndeedProvider:
    """Tests for IndeedProvider."""

    def test_indeed_provider_creation(self):
        """Test creating Indeed provider."""
        config = ProviderConfig(
            api_key="test_indeed_key",
            base_url="https://api.indeed.com/ads"
        )
        provider = IndeedProvider(config)
        assert provider.source_name == "indeed"
        assert provider.config.api_key == "test_indeed_key"

    def test_search_jobs_returns_list(self):
        """Test that search_jobs returns a list."""
        config = ProviderConfig(api_key="placeholder", base_url="https://api.indeed.com")
        provider = IndeedProvider(config)
        import asyncio
        jobs = asyncio.run(provider.search_jobs(["python"], "San Francisco"))
        assert isinstance(jobs, list)


class TestGlassdoorProvider:
    """Tests for GlassdoorProvider."""

    def test_glassdoor_provider_creation(self):
        """Test creating Glassdoor provider."""
        config = ProviderConfig(
            api_key="test_glassdoor_key",
            base_url="https://api.glassdoor.com/api/api.htm"
        )
        provider = GlassdoorProvider(config)
        assert provider.source_name == "glassdoor"

    def test_search_jobs_returns_list(self):
        """Test that search_jobs returns a list."""
        config = ProviderConfig(api_key="placeholder", base_url="https://api.glassdoor.com")
        provider = GlassdoorProvider(config)
        import asyncio
        jobs = asyncio.run(provider.search_jobs(["python"], "San Francisco"))
        assert isinstance(jobs, list)


class TestHackerRankProvider:
    """Tests for HackerRankProvider."""

    def test_hackerrank_provider_creation(self):
        """Test creating HackerRank provider."""
        config = ProviderConfig(
            api_key="test_hackerrank_key",
            base_url="https://api.hackerrank.com"
        )
        provider = HackerRankProvider(config)
        assert provider.source_name == "hackerrank"

    def test_search_jobs_returns_list(self):
        """Test that search_jobs returns a list."""
        config = ProviderConfig(api_key="placeholder", base_url="https://api.hackerrank.com")
        provider = HackerRankProvider(config)
        import asyncio
        jobs = asyncio.run(provider.search_jobs(["python"], "Austin, TX"))
        assert isinstance(jobs, list)

    def test_stub_results(self):
        """Test stub results when API key not configured."""
        config = ProviderConfig(api_key="placeholder", base_url="https://api.hackerrank.com")
        provider = HackerRankProvider(config)

        results = provider._get_stub_results(["python"], "Austin, TX", 10)
        assert len(results) == 2
        assert results[0].title == "Software Developer"
        assert results[1].title == "DevOps Engineer"
        assert all(r.source_job_id.startswith("hackerrank_stub") for r in results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])