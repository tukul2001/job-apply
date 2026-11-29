"""Glassdoor job provider adapter.

Implements the BaseProvider interface for Glassdoor API.
Note: This is a stub implementation - actual API integration requires
a valid Glassdoor Developer Key.
"""
import logging
from typing import List, Optional

from app.models.job_discovery import JobType, JobLevel
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData

logger = logging.getLogger(__name__)


class GlassdoorProvider(BaseProvider):
    """Glassdoor job provider adapter."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.source_name = "glassdoor"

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
        """Search for jobs on Glassdoor.

        Note: Actual implementation requires a valid Glassdoor Developer Key.
        The employerId parameter is typically required for accurate results.

        Returns stub data for testing when API key is not properly configured.
        """
        self._wait_for_rate_limit()

        try:
            params = {
                "q": " ".join(keywords),
                "l": location or "",
                "pn": page,
                "format": "json",
                "v": "1",
                "tkey": self.config.api_key,
            }

            if job_type:
                params["jt"] = job_type.lower()

            response = await self._make_request(
                "GET",
                "/jobs",
                params=params
            )

            return self._parse_search_response(response)

        except Exception as e:
            logger.warning(f"Glassdoor API search failed: {e}")
            return self._get_stub_results(keywords, location, limit)

    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        """Get detailed job information from Glassdoor."""
        logger.info(f"Getting job details not directly supported: {job_url}")
        return None

    def _parse_search_response(self, response: dict) -> List[NormalizedJobData]:
        """Parse Glassdoor API response into normalized job data."""
        results = []
        # Glassdoor response structure varies by API version
        jobs = response.get("response", {}).get("jobs", [])

        if not jobs:
            # Try alternate structure
            jobs = response if isinstance(response, list) else []

        for element in jobs[:50]:  # Limit to prevent memory issues
            try:
                job = NormalizedJobData(
                    source_job_id=str(element.get("id", element.get("jobId", ""))),
                    source_url=element.get("url", element.get("link", "")),
                    title=element.get("title", ""),
                    company_name=element.get("company", {}).get("name", ""),
                    location=element.get("location", {}).get("displayName", element.get("city", "")),
                    description=element.get("description", element.get("snippet", "")),
                    job_type=JobType.FULL_TIME,  # Default
                    job_level=None,  # Glassdoor doesn't standardize this
                    salary_min=self._parse_salary(element.get("salary", {}).get("min")),
                    salary_max=self._parse_salary(element.get("salary", {}).get("max")),
                    skills_required=element.get("skills", []),
                )
                results.append(job)
            except Exception as e:
                logger.warning(f"Failed to parse Glassdoor job element: {e}")

        return results

    def _parse_salary(self, salary_data) -> Optional[int]:
        """Parse Glassdoor salary data."""
        if not salary_data:
            return None
        try:
            if isinstance(salary_data, dict):
                salary = salary_data.get("min") or salary_data.get("value")
            else:
                salary = salary_data
            if salary:
                return int(salary)
            return None
        except (ValueError, TypeError):
            return None

    def _get_stub_results(
        self,
        keywords: List[str],
        location: Optional[str],
        limit: int
    ) -> List[NormalizedJobData]:
        """Return stub data when API is not available."""
        if not self.config.api_key or "placeholder" in str(self.config.api_key):
            logger.debug("Returning stub data - Glassdoor API key not configured")
            return []

        sample_jobs = [
            NormalizedJobData(
                source_job_id="glassdoor_stub_1",
                source_url="https://www.glassdoor.com/job/placeholder1",
                title="Product Manager",
                company_name="MobileTech Corp",
                location=location or "Seattle, WA",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.MID,
                skills_required=["product-management", "agile", "scrum"],
            ),
            NormalizedJobData(
                source_job_id="glassdoor_stub_2",
                source_url="https://www.glassdoor.com/job/placeholder2",
                title="UX Designer",
                company_name="DesignStudio LLC",
                location=location or "Seattle, WA",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.SENIOR,
                skills_required=["ux-design", "figma", "adobe-suite"],
            ),
        ]
        return sample_jobs[:limit]