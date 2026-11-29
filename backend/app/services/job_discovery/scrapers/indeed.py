"""Indeed job scraper implementation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class IndeedScraper(BaseScraper):
    """Scraper for Indeed job postings."""

    source = JobSource.INDEED
    base_url = "https://www.indeed.com"
    rate_limit_per_minute = 10
    rate_limit_per_hour = 100

    # Indeed job search URL
    SEARCH_URL = "https://www.indeed.com/jobs"
    JOB_DETAIL_URL = "https://www.indeed.com/viewjob"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._client = None

    @property
    def client(self):
        """Get or create HTTP client with Indeed-specific headers."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                },
                follow_redirects=True,
            )
        return self._client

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
        """Search Indeed for jobs."""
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
                "start": (page - 1) * 10,  # Indeed uses 10 per page
            }

            if keywords:
                params["q"] = " ".join(keywords)
            if location:
                params["l"] = location
            if job_type:
                # Indeed job type filters
                type_map = {
                    JobType.FULL_TIME: "fulltime",
                    JobType.PART_TIME: "parttime",
                    JobType.CONTRACT: "contract",
                    JobType.INTERNSHIP: "internship",
                    JobType.TEMPORARY: "temporary",
                }
                if job_type in type_map:
                    params["jt"] = type_map[job_type]
            if remote_only:
                params["remotejob"] = "1"

            # Make request
            url = f"{self.SEARCH_URL}?{urlencode(params)}"
            response = await self._get(url)

            # Parse job listings
            soup = BeautifulSoup(response.text, "html.parser")
            # Indeed uses different selectors - try multiple patterns
            job_cards = soup.find_all("div", class_=re.compile(r"job_seen_beacon|result|slider_container"))

            for card in job_cards[:limit]:
                try:
                    job = self._parse_job_card(card)
                    if job:
                        result.scraped_jobs.append(job)
                        result.jobs_found += 1
                except Exception as exc:
                    logger.warning(f"Failed to parse Indeed job card: {exc}")
                    continue

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"Indeed search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_job_card(self, card) -> Optional[ScrapedJob]:
        """Parse a job card from Indeed search results."""
        try:
            # Extract job ID
            job_id = card.get("data-jk", "") or card.get("data-job-id", "")

            # Get job link
            link_elem = card.find("a", class_=re.compile(r"jcs-JobTitle|jobtitle"))
            if not link_elem:
                link_elem = card.find("a", id=re.compile(r"job_"))
            job_url = link_elem.get("href") if link_elem else ""
            if job_url and not job_url.startswith("http"):
                job_url = urljoin(self.base_url, job_url)

            # Extract title
            title_elem = card.find("h2", class_=re.compile(r"jobTitle|jobtitle"))
            if not title_elem:
                title_elem = card.find("span", id=re.compile(r"jobTitle"))
            raw_title = title_elem.get_text(strip=True) if title_elem else ""

            # Extract company
            company_elem = card.find("span", class_=re.compile(r"companyName|company"))
            if not company_elem:
                company_elem = card.find("a", class_=re.compile(r"company"))
            raw_company = company_elem.get_text(strip=True) if company_elem else ""

            # Extract location
            location_elem = card.find("div", class_=re.compile(r"companyLocation|location"))
            if not location_elem:
                location_elem = card.find("span", class_=re.compile(r"location"))
            raw_location = location_elem.get_text(strip=True) if location_elem else ""

            # Extract salary
            salary_elem = card.find("div", class_=re.compile(r"salary|compensation"))
            if not salary_elem:
                salary_elem = card.find("span", class_=re.compile(r"salary"))
            raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
            if salary_elem:
                salary_text = salary_elem.get_text(strip=True)
                raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)

            # Extract job type (often in metadata)
            job_type_elem = card.find("div", class_=re.compile(r"jobType|job-type"))
            raw_job_type = job_type_elem.get_text(strip=True) if job_type_elem else None

            # Posted date
            date_elem = card.find("span", class_=re.compile(r"date|age"))
            raw_posted_date = None
            if date_elem:
                date_text = date_elem.get_text(strip=True)
                raw_posted_date = self._parse_relative_date(date_text)

            if not raw_title or not raw_company:
                return None

            return ScrapedJob(
                source=self.source,
                source_job_id=job_id or f"unknown_{hash(job_url)}",
                source_url=job_url or f"{self.base_url}/viewjob?jk={job_id}",
                raw_title=raw_title,
                raw_company=raw_company,
                raw_location=raw_location,
                raw_posted_date=raw_posted_date,
                raw_salary_min=raw_salary_min,
                raw_salary_max=raw_salary_max,
                raw_salary_currency=raw_salary_currency,
                raw_job_type=raw_job_type,
                raw_data={
                    "job_id": job_id,
                    "job_url": job_url,
                },
            )

        except Exception as exc:
            logger.warning(f"Error parsing Indeed job card: {exc}")
            return None

    def _parse_relative_date(self, date_text: str) -> Optional[datetime]:
        """Parse relative date strings like '2 days ago', 'Just posted', etc."""
        from datetime import timedelta

        now = datetime.now(timezone.utc)
        date_text = date_text.lower().strip()

        if "just" in date_text or "today" in date_text:
            return now
        elif "yesterday" in date_text:
            return now - timedelta(days=1)
        else:
            # Try to extract number and unit
            match = re.search(r'(\d+)\s*(day|week|month|hour)s?', date_text)
            if match:
                num = int(match.group(1))
                unit = match.group(2)
                if unit == "day":
                    return now - timedelta(days=num)
                elif unit == "week":
                    return now - timedelta(weeks=num)
                elif unit == "month":
                    return now - timedelta(days=num * 30)
                elif unit == "hour":
                    return now - timedelta(hours=num)

        return None

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from Indeed job URL."""
        try:
            # Extract job key from URL
            jk_match = re.search(r'[?&]jk=([a-f0-9]+)', job_url)
            if not jk_match:
                # Try alternative format
                jk_match = re.search(r'/viewjob\?jk=([a-f0-9]+)', job_url)
            if not jk_match:
                logger.warning(f"Could not extract job key from URL: {job_url}")
                return None

            jk = jk_match.group(1)

            # Fetch job details
            detail_url = f"{self.JOB_DETAIL_URL}?jk={jk}"
            response = await self._get(detail_url)
            soup = BeautifulSoup(response.text, "html.parser")

            # Parse detailed job info
            title_elem = soup.find("h1", class_=re.compile(r"jobsearch-JobInfoHeader-title|jobtitle"))
            raw_title = title_elem.get_text(strip=True) if title_elem else ""

            company_elem = soup.find("div", class_=re.compile(r"jobsearch-CompanyInfoContainer|company"))
            if company_elem:
                company_link = company_elem.find("a")
                raw_company = company_link.get_text(strip=True) if company_link else company_elem.get_text(strip=True)
            else:
                raw_company = ""

            # Location
            location_elem = soup.find("div", class_=re.compile(r"jobsearch-JobInfoHeader-subtitle|location"))
            raw_location = location_elem.get_text(strip=True) if location_elem else ""

            # Description
            desc_elem = soup.find("div", id="jobDescriptionText")
            if not desc_elem:
                desc_elem = soup.find("div", class_=re.compile(r"jobsearch-jobDescriptionText|description"))
            raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

            # Job metadata (type, level, etc.)
            meta_items = soup.find_all("div", class_=re.compile(r"jobsearch-JobMetadataHeader-item|metadata"))
            raw_job_type = None
            raw_job_level = None

            for item in meta_items:
                text = item.get_text(strip=True).lower()
                if any(t in text for t in ["full-time", "part-time", "contract", "internship", "temporary"]):
                    raw_job_type = item.get_text(strip=True)
                elif any(t in text for t in ["entry", "junior", "mid", "senior", "lead", "director"]):
                    raw_job_level = item.get_text(strip=True)

            # Salary
            salary_elem = soup.find("div", class_=re.compile(r"jobsearch-SalaryInfo|salary"))
            raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
            if salary_elem:
                salary_text = salary_elem.get_text(strip=True)
                raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)

            # Posted date
            date_elem = soup.find("span", class_=re.compile(r"jobsearch-JobMetadataHeader-date|date"))
            raw_posted_date = None
            if date_elem:
                date_text = date_elem.get_text(strip=True)
                raw_posted_date = self._parse_relative_date(date_text)

            # Normalize job type and level
            job_type = self._normalize_job_type(raw_job_type)
            job_level = self._normalize_job_level(raw_job_level)

            return ScrapedJob(
                source=self.source,
                source_job_id=jk,
                source_url=job_url,
                raw_title=raw_title,
                raw_company=raw_company,
                raw_location=raw_location,
                raw_description=raw_description,
                raw_job_type=raw_job_type,
                raw_job_level=raw_job_level,
                raw_posted_date=raw_posted_date,
                raw_salary_min=raw_salary_min,
                raw_salary_max=raw_salary_max,
                raw_salary_currency=raw_salary_currency,
                raw_data={
                    "job_key": jk,
                    "detail_url": detail_url,
                },
            )

        except Exception as exc:
            logger.error(f"Failed to get job details from {job_url}: {exc}")
            return None