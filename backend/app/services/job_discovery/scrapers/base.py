"""Base scraper class for job discovery."""
from __future__ import annotations

import abc
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx
from pydantic import BaseModel, HttpUrl, Field

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.ai_providers.factory import get_factory

logger = logging.getLogger(__name__)


class ScrapedJob(BaseModel):
    """Represents a job scraped from an external source."""
    source: JobSource
    source_job_id: str
    source_url: HttpUrl

    # Raw job data
    raw_title: str
    raw_company: str
    raw_location: Optional[str] = None
    raw_description: Optional[str] = None
    raw_requirements: Optional[str] = None
    raw_salary_min: Optional[int] = None
    raw_salary_max: Optional[int] = None
    raw_salary_currency: str = "USD"
    raw_job_type: Optional[str] = None
    raw_job_level: Optional[str] = None
    raw_posted_date: Optional[datetime] = None
    raw_expires_date: Optional[datetime] = None
    raw_data: Optional[Dict[str, Any]] = None


@dataclass
class ScrapingResult:
    """Result of a scraping job."""
    source: JobSource
    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    search_params: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"  # pending, running, completed, failed
    jobs_found: int = 0
    jobs_new: int = 0
    jobs_updated: int = 0
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    scraped_jobs: List[ScrapedJob] = field(default_factory=list)


class BaseScraper(abc.ABC):
    """Abstract base class for job scrapers."""

    # Class-level config
    source: JobSource
    base_url: str
    rate_limit_per_minute: int = 10
    rate_limit_per_hour: int = 100
    request_timeout: int = 30
    max_retries: int = 3

    def __init__(
        self,
        *,
        rate_limit_per_minute: Optional[int] = None,
        rate_limit_per_hour: Optional[int] = None,
        request_timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
    ):
        """Initialize scraper with optional config overrides."""
        if rate_limit_per_minute:
            self.rate_limit_per_minute = rate_limit_per_minute
        if rate_limit_per_hour:
            self.rate_limit_per_hour = rate_limit_per_hour
        if request_timeout:
            self.request_timeout = request_timeout
        if max_retries:
            self.max_retries = max_retries

        self._client: Optional[httpx.AsyncClient] = None
        self._last_request_time: Optional[datetime] = None
        self._request_count_minute = 0
        self._request_count_hour = 0
        self._minute_window_start: Optional[datetime] = None
        self._hour_window_start: Optional[datetime] = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; AI-Career-Agent/1.0; +https://github.com/ai-career-agent)"
                },
            )
        return self._client

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> BaseScraper:
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    # ── Rate Limiting ────────────────────────────────────────────────

    def _check_rate_limits(self) -> bool:
        """Check if we're within rate limits. Returns True if we can proceed."""
        now = datetime.now(timezone.utc)

        # Reset minute window
        if self._minute_window_start is None or (now - self._minute_window_start).total_seconds() >= 60:
            self._minute_window_start = now
            self._request_count_minute = 0

        # Reset hour window
        if self._hour_window_start is None or (now - self._hour_window_start).total_seconds() >= 3600:
            self._hour_window_start = now
            self._request_count_hour = 0

        if self._request_count_minute >= self.rate_limit_per_minute:
            return False
        if self._request_count_hour >= self.rate_limit_per_hour:
            return False

        return True

    async def _wait_for_rate_limit(self) -> None:
        """Wait until rate limit allows a request."""
        import asyncio
        while not self._check_rate_limits():
            await asyncio.sleep(1)

    def _increment_request_count(self) -> None:
        """Increment request counters."""
        self._request_count_minute += 1
        self._request_count_hour += 1
        self._last_request_time = datetime.now(timezone.utc)

    # ── HTTP Helpers ────────────────────────────────────────────────

    async def _get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> httpx.Response:
        """GET request with rate limiting and retries."""
        await self._wait_for_rate_limit()

        for attempt in range(self.max_retries):
            try:
                self._increment_request_count()
                response = await self.client.get(url, params=params, headers=headers)
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:  # Rate limited
                    wait_time = int(exc.response.headers.get("Retry-After", "60"))
                    logger.warning(f"Rate limited by {self.source.value}, waiting {wait_time}s")
                    import asyncio
                    await asyncio.sleep(wait_time)
                    continue
                elif exc.response.status_code >= 500:
                    logger.warning(f"Server error {exc.response.status_code}, retrying...")
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise
            except httpx.RequestError as exc:
                logger.warning(f"Request error: {exc}, retrying...")
                await asyncio.sleep(2 ** attempt)

        raise Exception(f"Max retries exceeded for {url}")

    async def _post(
        self,
        url: str,
        json: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> httpx.Response:
        """POST request with rate limiting and retries."""
        await self._wait_for_rate_limit()

        for attempt in range(self.max_retries):
            try:
                self._increment_request_count()
                response = await self.client.post(url, json=json, data=data, headers=headers)
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:
                    wait_time = int(exc.response.headers.get("Retry-After", "60"))
                    logger.warning(f"Rate limited by {self.source.value}, waiting {wait_time}s")
                    import asyncio
                    await asyncio.sleep(wait_time)
                    continue
                elif exc.response.status_code >= 500:
                    logger.warning(f"Server error {exc.response.status_code}, retrying...")
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise
            except httpx.RequestError as exc:
                logger.warning(f"Request error: {exc}, retrying...")
                await asyncio.sleep(2 ** attempt)

        raise Exception(f"Max retries exceeded for {url}")

    # ── Abstract Methods ────────────────────────────────────────────

    @abc.abstractmethod
    async def search(
        self,
        keywords: Optional[List[str]] = None,
        location: Optional[str] = None,
        job_type: Optional[JobType] = None,
        job_level: Optional[JobLevel] = None,
        remote_only: bool = False,
        page: int = 1,
        limit: int = 50,
    ) -> ScrapingResult:
        """Search for jobs matching criteria. Must be implemented by subclasses."""
        pass

    @abc.abstractmethod
    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from a job URL. Must be implemented by subclasses."""
        pass

    # ── Helper Methods ──────────────────────────────────────────────

    def _normalize_job_type(self, raw_type: Optional[str]) -> Optional[JobType]:
        """Normalize job type string to JobType enum."""
        if not raw_type:
            return None
        raw_lower = raw_type.lower()
        mapping = {
            "full": JobType.FULL_TIME,
            "full-time": JobType.FULL_TIME,
            "fulltime": JobType.FULL_TIME,
            "part": JobType.PART_TIME,
            "part-time": JobType.PART_TIME,
            "parttime": JobType.PART_TIME,
            "contract": JobType.CONTRACT,
            "contractor": JobType.CONTRACT,
            "freelance": JobType.CONTRACT,
            "intern": JobType.INTERNSHIP,
            "internship": JobType.INTERNSHIP,
            "temp": JobType.TEMPORARY,
            "temporary": JobType.TEMPORARY,
            "volunteer": JobType.VOLUNTEER,
        }
        for key, value in mapping.items():
            if key in raw_lower:
                return value
        return None

    def _normalize_job_level(self, raw_level: Optional[str]) -> Optional[JobLevel]:
        """Normalize job level string to JobLevel enum."""
        if not raw_level:
            return None
        raw_lower = raw_level.lower()
        mapping = {
            "entry": JobLevel.ENTRY,
            "junior": JobLevel.JUNIOR,
            "mid": JobLevel.MID,
            "middle": JobLevel.MID,
            "senior": JobLevel.SENIOR,
            "sr": JobLevel.SENIOR,
            "lead": JobLevel.LEAD,
            "principal": JobLevel.PRINCIPAL,
            "staff": JobLevel.PRINCIPAL,
            "director": JobLevel.DIRECTOR,
            "vp": JobLevel.VP,
            "vice president": JobLevel.VP,
            "cxo": JobLevel.CXO,
            "chief": JobLevel.CXO,
        }
        for key, value in mapping.items():
            if key in raw_lower:
                return value
        return None

    def _parse_salary(self, salary_text: Optional[str]) -> tuple[Optional[int], Optional[int], str]:
        """Parse salary text into min, max, and currency."""
        if not salary_text:
            return None, None, "USD"

        import re
        # Find currency
        currency_match = re.search(r'[\$€£¥₹]', salary_text)
        currency = "USD"
        if currency_match:
            curr_char = currency_match.group()
            currency_map = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR"}
            currency = currency_map.get(curr_char, "USD")

        # Extract numbers
        numbers = re.findall(r'[\d,]+', salary_text.replace(',', ''))
        if not numbers:
            return None, None, currency

        nums = [int(n) for n in numbers]

        # Handle ranges like "100k-150k" or "100000-150000"
        if "k" in salary_text.lower() or "K" in salary_text:
            nums = [n * 1000 for n in nums]

        if len(nums) >= 2:
            return min(nums), max(nums), currency
        elif len(nums) == 1:
            return nums[0], nums[0], currency

        return None, None, currency

    async def _enrich_with_ai(self, job: ScrapedJob) -> ScrapedJob:
        """Use AI to enrich job data (extract skills, improve description, etc.)."""
        try:
            factory = get_factory()
            provider = factory.get_best_provider()
            if not provider:
                return job

            # Extract skills from description
            if job.raw_description:
                prompt = f"""Extract technical skills, tools, and technologies mentioned in this job description.
Return a JSON list of skills only, no explanations.

Job Description:
{job.raw_description[:3000]}"""

                response = await provider.generate(prompt, max_tokens=500, temperature=0.1)
                try:
                    import json
                    skills = json.loads(response.text.strip())
                    if isinstance(skills, list):
                        job.raw_data = job.raw_data or {}
                        job.raw_data["extracted_skills"] = skills
                except json.JSONDecodeError:
                    pass

        except Exception as exc:
            logger.debug(f"AI enrichment failed: {exc}")

        return job