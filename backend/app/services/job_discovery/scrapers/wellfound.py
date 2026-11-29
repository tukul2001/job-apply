"""Wellfound (formerly AngelList) job scraper implementation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urljoin, parse_qs

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class WellfoundScraper(BaseScraper):
    """Scraper for Wellfound (formerly AngelList) jobs.

    Wellfound is a platform for startup jobs, acquired by LinkedIn.
    It has a cleaner API-like interface for job listings.
    """

    source = JobSource.WELLFOUND
    base_url = "https://wellfound.com"
    SEARCH_URL = "https://wellfound.com/jobs"
    API_URL = "https://wellfound.com/api/jobs"
    rate_limit_per_minute = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = None

    @property
    def client(self):
        """Get HTTP client with Wellfound-specific headers."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/html,application/xhtml+xml, image/webp, */*; q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Referer": "https://wellfound.com/",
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
        """Search Wellfound for jobs."""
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
            # Build search parameters for Wellfound
            params = {}

            if keywords:
                params["q"] = " ".join(keywords)
            if location:
                params["location"] = location
            if remote_only:
                params["remote"] = "true"
            params["page"] = page
            params["limit"] = str(min(limit, 100))  # Wellfound caps at 100 per request

            # Try API endpoint first (json format)
            api_url = f"{self.API_URL}?{urlencode(params)}"

            try:
                response = await self._get(api_url)
                if response.headers.get("content-type", "").startswith("application/json"):
                    data = response.json()
                    jobs = self._parse_json_response(data)
                    result.status = "completed"
                    result.completed_at = datetime.now(timezone.utc)
                    return result
            except Exception as api_exc:
                logger.debug(f"API request failed, falling back to HTML: {api_exc}")

            # Fallback to HTML scraping
            url = self.SEARCH_URL
            response = await self._get(url, params=params)

            jobs = self._parse_html_response(response.text)

            for job in jobs[:limit]:
                result.scraped_jobs.append(job)
                result.jobs_found += 1

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"Wellfound search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_json_response(self, data: dict) -> list[ScrapedJob]:
        """Parse job listings from Wellfound JSON response."""
        jobs = []

        job_listings = data.get("results", data.get("jobs", data.get("data", [])))

        for item in job_listings:
            try:
                job = self._parse_job_json(item)
                if job:
                    jobs.append(job)
            except Exception as exc:
                logger.debug(f"Failed to parse Wellfound job: {exc}")
                continue

        return jobs

    def _parse_html_response(self, html: str) -> list[ScrapedJob]:
        """Parse job listings from Wellfound HTML."""
        from bs4 import BeautifulSoup

        jobs = []
        soup = BeautifulSoup(html, "html.parser")

        # Find job cards
        # Wellfound uses structured data
        job_cards = soup.find_all("a", href=re.compile(r"/jobs/"))

        for card in job_cards:
            try:
                job = self._parse_job_card(card)
                if job:
                    jobs.append(job)
            except Exception as exc:
                logger.debug(f"Failed to parse Wellfound card: {exc}")
                continue

        return jobs

    def _parse_job_card(self, card) -> Optional[ScrapedJob]:
        """Parse a job card link element."""
        job_url = card.get("href", "")
        if not job_url.startswith("http"):
            job_url = urljoin(self.base_url, job_url)

        # Extract job ID from URL
        job_id_match = re.search(r'/jobs/(\d+)', job_url)
        if job_id_match:
            source_job_id = job_id_match.group(1)
        else:
            source_job_id = self._generate_id(job_url)

        # Title is typically in the link text or a child span/h3
        raw_title = card.get_text(strip=True) or ""

        # Try to get title from specific elements
        title_elem = card.find(["h2", "h3", "span"], class_=re.compile(r"title|job_title|name"))
        if title_elem:
            raw_title = title_elem.get_text(strip=True)

        # Company might be nearby
        company_elem = card.find("span", class_=re.compile(r"company|organization"))
        raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Location
        location_elem = card.find("span", class_=re.compile(r"location|city|region"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        if raw_title and "Job" in raw_title.upper():
            # Clean up title
            raw_title = re.sub(r'\s*\|\s*.*$', '', raw_title)

        if not raw_title or not raw_company:
            return None

        return ScrapedJob(
            source=self.source,
            source_job_id=source_job_id,
            source_url=job_url,
            raw_title=raw_title,
            raw_company=raw_company,
            raw_location=raw_location,
            raw_data={"scraped_from": "wellfound"},
        )

    def _parse_job_json(self, item: dict) -> Optional[ScrapedJob]:
        """Parse a job from Wellfound JSON item."""
        # Extract URL
        job_url = item.get("url") or item.get("apply_url") or item.get("job_link")
        if job_url:
            if not job_url.startswith("http"):
                job_url = urljoin(self.base_url, job_url)

        # Extract title
        raw_title = item.get("title") or item.get("job_title") or item.get("name", "")

        # Extract company
        raw_company = item.get("company_name") or item.get("company", {}).get("name", "") or ""

        # Extract location
        raw_location = item.get("location") or item.get("city", "") or ""

        # Extract job ID
        source_job_id = str(item.get("id") or item.get("job_id") or self._generate_id(job_url))

        # Extract job type and level from tags/level
        tags = item.get("tags", []) or []
        job_type_str = item.get("type", "")
        job_level_str = item.get("level", "")

        raw_job_type = job_type_str if job_type_str else None
        raw_job_level = job_level_str if job_level_str else None

        # Salary (startup jobs often don't have posted salary)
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
            raw_job_type=raw_job_type,
            raw_job_level=raw_job_level,
            raw_salary_min=salary_min,
            raw_salary_max=salary_max,
            raw_salary_currency=currency,
            raw_data={"scraped_from": "wellfound_json", "tags": tags},
        )

    def _generate_id(self, url: str) -> str:
        """Generate a unique ID from URL."""
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:12]

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from Wellfound job URL."""
        try:
            response = await self._get(job_url)
            return self._parse_job_details(response.text, job_url)
        except Exception as exc:
            logger.error(f"Failed to get Wellfound job details: {exc}")
            return None

    def _parse_job_details(self, html: str, job_url: str) -> Optional[ScrapedJob]:
        """Parse detailed job info from Wellfound job page."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_elem = soup.find("h1", class_=re.compile(r"title|job-title|heading"))
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # Company with link
        company_elem = soup.find("a", href=re.compile(r"/company|companies"))
        if company_elem:
            raw_company = company_elem.get_text(strip=True)
        else:
            company_elem = soup.find("div", class_=re.compile(r"company|employer"))
            raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Location
        location_elem = soup.find("div", class_=re.compile(r"location|city"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Description
        desc_elem = soup.find("div", id="jobDescriptionText")
        if not desc_elem:
            desc_elem = soup.find("div", class_=re.compile(r"description|summary|content"))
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
            raw_data={"scraped_from": "wellfound_details"},
        )