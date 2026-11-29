"""ZipRecruiter job scraper implementation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urljoin

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class ZipRecruiterScraper(BaseScraper):
    """Scraper for ZipRecruiter jobs.

    ZipRecruiter provides job listings that can be scraped from their public search interface.
    """

    source = JobSource.ZIPRECRUITER
    base_url = "https://www.ziprecruiter.com"
    SEARCH_URL = "https://www.ziprecruiter.com/job/search"
    rate_limit_per_minute = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = None

    @property
    def client(self):
        """Get HTTP client with ZipRecruiter-specific headers."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/plain, */*",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Referer": "https://www.ziprecruiter.com/",
                },
            )
        return self._client

    async def search(
        self,
        keywords: Optional[list[str]] = None,
        location: Optional[str] = None,
        job_type: Optional[JobType] = None,
        job_level: Optional[JobLevel] = None,
        remote_only: bool = False,
        page: int = 1,
        limit: int = 50,
    ) -> ScrapingResult:
        """Search ZipRecruiter for jobs."""
        result = ScrapingResult(
            source=self.source,
            search_params={
                "keywords": keywords,
                "location": location,
                "job_type": job_type.value if job_type else None,
                "job_level": job_level.value if job_level else None,
                "remote_only": remote_only,
                "page": page,
                "limit": limit,
            },
            status="running",
            started_at=datetime.now(timezone.utc),
        )

        try:
            # Build search parameters
            params = {
                "search": " ".join(keywords) if keywords else "",
                "location": location or "",
                "page": page,
            }

            # ZipRecruiter search endpoint
            url = "https://www.ziprecruiter.com/job-solr/search"

            headers = {
                "Accept": "application/json, text/javascript, text/html, application/xhtml+xml, image/webp, */*; q=0.8",
            }

            response = await self._get(url, params=params, headers=headers)

            # Parse JSON response
            data = response.json()

            jobs = self._parse_json_response(data)

            for job in jobs[:limit]:
                result.scraped_jobs.append(job)
                result.jobs_found += 1

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"ZipRecruiter search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_json_response(self, data: dict) -> list[ScrapedJob]:
        """Parse job listings from ZipRecruiter JSON response."""
        jobs = []

        job_listings = data.get("results", data.get("jobs", []))

        for item in job_listings:
            try:
                job = self._parse_job_json(item)
                if job:
                    jobs.append(job)
            except Exception as exc:
                logger.debug(f"Failed to parse ZipRecruiter job: {exc}")
                continue

        return jobs

    def _parse_job_json(self, item: dict) -> Optional[ScrapedJob]:
        """Parse a job from ZipRecruiter JSON item."""
        # Extract URL
        job_url = item.get("apply_url") or item.get("url") or item.get("job_link")
        if job_url:
            if not job_url.startswith("http"):
                job_url = urljoin(self.base_url, job_url)

        # Extract title
        raw_title = item.get("title") or item.get("job_title") or item.get("name", "")

        # Extract company
        raw_company = item.get("company_name") or item.get("company", {}).get("name", "")

        # Extract location
        raw_location = item.get("location") or item.get("job_location") or ""

        # Extract job ID
        source_job_id = str(item.get("id") or item.get("job_id") or self._generate_id(job_url))

        # Extract salary
        salary_min, salary_max, currency = None, None, "USD"
        salary_info = item.get("salary", {})
        if salary_info:
            salary_min = salary_info.get("min")
            salary_max = salary_info.get("max")
            currency = salary_info.get("currency", "USD")

        if not raw_title or not raw_company:
            return None

        return ScrapedJob(
            source=self.source,
            source_job_id=source_job_id,
            source_url=job_url,
            raw_title=raw_title,
            raw_company=raw_company,
            raw_location=raw_location,
            raw_salary_min=salary_min,
            raw_salary_max=salary_max,
            raw_salary_currency=currency,
            raw_data={"scraped_from": "ziprecruiter_json"},
        )

    def _generate_id(self, url: str) -> str:
        """Generate a unique ID from URL."""
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:12]

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from ZipRecruiter job URL."""
        try:
            response = await self._get(job_url)
            return self._parse_job_details(response.text, job_url)
        except Exception as exc:
            logger.error(f"Failed to get ZipRecruiter job details: {exc}")
            return None

    def _parse_job_details(self, html: str, job_url: str) -> Optional[ScrapedJob]:
        """Parse detailed job info from ZipRecruiter job page."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_elem = soup.find("h1", class_=re.compile(r"job_title|title"))
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # Company
        company_elem = soup.find("div", class_=re.compile(r"company|employer"))
        raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Location
        location_elem = soup.find("div", class_=re.compile(r"location|jobLocation"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Description
        desc_elem = soup.find("div", id="jobDescriptionText")
        if not desc_elem:
            desc_elem = soup.find("div", class_=re.compile(r"job_description|description|summary"))
        raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

        # Job ID in page
        job_id_match = re.search(r'"jobId":\s*(\d+)', html)
        source_job_id = job_id_match.group(1) if job_id_match else self._generate_id(job_url)

        if not raw_title or not raw_company:
            return None

        return ScrapedJob(
            source=self.source,
            source_job_id=source_job_id,
            source_url=job_url,
            raw_title=raw_title,
            raw_company=raw_company,
            raw_location=raw_location,
            raw_description=raw_description,
            raw_data={"scraped_from": "ziprecruiter_details"},
        )