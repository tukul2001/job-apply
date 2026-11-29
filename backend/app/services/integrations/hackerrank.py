"""HackerRank job provider adapter.

Implements the BaseProvider interface for HackerRank Jobs API.
Note: This is a stub implementation - actual API integration requires
a valid HackerRank API key.
"""
import logging
from typing import List, Optional

from app.models.job_discovery import JobType, JobLevel
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData

logger = logging.getLogger(__name__)


class HackerRankProvider(BaseProvider):
    """HackerRank job provider adapter."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.source_name = "hackerrank"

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
        """Search for jobs on HackerRank.

        Note: Actual implementation requires a valid HackerRank API key.
        HackerRank Jobs API is primarily focused on technical roles.

        Returns stub data for testing when API key is not properly configured.
        """
        self._wait_for_rate_limit()

        try:
            params = {
                "query": " ".join(keywords),
                "location": location or "",
                "page": page,
                "limit": limit,
                "key": self.config.api_key,
            }

            if job_type:
                params["type"] = job_type.lower()
            if remote_only:
                params["remote"] = "true"

            response = await self._make_request(
                "GET",
                "/v1/jobs/search",
                params=params
            )

            return self._parse_search_response(response)

        except Exception as e:
            logger.warning(f"HackerRank API search failed: {e}")
            return self._get_stub_results(keywords, location, limit)

    async def get_job_details(self, job_url: str) -> Optional[NormalizedJobData]:
        """Get detailed job information from HackerRank."""
        self._wait_for_rate_limit()

        try:
            # Extract job ID from URL if possible
            import re
            match = re.search(r'/jobs/(\d+)', job_url)
            if match:
                job_id = match.group(1)
                response = await self._make_request(
                    "GET",
                    f"/v1/jobs/{job_id}",
                )
                return self._parse_single_job(response)
            return None
        except Exception as e:
            logger.error(f"Failed to get HackerRank job details: {e}")
            return None

    def _parse_search_response(self, response: dict) -> List[NormalizedJobData]:
        """Parse HackerRank API response into normalized job data."""
        results = []
        data = response.get("data", {}) or response
        jobs = data.get("jobs", data.get("results", []))

        for element in jobs[:50]:
            try:
                job = NormalizedJobData(
                    source_job_id=str(element.get("id", element.get("jobId", ""))),
                    source_url=element.get("url", element.get("link", "")),
                    title=element.get("title", ""),
                    company_name=element.get("company", {}).get("name", element.get("companyName", "")),
                    location=element.get("location", element.get("city", "")),
                    description=element.get("description", ""),
                    job_type=self._parse_job_type(element.get("jobType", "")),
                    job_level=self._parse_job_level(element.get("seniority", "")),
                    salary_min=self._parse_salary(element.get("salary", {}).get("min")),
                    salary_max=self._parse_salary(element.get("salary", {}).get("max")),
                    skills_required=element.get("skills", []),
                )
                results.append(job)
            except Exception as e:
                logger.warning(f"Failed to parse HackerRank job element: {e}")

        return results

    def _parse_single_job(self, response: dict) -> Optional[NormalizedJobData]:
        """Parse a single job from the response."""
        if not response:
            return None

        try:
            return NormalizedJobData(
                source_job_id=str(response.get("id", response.get("jobId", ""))),
                source_url=response.get("url", ""),
                title=response.get("title", ""),
                company_name=response.get("company", {}).get("name", response.get("companyName", "")),
                location=response.get("location", ""),
                description=response.get("description", ""),
                job_type=self._parse_job_type(response.get("jobType", "")),
                job_level=self._parse_job_level(response.get("seniority", "")),
                salary_min=self._parse_salary(response.get("salary", {}).get("min")),
                salary_max=self._parse_salary(response.get("salary", {}).get("max")),
                skills_required=response.get("skills", []),
            )
        except Exception as e:
            logger.warning(f"Failed to parse HackerRank single job: {e}")
            return None

    def _parse_job_type(self, job_type: str) -> JobType:
        """Parse HackerRank job type."""
        if not job_type:
            return JobType.FULL_TIME
        mapping = {
            "full_time": JobType.FULL_TIME,
            "full-time": JobType.FULL_TIME,
            "part_time": JobType.PART_TIME,
            "part-time": JobType.PART_TIME,
            "contract": JobType.CONTRACT,
            "internship": JobType.INTERNSHIP,
        }
        return mapping.get(job_type.lower(), JobType.FULL_TIME)

    def _parse_job_level(self, seniority: str) -> Optional[JobLevel]:
        """Parse HackerRank seniority level."""
        if not seniority:
            return None
        mapping = {
            "entry": JobLevel.ENTRY,
            "junior": JobLevel.JUNIOR,
            "mid": JobLevel.MID,
            "senior": JobLevel.SENIOR,
            "lead": JobLevel.LEAD,
            "principal": JobLevel.PRINCIPAL,
            "director": JobLevel.DIRECTOR,
        }
        return mapping.get(seniority.lower(), None)

    def _parse_salary(self, salary_data) -> Optional[int]:
        """Parse HackerRank salary data."""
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
        logger.debug("Returning stub data - HackerRank API key not configured")
        sample_jobs = [
            NormalizedJobData(
                source_job_id="hackerrank_stub_1",
                source_url="https://www.hackerrank.com/jobs/placeholder1",
                title="Software Developer",
                company_name="TechStart Inc.",
                location=location or "Austin, TX",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.MID,
                skills_required=["python", "go", "cloud-computing"],
            ),
            NormalizedJobData(
                source_job_id="hackerrank_stub_2",
                source_url="https://www.hackerrank.com/jobs/placeholder2",
                title="DevOps Engineer",
                company_name="CloudFirst Solutions",
                location=location or "Austin, TX",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.SENIOR,
                skills_required=["kubernetes", "docker", "ci-cd", "aws"],
            ),
        ]
        return sample_jobs[:limit]