"""Company careers page scraper implementation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.models.job_discovery import JobSource, JobType, JobLevel
from app.services.job_discovery.scrapers.base import BaseScraper, ScrapedJob, ScrapingResult

logger = logging.getLogger(__name__)


class CompanyCareersScraper(BaseScraper):
    """Scraper for company career pages (generic implementation)."""

    source = JobSource.COMPANY_CAREERS
    base_url = ""  # Set per company
    rate_limit_per_minute = 20
    rate_limit_per_hour = 200

    # Common career page patterns
    CAREER_PATHS = [
        "/careers",
        "/jobs",
        "/join-us",
        "/work-with-us",
        "/careers/jobs",
        "/jobs/search",
        "/en/careers",
        "/en/jobs",
    ]

    # Common ATS platforms and their patterns
    ATS_PATTERNS = {
        "greenhouse": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/jobs/\d+",
            "title_selector": "h1.app-title, h1#job-title",
            "company_selector": ".company-name, .app-company",
            "location_selector": ".location, .job-location",
            "description_selector": "#job-description, .job-description",
        },
        "lever": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/jobs/[a-f0-9-]+",
            "title_selector": "h2.posting-headline, h1.posting-title",
            "company_selector": ".posting-company, .company-name",
            "location_selector": ".posting-categories .location, .location",
            "description_selector": ".posting-description, .description",
        },
        "workday": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/job/\d+",
            "title_selector": "h1[data-automation-id='jobPostingHeader'], .job-title",
            "company_selector": "[data-automation-id='companyName']",
            "location_selector": "[data-automation-id='locations']",
            "description_selector": "[data-automation-id='jobDescription']",
        },
        "ashby": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/jobs/[a-f0-9-]+",
            "title_selector": "h1.job-title, h1[data-testid='job-title']",
            "company_selector": ".company-name",
            "location_selector": ".job-location, [data-testid='job-location']",
            "description_selector": ".job-description, [data-testid='job-description']",
        },
        "bamboohr": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/jobs/view\.php\?id=\d+",
            "title_selector": "h1#job-title, .job-title",
            "company_selector": ".company-name",
            "location_selector": ".job-location",
            "description_selector": ".job-description",
        },
        "smartrecruiters": {
            "list_url_pattern": "/careers",
            "job_url_pattern": r"/jobs/\d+",
            "title_selector": "h1.job-title, .job-title",
            "company_selector": ".company-name",
            "location_selector": ".job-location",
            "description_selector": ".job-description",
        },
    }

    def __init__(self, company_name: str, career_url: str, *args, **kwargs):
        """Initialize scraper for a specific company."""
        super().__init__(*args, **kwargs)
        self.company_name = company_name
        self.career_url = career_url.rstrip("/")
        self.base_url = self.career_url
        self._ats_type = None
        self._client = None

    @property
    def client(self):
        """Get or create HTTP client."""
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.request_timeout),
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Connection": "keep-alive",
                },
                follow_redirects=True,
            )
        return self._client

    def _detect_ats(self, html: str, url: str) -> Optional[str]:
        """Detect which ATS platform the career page uses."""
        html_lower = html.lower()
        url_lower = url.lower()

        # Check for known ATS indicators
        for ats, patterns in self.ATS_PATTERNS.items():
            # Check URL patterns
            if ats in url_lower:
                return ats

            # Check HTML for ATS-specific markers
            if ats == "greenhouse" and ("greenhouse.io" in html_lower or "greenhouse" in html_lower):
                return ats
            elif ats == "lever" and ("lever.co" in html_lower or "lever" in html_lower):
                return ats
            elif ats == "workday" and ("workday" in html_lower or "myworkdayjobs" in url_lower):
                return ats
            elif ats == "ashby" and ("ashbyhq" in html_lower or "ashby" in html_lower):
                return ats
            elif ats == "bamboohr" and ("bamboohr" in html_lower):
                return ats
            elif ats == "smartrecruiters" and ("smartrecruiters" in html_lower):
                return ats

        return None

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
        """Search company career page for jobs."""
        result = ScrapingResult(
            source=self.source,
            search_params={
                "company_name": self.company_name,
                "career_url": self.career_url,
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
            # First, fetch the main careers page to detect ATS
            response = await self._get(self.career_url)
            html = response.text

            # Detect ATS if not already detected
            if not self._ats_type:
                self._ats_type = self._detect_ats(html, self.career_url)
                logger.info(f"Detected ATS for {self.company_name}: {self._ats_type}")

            # Parse job listings based on ATS or generic approach
            if self._ats_type and self._ats_type in self.ATS_PATTERNS:
                jobs = await self._parse_ats_jobs(html, keywords, location, limit)
            else:
                jobs = await self._parse_generic_jobs(html, keywords, location, limit)

            for job in jobs:
                result.scraped_jobs.append(job)
                result.jobs_found += 1

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"Company careers search failed for {self.company_name}: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    async def _parse_ats_jobs(
        self,
        html: str,
        keywords: Optional[List[str]],
        location: Optional[str],
        limit: int,
    ) -> List[ScrapedJob]:
        """Parse jobs from known ATS platform."""
        jobs = []
        ats_config = self.ATS_PATTERNS[self._ats_type]

        soup = BeautifulSoup(html, "html.parser")

        # Find job links
        job_links = soup.find_all("a", href=re.compile(ats_config["job_url_pattern"]))

        for link in job_links[:limit]:
            try:
                job_url = link.get("href")
                if not job_url:
                    continue

                if not job_url.startswith("http"):
                    job_url = urljoin(self.career_url, job_url)

                # Fetch job detail page
                detail_response = await self._get(job_url)
                detail_soup = BeautifulSoup(detail_response.text, "html.parser")

                # Parse using ATS-specific selectors
                job = self._parse_ats_job_detail(detail_soup, job_url, ats_config)
                if job:
                    # Filter by keywords if provided
                    if keywords:
                        job_text = (job.raw_title + " " + (job.raw_description or "")).lower()
                        if not any(kw.lower() in job_text for kw in keywords):
                            continue

                    # Filter by location if provided
                    if location and job.raw_location:
                        if location.lower() not in job.raw_location.lower():
                            continue

                    jobs.append(job)

            except Exception as exc:
                logger.warning(f"Failed to parse ATS job: {exc}")
                continue

        return jobs

    def _parse_ats_job_detail(
        self,
        soup: BeautifulSoup,
        job_url: str,
        ats_config: Dict[str, Any],
    ) -> Optional[ScrapedJob]:
        """Parse job detail page using ATS-specific selectors."""
        try:
            # Extract title
            title_elem = soup.select_one(ats_config["title_selector"])
            raw_title = title_elem.get_text(strip=True) if title_elem else ""

            # Extract company
            company_elem = soup.select_one(ats_config["company_selector"])
            raw_company = company_elem.get_text(strip=True) if company_elem else self.company_name

            # Extract location
            location_elem = soup.select_one(ats_config["location_selector"])
            raw_location = location_elem.get_text(strip=True) if location_elem else ""

            # Extract description
            desc_elem = soup.select_one(ats_config["description_selector"])
            raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

            # Extract job ID from URL
            job_id_match = re.search(r'[/=](\d+|[a-f0-9-]{8,})', job_url)
            source_job_id = job_id_match.group(1) if job_id_match else ""

            if not raw_title:
                return None

            return ScrapedJob(
                source=self.source,
                source_job_id=source_job_id or f"unknown_{hash(job_url)}",
                source_url=job_url,
                raw_title=raw_title,
                raw_company=raw_company,
                raw_location=raw_location,
                raw_description=raw_description,
                raw_data={
                    "ats_type": self._ats_type,
                    "company_name": self.company_name,
                },
            )

        except Exception as exc:
            logger.warning(f"Error parsing ATS job detail: {exc}")
            return None

    async def _parse_generic_jobs(
        self,
        html: str,
        keywords: Optional[List[str]],
        location: Optional[str],
        limit: int,
    ) -> List[ScrapedJob]:
        """Parse jobs from generic career page (heuristic-based)."""
        jobs = []
        soup = BeautifulSoup(html, "html.parser")

        # Try common job listing patterns
        job_selectors = [
            "a[href*='/job']",
            "a[href*='/career']",
            "a[href*='/position']",
            ".job-listing a",
            ".career-listing a",
            ".position a",
            "[class*='job'] a",
            "[class*='career'] a",
        ]

        job_links = []
        for selector in job_selectors:
            links = soup.select(selector)
            if links:
                job_links = links
                break

        # If no links found, try all links that look like job postings
        if not job_links:
            all_links = soup.find_all("a", href=True)
            job_links = [
                link for link in all_links
                if any(pattern in link["href"].lower() for pattern in ["/job", "/career", "/position", "/opening"])
            ]

        for link in job_links[:limit]:
            try:
                job_url = link.get("href")
                if not job_url:
                    continue

                if not job_url.startswith("http"):
                    job_url = urljoin(self.career_url, job_url)

                # Fetch job detail page
                detail_response = await self._get(job_url)
                detail_soup = BeautifulSoup(detail_response.text, "html.parser")

                # Parse using generic heuristics
                job = self._parse_generic_job_detail(detail_soup, job_url)
                if job:
                    # Filter by keywords if provided
                    if keywords:
                        job_text = (job.raw_title + " " + (job.raw_description or "")).lower()
                        if not any(kw.lower() in job_text for kw in keywords):
                            continue

                    # Filter by location if provided
                    if location and job.raw_location:
                        if location.lower() not in job.raw_location.lower():
                            continue

                    jobs.append(job)

            except Exception as exc:
                logger.warning(f"Failed to parse generic job: {exc}")
                continue

        return jobs

    def _parse_generic_job_detail(
        self,
        soup: BeautifulSoup,
        job_url: str,
    ) -> Optional[ScrapedJob]:
        """Parse job detail page using generic heuristics."""
        try:
            # Try multiple title selectors
            title_selectors = [
                "h1.job-title", "h1.title", "h1.posting-title",
                ".job-title", ".position-title", "[class*='job-title']",
                "h1", "h2"
            ]
            raw_title = ""
            for selector in title_selectors:
                elem = soup.select_one(selector)
                if elem:
                    raw_title = elem.get_text(strip=True)
                    if len(raw_title) > 5:  # Reasonable title length
                        break

            # Company name (usually known)
            raw_company = self.company_name

            # Location
            location_selectors = [
                ".job-location", ".location", "[class*='location']",
                ".job-meta .location", "[data-location]"
            ]
            raw_location = ""
            for selector in location_selectors:
                elem = soup.select_one(selector)
                if elem:
                    raw_location = elem.get_text(strip=True)
                    break

            # Description
            desc_selectors = [
                ".job-description", ".description", "[class*='description']",
                ".job-details", "#job-description", "article"
            ]
            raw_description = ""
            for selector in desc_selectors:
                elem = soup.select_one(selector)
                if elem:
                    raw_description = elem.get_text(strip=True)
                    if len(raw_description) > 50:  # Reasonable description length
                        break

            # Salary
            salary_selectors = [
                ".salary", ".compensation", "[class*='salary']",
                "[data-salary]"
            ]
            raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
            for selector in salary_selectors:
                elem = soup.select_one(selector)
                if elem:
                    salary_text = elem.get_text(strip=True)
                    raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)
                    break

            # Job type
            type_selectors = [
                ".job-type", "[class*='job-type']", "[class*='employment-type']"
            ]
            raw_job_type = None
            for selector in type_selectors:
                elem = soup.select_one(selector)
                if elem:
                    raw_job_type = elem.get_text(strip=True)
                    break

            # Posted date
            date_selectors = [
                ".posted-date", "[class*='posted']", "[class*='date']",
                "time[datetime]"
            ]
            raw_posted_date = None
            for selector in date_selectors:
                elem = soup.select_one(selector)
                if elem:
                    if elem.get("datetime"):
                        try:
                            raw_posted_date = datetime.fromisoformat(elem["datetime"].replace("Z", "+00:00"))
                        except ValueError:
                            pass
                    else:
                        raw_posted_date = self._parse_relative_date(elem.get_text(strip=True))
                    break

            # Extract job ID from URL
            job_id_match = re.search(r'[/=](\d+|[a-f0-9-]{8,})', job_url)
            source_job_id = job_id_match.group(1) if job_id_match else ""

            if not raw_title:
                return None

            return ScrapedJob(
                source=self.source,
                source_job_id=source_job_id or f"unknown_{hash(job_url)}",
                source_url=job_url,
                raw_title=raw_title,
                raw_company=raw_company,
                raw_location=raw_location,
                raw_description=raw_description,
                raw_job_type=raw_job_type,
                raw_posted_date=raw_posted_date,
                raw_salary_min=raw_salary_min,
                raw_salary_max=raw_salary_max,
                raw_salary_currency=raw_salary_currency,
                raw_data={
                    "company_name": self.company_name,
                    "ats_type": "generic",
                },
            )

        except Exception as exc:
            logger.warning(f"Error parsing generic job detail: {exc}")
            return None

    def _parse_relative_date(self, date_text: str) -> Optional[datetime]:
        """Parse relative date strings."""
        from datetime import timedelta

        now = datetime.now(timezone.utc)
        date_text = date_text.lower().strip()

        if "just" in date_text or "today" in date_text:
            return now
        elif "yesterday" in date_text:
            return now - timedelta(days=1)
        else:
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
        """Fetch detailed job information from company career page."""
        try:
            response = await self._get(job_url)
            soup = BeautifulSoup(response.text, "html.parser")

            if self._ats_type and self._ats_type in self.ATS_PATTERNS:
                return self._parse_ats_job_detail(soup, job_url, self.ATS_PATTERNS[self._ats_type])
            else:
                return self._parse_generic_job_detail(soup, job_url)

        except Exception as exc:
            logger.error(f"Failed to get job details from {job_url}: {exc}")
            return None