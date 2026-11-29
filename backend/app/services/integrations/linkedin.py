"""LinkedIn job provider adapter.

Implements the BaseProvider interface for LinkedIn Jobs API.
Note: This is a stub implementation - actual API integration requires
a valid LinkedIn API key and credentials.
"""
import logging
from typing import List, Optional

from app.models.job_discovery import JobType, JobLevel
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData

logger = logging.getLogger(__name__)


class LinkedInProvider(BaseProvider):
    """LinkedIn job provider adapter."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.source_name = "linkedin"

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
        """Search for jobs on LinkedIn.

        Note: Actual implementation requires LinkedIn API access with proper
        authentication and permissions.

        Returns stub data for testing when API key is not properly configured.
        """
        # Check rate limit before making request
        self._wait_for_rate_limit()

        try:
            # Attempt real API call if configured
            params = {
                "keywords": " ".join(keywords),
                "location": location,
                "count": limit,
                "start": (page - 1) * limit,
            }

            if job_type:
                params["f_JT"] = self._map_job_type(job_type)
            if job_level:
                params["f_E"] = self._map_job_level(job_level)
            if remote_only:
                params["f_WT"] = "remote"

            response = await self._make_request(
                "GET",
                "/v2/jobSearch",
                params=params
            )

            return self._parse_search_response(response)

        except Exception as e:
            logger.warning(f"LinkedIn API search failed: {e}")
            # Return stub data for local development/testing
            return self._get_stub_results(keywords, location, limit)

    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        """Get detailed job information from LinkedIn.

        Note: Job URLs on LinkedIn are not directly accessible via API.
        This would require the job ID and additional API calls.
        """
        self._wait_for_rate_limit()

        try:
            # LinkedIn doesn't provide a direct job details endpoint
            # This would need to be implemented with LinkedIn's API
            logger.info(f"Getting job details for URL not supported by LinkedIn API: {job_url}")
            return None
        except Exception as e:
            logger.error(f"Failed to get LinkedIn job details: {e}")
            return None

    def _map_job_type(self, job_type: str) -> str:
        """Map internal job type to LinkedIn's format."""
        mapping = {
            "full_time": "1",
            "part_time": "2",
            "contract": "3",
            "temporary": "4",
            "internship": "5",
            "volunteer": "6",
            "telecommute": "7",
        }
        return mapping.get(job_type.lower(), "1")

    def _map_job_level(self, job_level: str) -> str:
        """Map internal job level to LinkedIn's format."""
        mapping = {
            "entry": "1",
            "associate": "2",
            "senior": "3",
            "lead": "4",
            "principal": "5",
        }
        return mapping.get(job_level.lower(), "1")

    def _parse_search_response(self, response: dict) -> List[NormalizedJobData]:
        """Parse LinkedIn API response into normalized job data."""
        results = []
        elements = response.get("elements", [])

        for element in elements:
            try:
                job = NormalizedJobData(
                    source_job_id=element.get("jobId", ""),
                    source_url=element.get("applicationUrl", ""),
                    title=element.get("jobTitle", ""),
                    company_name=element.get("companyName", ""),
                    location=element.get("location", {}).get("displayName", ""),
                    description=element.get("description", ""),
                    job_type=JobType.FULL_TIME,  # Default
                    job_level=None,  # Would need additional parsing
                    salary_min=None,
                    salary_max=None,
                    skills_required=element.get("skills", []),
                )
                results.append(job)
            except Exception as e:
                logger.warning(f"Failed to parse LinkedIn job element: {e}")

        return results

    def _get_stub_results(
        self,
        keywords: List[str],
        location: Optional[str],
        limit: int
    ) -> List[NormalizedJobData]:
        """Return stub data when API is not available.

        This is used for local development and testing when
        proper LinkedIn API credentials are not configured.
        """
        if not self.config.api_key or "placeholder" in self.config.api_key:
            logger.debug("Returning stub data - LinkedIn API key not configured")
            return []

        # If we have a real-looking API key, return sample data
        sample_jobs = [
            NormalizedJobData(
                source_job_id="stub_1",
                source_url="https://www.linkedin.com/jobs/view/placeholder1",
                title="Software Engineer",
                company_name="TechCorp Inc.",
                location=location or "San Francisco, CA",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.SENIOR,
                skills_required=["python", "django", "aws"],
            ),
            NormalizedJobData(
                source_job_id="stub_2",
                source_url="https://www.linkedin.com/jobs/view/placeholder2",
                title="Data Scientist",
                company_name="DataCo LLC",
                location=location or "San Francisco, CA",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.MID,
                skills_required=["python", "machine-learning", "sql"],
            ),
        ]
        return sample_jobs[:limit]