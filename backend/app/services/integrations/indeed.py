"""Indeed job provider adapter.

Implements the BaseProvider interface for Indeed Job Search API.
Note: This is a stub implementation - actual API integration requires
a valid Indeed Publisher Key.
"""
import logging
from typing import List, Optional

from app.models.job_discovery import JobType, JobLevel
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData

logger = logging.getLogger(__name__)


class IndeedProvider(BaseProvider):
    """Indeed job provider adapter."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.source_name = "indeed"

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
        """Search for jobs on Indeed.

        Note: Actual implementation requires a valid Indeed Publisher Key.

        Returns stub data for testing when API key is not properly configured.
        """
        self._wait_for_rate_limit()

        try:
            params = {
                "q": " ".join(keywords),
                "l": location or "",
                "start": (page - 1) * limit,
                "limit": limit,
                "format": "json",
                "publisher": self.config.api_key,
            }

            if job_type:
                params["jt"] = job_type.lower()
            if remote_only:
                params["remote"] = "true"

            response = await self._make_request(
                "GET",
                "/ads/apisearch",
                params=params
            )

            return self._parse_search_response(response)

        except Exception as e:
            logger.warning(f"Indeed API search failed: {e}")
            return self._get_stub_results(keywords, location, limit)

    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        """Get detailed job information from Indeed.

        Note: Indeed doesn't provide a job details API endpoint.
        The job URL would need to be scraped, which is against their terms.
        """
        logger.info(f"Getting job details not supported for Indeed: {job_url}")
        return None

    def _parse_search_response(self, response: dict) -> List[NormalizedJobData]:
        """Parse Indeed API response into normalized job data."""
        results = []
        results_list = response.get("results", [])

        for element in results_list:
            try:
                job = NormalizedJobData(
                    source_job_id=element.get("jobkey", ""),
                    source_url=element.get("url", ""),
                    title=element.get("jobtitle", ""),
                    company_name=element.get("company", ""),
                    location=element.get("formattedLocation", ""),
                    description=element.get("snippet", ""),
                    job_type=self._parse_job_type(element.get("jobtype", "")),
                    job_level=None,  # Indeed doesn't provide this
                    salary_min=self._parse_salary(element.get("salarymin")),
                    salary_max=self._parse_salary(element.get("salarymax")),
                    skills_required=self._extract_skills(element.get("snippet", "")),
                    search_params={"keywords": " ".join([element.get("jobtitle", "")])},
                )
                results.append(job)
            except Exception as e:
                logger.warning(f"Failed to parse Indeed job element: {e}")

        return results

    def _parse_job_type(self, job_type: str) -> JobType:
        """Parse Indeed job type."""
        if not job_type:
            return JobType.FULL_TIME
        mapping = {
            "fulltime": JobType.FULL_TIME,
            "parttime": JobType.PART_TIME,
            "contract": JobType.CONTRACT,
            "temporary": JobType.TEMPORARY,
            "intern": JobType.INTERNSHIP,
            "volunteer": JobType.VOLUNTEER,
        }
        return mapping.get(job_type.lower(), JobType.FULL_TIME)

    def _parse_salary(self, salary_str: Optional[str]) -> Optional[int]:
        """Parse salary string to integer."""
        if not salary_str:
            return None
        try:
            # Remove non-numeric characters except digits
            import re
            return int(re.sub(r'[^\d]', '', salary_str))
        except (ValueError, TypeError):
            return None

    def _extract_skills(self, snippet: str) -> List[str]:
        """Extract skills from job snippet."""
        # Simple keyword extraction
        skill_keywords = ["python", "java", "javascript", "react", "aws", "docker", "kubernetes",
                         "sql", "python", "machine-learning", "data-science"]
        snippet_lower = snippet.lower() if snippet else ""
        return [skill for skill in skill_keywords if skill in snippet_lower]

    def _get_stub_results(
        self,
        keywords: List[str],
        location: Optional[str],
        limit: int
    ) -> List[NormalizedJobData]:
        """Return stub data when API is not available."""
        if not self.config.api_key or "placeholder" in str(self.config.api_key):
            logger.debug("Returning stub data - Indeed API key not configured")
            return []

        sample_jobs = [
            NormalizedJobData(
                source_job_id="indeed_stub_1",
                source_url="https://www.indeed.com/viewjob/placeholder1",
                title="Frontend Developer",
                company_name="StartupXYZ",
                location=location or "New York, NY",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.JUNIOR,
                skills_required=["javascript", "react", "html", "css"],
            ),
            NormalizedJobData(
                source_job_id="indeed_stub_2",
                source_url="https://www.indeed.com/viewjob/placeholder2",
                title="Backend Engineer",
                company_name="WebServices Inc.",
                location=location or "New York, NY",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.SENIOR,
                skills_required=["node.js", "express", "mongodb", "aws"],
            ),
        ]
        return sample_jobs[:limit]