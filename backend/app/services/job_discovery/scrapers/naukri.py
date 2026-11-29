"""Naukri.com job scraper implementation.

Naukri.com is India's leading job portal. This scraper handles job listings
with support for Indian Rupee (INR) currency.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urljoin

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class NaukriScraper(BaseScraper):
    """Scraper for Naukri.com jobs.

    Naukri.com is India's premier job portal with extensive job listings.
    Supports INR currency for Indian salary information.
    """

    source = JobSource.NAUKRI
    base_url = "https://www.naukri.com"
    SEARCH_URL = "https://www.naukri.com/job-search"
    rate_limit_per_minute = 5  # Naukri has strict anti-bot measures

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = None

    @property
    def client(self):
        """Get HTTP client with Naukri-specific headers."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Referer": "https://www.naukri.com/",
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
        """Search Naukri for jobs."""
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
            # Build search parameters for Naukri
            # Naukri uses URL structure: https://www.naukri.com/{keyword}-jobs-in-{location}?page={page}
            # or https://www.naukri.com/jobs-in-{location}?page={page}

            keyword_str = "-".join(keywords) if keywords else "jobs"
            location_str = location.lower().replace(" ", "-") if location else "india"

            # Naukri search URL pattern
            url = f"{self.base_url}/{keyword_str}-jobs-in-{location_str}"

            params = {"page": page}

            response = await self._get(url, params=params)

            # Parse job listings
            jobs = self._parse_job_listings(response.text)

            for job in jobs[:limit]:
                result.scraped_jobs.append(job)
                result.jobs_found += 1

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"Naukri search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_job_listings(self, html: str) -> list[ScrapedJob]:
        """Parse job listings from Naukri HTML."""
        from bs4 import BeautifulSoup

        jobs = []
        soup = BeautifulSoup(html, "html.parser")

        # Naukri job cards use various class patterns
        # Try to find job listing elements
        job_cards = soup.find_all("a", href=re.compile(r"/jobs/\d+"))

        if not job_cards:
            # Try alternative selectors
            job_cards = soup.find_all("div", class_=re.compile(r"job-card|jobItem|srp-jobitem"))

        # Also try article elements which Naukri sometimes uses
        if not job_cards:
            job_cards = soup.find_all("article", class_=re.compile(r"job|srp"))

        for card in job_cards:
            try:
                job = self._parse_job_card(card)
                if job:
                    jobs.append(job)
            except Exception as exc:
                logger.debug(f"Failed to parse Naukri card: {exc}")
                continue

        return jobs

    def _parse_job_card(self, card) -> Optional[ScrapedJob]:
        """Parse a job card link element."""
        # Extract URL
        link_elem = card if card.name == "a" else card.find("a", href=re.compile(r"/jobs/"))

        if link_elem:
            job_url = link_elem.get("href", "")
        else:
            return None

        if not job_url.startswith("http"):
            job_url = urljoin(self.base_url, job_url)

        # Extract job ID from URL
        job_id_match = re.search(r'/jobs/(\d+)', job_url)
        if job_id_match:
            source_job_id = job_id_match.group(1)
        else:
            source_job_id = self._generate_id(job_url)

        # Title
        title_elem = card.find(["h1", "h2", "h3", "a"], class_=re.compile(r"title|job-title|title"))
        if not title_elem and card.name == "a":
            title_elem = card
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # If title looks like it includes company or location, clean it
        if raw_title:
            # Remove common suffixes
            raw_title = re.sub(r'\s*\|\s*.*$', '', raw_title)

        # Company
        company_elem = card.find("span", class_=re.compile(r"company|organization|emp"))
        if not company_elem:
            # Try finding in parent elements
            parent = card.parent
            while company_elem is None and parent:
                company_elem = parent.find("span", class_=re.compile(r"company|organization|emp"))
                parent = parent.parent if hasattr(parent, 'parent') else None

        if not company_elem:
            # Try alternative patterns
            company_elem = card.find("a", class_=re.compile(r"company|org"))

        raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Location
        location_elem = card.find("span", class_=re.compile(r"location|city|loc"))
        if not location_elem:
            location_elem = card.find("a", class_=re.compile(r"location|loc"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Location might be in a different format - try common patterns
        if not raw_location:
            # Naukri often shows location as "City (Location)"
            loc_match = re.search(r'(Bombay|Mumbai|Bangalore|Bengaluru|Delhi|Hyderabad|Chennai|Pune|Kolkata|Gurugram|Noida)', html, re.I)
            if loc_match:
                raw_location = loc_match.group(1)

        # Extract salary - Naukri shows in INR for Indian roles
        salary_text = ""
        salary_elem = card.find("span", class_=re.compile(r"salary|remun|ctc"))
        if not salary_elem:
            salary_elem = card.find("div", class_=re.compile(r"salary|remun|ctc"))
        if salary_elem:
            salary_text = salary_elem.get_text(strip=True)

        # Parse INR salary
        raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "INR"
        if salary_text:
            salary_text = salary_text.replace(",", "").replace("₹", "").replace("Rs", "").replace("INR", "")
            # Extract numbers
            numbers = re.findall(r'\d+', salary_text)
            if len(numbers) >= 2:
                raw_salary_min = int(numbers[0])
                raw_salary_max = int(numbers[1])
            elif len(numbers) == 1:
                raw_salary_min = int(numbers[0])
                raw_salary_max = int(numbers[0])

        # Clean up title
        raw_title = raw_title.strip()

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
            raw_data={"scraped_from": "naukri"},
        )

    def _generate_id(self, url: str) -> str:
        """Generate a unique ID from URL."""
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:12]

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from Naukri job URL."""
        try:
            response = await self._get(job_url)
            return self._parse_job_details(response.text, job_url)
        except Exception as exc:
            logger.error(f"Failed to get Naukri job details: {exc}")
            return None

    def _parse_job_details(self, html: str, job_url: str) -> Optional[ScrapedJob]:
        """Parse detailed job info from Naukri job page."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_elem = soup.find("h1", class_=re.compile(r"title|job-title|heading"))
        if not title_elem:
            title_elem = soup.find("div", class_=re.compile(r"title|job-title|heading"))
        raw_title = title_elem.get_text(strip=True) if title_elem else ""

        # Company
        company_elem = soup.find("a", class_=re.compile(r"company|org"))
        if company_elem:
            raw_company = company_elem.get_text(strip=True)
        else:
            company_elem = soup.find("span", class_=re.compile(r"company|org"))
            raw_company = company_elem.get_text(strip=True) if company_elem else ""

        # Location
        location_elem = soup.find("span", class_=re.compile(r"location|city|loc"))
        raw_location = location_elem.get_text(strip=True) if location_elem else ""

        # Description
        desc_elem = soup.find("div", id="jobDescription")
        if not desc_elem:
            desc_elem = soup.find("div", class_=re.compile(r"description|summary|content|JD"))
        raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

        # Job ID in page
        job_id_match = re.search(r'jobId["\']?\s*[:=]\s*"?(\d+)', html)
        source_job_id = job_id_match.group(1) if job_id_match else self._generate_id(job_url)

        # Extract salary from details page
        raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "INR"
        salary_elem = soup.find("span", string=re.compile(r"Salary|CTC", re.I))
        if salary_elem:
            parent = salary_elem.parent
            if parent:
                salary_text = parent.get_text()
                salary_text = salary_text.replace(",", "").replace("₹", "").replace("Rs", "").replace("INR", "")
                numbers = re.findall(r'\d+', salary_text)
                if len(numbers) >= 2:
                    raw_salary_min = int(numbers[0])
                    raw_salary_max = int(numbers[1])
                elif len(numbers) == 1:
                    raw_salary_min = int(numbers[0])
                    raw_salary_max = int(numbers[0])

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
            raw_salary_min=raw_salary_min,
            raw_salary_max=raw_salary_max,
            raw_salary_currency=raw_salary_currency,
            raw_data={"scraped_from": "naukri_details"},
        )

    @staticmethod
    def get_supported_currencies() -> list[str]:
        """Return supported currencies for Naukri listings (Indian jobs)."""
        return ["INR", "USD", "EUR", "GBP"]