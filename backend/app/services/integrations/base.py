"""Base provider interface and abstract class for job discovery integrations."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import HttpUrl

from app.models.job_discovery import JobType, JobLevel


@dataclass
class NormalizedJobData:
    """Standardized job data structure returned by provider adapters.

    This is used internally by providers to communicate normalized job data
    before it's persisted to the database.
    """
    source_job_id: str
    source_url: HttpUrl
    title: str
    company_name: str
    location: Optional[str] = None
    remote_type: Optional[str] = None
    job_type: JobType = JobType.FULL_TIME
    job_level: Optional[JobLevel] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    skills_required: List[str] = field(default_factory=list)
    search_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderConfig:
    """Configuration for a job provider."""
    api_key: str
    base_url: str
    auth_type: str = "api_key"
    rate_limit_per_minute: int = 10
    rate_limit_per_hour: int = 100
    config: Dict[str, Any] = field(default_factory=dict)


class BaseProvider(ABC):
    """Abstract base class for job provider adapters.

    All provider implementations (LinkedIn, Indeed, etc.) must inherit from this class
    and implement the abstract methods.
    """

    def __init__(self, config: ProviderConfig):
        """Initialize the provider with configuration.

        Args:
            config: Provider configuration including API key, URLs, and rate limits
        """
        self.config = config
        self.source_name: str = ""  # Override in subclass
        self._last_request_time: Optional[datetime] = None
        self._request_count_window: int = 0
        self._window_start: Optional[datetime] = None

    @property
    def name(self) -> str:
        """Return the provider name."""
        return self.source_name or self.__class__.__name__

    @abstractmethod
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
        """Search for jobs from the provider.

        Args:
            keywords: List of search keywords
            location: Location to search in
            job_type: Job type filter (full_time, part_time, etc.)
            job_level: Seniority level filter
            remote_only: Whether to only include remote jobs
            page: Page number for pagination
            limit: Maximum number of results per page

        Returns:
            List of normalized job data
        """
        pass

    @abstractmethod
    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        """Get detailed information for a specific job.

        Args:
            job_url: URL of the job to fetch details for

        Returns:
            Normalized job data or None if not found
        """
        pass

    async def test_connection(self) -> bool:
        """Test if the provider is accessible and credentials are valid.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Default implementation: attempt a simple health check
            await self._make_request("GET", "/health", timeout=5)
            return True
        except Exception as e:
            self.logger = getattr(self, '__log__', None)
            if self.logger:
                self.logger.warning(f"Connection test failed: {e}")
            return False

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Any:
        """Make an HTTP request to the provider API.

        This is a placeholder that should be implemented by subclasses
        using their preferred HTTP client (httpx, aiohttp, etc.).

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            **kwargs: Additional arguments (headers, params, json, timeout)

        Returns:
            Response data
        """
        import httpx

        headers = kwargs.pop("headers", {})
        timeout = kwargs.pop("timeout", 30)

        # Add authentication headers
        if self.config.auth_type == "api_key":
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        elif self.config.auth_type == "x-api-key":
            headers["X-API-Key"] = self.config.api_key

        url = f"{self.config.base_url.rstrip('/')}{endpoint}"

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(
                method, url,
                headers=headers,
                **kwargs
            )
            response.raise_for_status()
            return response.json()

    def _check_rate_limit(self) -> bool:
        """Check if we're within rate limits.

        Returns:
            True if within limits, False if rate limited
        """
        from datetime import datetime, timedelta
        import time

        now = datetime.now()
        window_start = self._window_start or now

        # Reset window if more than a minute has passed
        if (now - window_start).total_seconds() >= 60:
            self._window_start = now
            self._request_count_window = 0

        # Check if we've exceeded the per-minute limit
        if self._request_count_window >= self.config.rate_limit_per_minute:
            return False

        self._request_count_window += 1
        return True

    def _wait_for_rate_limit(self) -> None:
        """Wait if rate limit is exceeded."""
        import time

        if not self._check_rate_limit():
            # Calculate wait time
            wait_seconds = 60 - (datetime.now() - (self._window_start or datetime.now())).total_seconds()
            if wait_seconds > 0:
                time.sleep(wait_seconds + 0.1)
            self._window_start = datetime.now()
            self._request_count_window = 0


# Convenience imports for subclasses
__all__ = ["BaseProvider", "ProviderConfig", "NormalizedJobData"]