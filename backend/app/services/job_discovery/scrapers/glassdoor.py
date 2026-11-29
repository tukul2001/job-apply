"""Glassdoor job scraper implementation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urljoin

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class GlassdoorScraper(BaseScraper):
    """Scraper for Glassdoor jobs.

    Glassdoor has an API and also allows web scraping for job listings.
    This implementation focuses on web scraping for public job listings.
    """

    source = JobSource.GLASSDOOR
    base_url = "https://www.glassdoor.com"
    SEARCH_URL = "https://www.glassdoor.com/jobSearch"
    rate_limit_per_minute = 5  # Glassdoor is strict with rate limits

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = None

    @property
    def client(self):
        """Get HTTP client with Glassdoor-specific headers."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Referer": "https://www.glassdoor.com/",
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
        """Search Glassdoor for jobs."""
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
                "p": page,
                "po": page * 20 - 20 if page > 1 else 0,  # Glassdoor pagination
            }

            if keywords:
                params["q"] = " ".join(keywords)
            if location:
                params["loc"] = location

            # Glassdoor job search URL
            url = "https://www.glassdoor.com/jobSearch/jobSearch.htm"

            response = await self._get(url, params=params)

            # Parse job listings
            jobs = self._parse_job_listings(response.text)

            for job in jobs[:limit]:
                result.scraped_jobs.append(job)
                result.jobs_found += 1

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"Glassdoor search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_job_listings(self, html: str) -> list[ScrapedJob]:
        """Parse job listings from Glassdoor HTML."""
        from bs4 import BeautifulSoup

        jobs = []
        soup = BeautifulSoup(html, "html.parser")

        # Find job cards
        # Glassdoor uses different selectors - try multiple patterns
        job_cards = soup.find_all("li", class_=re.compile(r"job-item|sd-item|react-job-listing"))
        if not job_cards:
            # Try alternative selector
            job_cards = soup.find_all("div", class_=re.compile(r"jobContainer|jobCard|joblisting"))

        for card in job_cards:
            try:
                job = self._parse_job_card(card)
                if job:
                    jobs.append(job)
            except Exception as exc:
                logger.debug(f"Failed to parse Glassdoor card: {exc}")
                continue

        return jobs

    def _parse_job_card(self, card) -> Optional[ScrapedJob]:
        """Parse a job card from Glassdoor search results."""
        from bs4 import BeautifulSoup

        # Extract URL
        link_elem = card.find("a", href=re.compile(r"/Job|glassdoor\.com"))
        if not link_elem:
            return None

        job_url = link_elem.get("href", "")
        if job_url and not job_url.startswith("http"):
            job_url = urljoin(self.base_url, job_url)

        # Extract title
        title_elem = card.find("a", class_=re.compile(r"jobTitle|title|anchor"))
        if not title_elem:
            title_elem = card.find("h2", class_=re.compile(r"title|jobTitle"))
        if not title_elem:
            title_elem = card.find("h3")
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # Extract company
        company_elem = card.find("span", class_=re.compile(r"company| employer"))
        if not company_elem:
            company_elem = card.find("div", class_=re.compile(r"company|employer"))
        raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Extract location
        location_elem = card.find("span", class_=re.compile(r"location|jobLocation"))
        if not location_elem:
            location_elem = card.find("div", class_=re.compile(r"location|location"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Extract job ID
        job_id_match = re.search(r'"jobId":\s*(\d+)', str(card))
        if not job_id_match:
            job_id_match = re.search(r'jobId=(\d+)', job_url)
        source_job_id = job_id_match.group(1) if job_id_match else self._generate_id(job_url)

        # Extract salary if present
        salary_elem = card.find("span", class_=re.compile(r"salary| Compensation"))
        raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
        if salary_elem:
            salary_text = salary_elem.get_text(strip=True)
            raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)

        if not raw_title or not raw_company:
            return None

        return ScrapedJob(
            source=self.source,
            source_job_id=source_job_id,
            source_url=job_url,
            raw_title=raw_title,
            raw_company=raw_company,
            raw_location=raw_location,
            raw_salary_min=raw_salary_min,
            raw_salary_max=raw_salary_max,
            raw_salary_currency=raw_salary_currency,
            raw_data={"scraped_from": "glassdoor"},
        )

    def _generate_id(self, url: str) -> str:
        """Generate a unique ID from URL."""
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:12]

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from Glassdoor job URL."""
        try:
            response = await self._get(job_url)
            return self._parse_job_details(response.text, job_url)
        except Exception as exc:
            logger.error(f"Failed to get Glassdoor job details: {exc}")
            return None

    def _parse_job_details(self, html: str, job_url: str) -> Optional[ScrapedJob]:
        """Parse detailed job info from Glassdoor job page."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_elem = soup.find("h1", class_=re.compile(r"jobTitle|title"))
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # Company
        company_elem = soup.find("div", class_=re.compile(r"company|employer"))
        if company_elem:
            company_link = company_elem.find("a")
            raw_company = company_link.get_text(strip=True) if company_link else company_elem.get_text(strip=True)
        else:
            raw_company = ""

        # Location
        location_elem = soup.find("div", class_=re.compile(r"location|address"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Description
        desc_elem = soup.find("div", id="JobDescription")
        if not desc_elem:
            desc_elem = soup.find("div", class_=re.compile(r"jobDescription|description"))
        raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

        # Job ID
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
            raw_data={"scraped_from": "glassdoor_details"},
        )