"""Base class for portal skills - pluggable job entry sources."""
from __future__ import annotations

import asyncio
import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import HttpUrl

logger = logging.getLogger(__name__)


@dataclass
class JobEntry:
    """Standardized job entry returned by portal skills."""
    source_job_id: str
    source_url: HttpUrl
    title: str
    company_name: str
    location: Optional[str] = None
    remote: bool = False
    description: Optional[str] = None
    salary_range: Optional[str] = None
    posted_at: Optional[datetime] = None
    raw_data: Dict[str, Any] = field(default_factory=dict)
    source: str = "portal_skill"


class BasePortalSkill(ABC):
    """Base class for all portal skills.

    Portal skills are pluggable job entry sources that can scrape job boards,
    use APIs, or integrate with other platforms. Each skill implements
    standardized methods for search and detail fetching.

    Usage:
        class MyPortalSkill(BasePortalSkill):
            def supported_types(self) -> List[str]:
                return ["my_job_board"]

            async def search(self, query: str, **kwargs) -> List[JobEntry]:
                # Implement search logic
                pass

    """

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        portal_type: str,
        timeout_seconds: int = 30,
    ):
        self.name = name
        self.config = config
        self.portal_type = portal_type
        self.timeout_seconds = timeout_seconds
        self._session_id = str(uuid.uuid4())
        self._created_at = datetime.now(timezone.utc)

    @property
    def skill_id(self) -> str:
        """Unique identifier for this skill instance."""
        return f"{self.portal_type}:{self._session_id}"

    @abstractmethod
    async def search(
        self,
        query: str,
        location: Optional[str] = None,
        job_type: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 50,
        offset: int = 0,
        **kwargs: Any,
    ) -> List[JobEntry]:
        """Search for jobs from this portal.

        Args:
            query: Search query string
            location: Location filter
            job_type: Job type filter (full_time, part_time, etc.)
            remote_only: Only return remote jobs
            limit: Maximum number of results
            offset: Pagination offset
            **kwargs: Portal-specific parameters

        Returns:
            List of JobEntry objects
        """
        ...

    async def get_details(self, url: HttpUrl) -> Optional[JobEntry]:
        """Get detailed information for a job.

        Args:
            url: URL of the job to fetch

        Returns:
            JobEntry with full details or None if not found
        """
        # Default implementation just returns the URL
        # Override in subclasses for detailed scraping
        return None

    async def test_connection(self) -> bool:
        """Test if the portal is accessible."""
        try:
            # Default: assume connection works
            # Override in subclasses that need auth/testing
            return True
        except Exception as e:
            logger.warning(f"Portal skill {self.name} connection test failed: {e}")
            return False

    def map_to_database_job(
        self,
        job_entry: JobEntry,
        user_id: int,
    ) -> Dict[str, Any]:
        """Map a JobEntry to database job fields.

        Args:
            job_entry: The job entry from the portal
            user_id: User ID to associate the job with

        Returns:
            Dictionary of fields for database Job model
        """
        return {
            "user_id": user_id,
            "title": job_entry.title,
            "company": job_entry.company_name,
            "location": job_entry.location,
            "remote": job_entry.remote,
            "description": job_entry.description,
            "url": str(job_entry.source_url),
            "salary_range": job_entry.salary_range,
            "posted_at": job_entry.posted_at,
            "source": f"portal:{self.portal_type}",
            "raw_data": job_entry.raw_data,
        }

    async def close(self) -> None:
        """Clean up resources (sessions, connections, etc.)."""
        pass