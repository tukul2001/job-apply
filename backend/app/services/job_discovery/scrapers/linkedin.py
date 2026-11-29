"""LinkedIn job scraper implementation."""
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


class LinkedInScraper(BaseScraper):
    """Scraper for LinkedIn job postings."""

    source = JobSource.LINKEDIN
    base_url = "https://www.linkedin.com"
    rate_limit_per_minute = 5
    rate_limit_per_hour = 50

    # LinkedIn job search URL patterns
    SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    JOB_DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # LinkedIn requires specific headers
        self._client = None

    @property
    def client(self):
        """Get or create HTTP client with LinkedIn-specific headers."""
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
        """Search LinkedIn for jobs."""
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
                "start": (page - 1) * 25,  # LinkedIn uses 25 per page
            }

            if keywords:
                params["keywords"] = " ".join(keywords)
            if location:
                params["location"] = location
            if job_type:
                # LinkedIn job type codes
                type_map = {
                    JobType.FULL_TIME: "F",
                    JobType.PART_TIME: "P",
                    JobType.CONTRACT: "C",
                    JobType.INTERNSHIP: "I",
                    JobType.TEMPORARY: "T",
                    JobType.VOLUNTEER: "V",
                }
                if job_type in type_map:
                    params["f_JT"] = type_map[job_type]
            if remote_only:
                params["f_WT"] = "2"  # Remote
            if job_level:
                # LinkedIn experience level codes
                level_map = {
                    JobLevel.ENTRY: "1",
                    JobLevel.JUNIOR: "2",
                    JobLevel.MID: "3",
                    JobLevel.SENIOR: "4",
                    JobLevel.LEAD: "5",
                    JobLevel.DIRECTOR: "6",
                }
                if job_level in level_map:
                    params["f_E"] = level_map[job_level]

            # Make request
            url = f"{self.SEARCH_URL}?{urlencode(params)}"
            response = await self._get(url)

            # Parse job listings
            soup = BeautifulSoup(response.text, "html.parser")
            job_cards = soup.find_all("div", class_="base-card")

            for card in job_cards[:limit]:
                try:
                    job = self._parse_job_card(card)
                    if job:
                        result.scraped_jobs.append(job)
                        result.jobs_found += 1
                except Exception as exc:
                    logger.warning(f"Failed to parse job card: {exc}")
                    continue

            result.status = "completed"
            result.completed_at = datetime.now(timezone.utc)

        except Exception as exc:
            logger.error(f"LinkedIn search failed: {exc}")
            result.status = "failed"
            result.error_message = str(exc)
            result.completed_at = datetime.now(timezone.utc)

        return result

    def _parse_job_card(self, card) -> Optional[ScrapedJob]:
        """Parse a job card from LinkedIn search results."""
        try:
            # Extract job ID from data-entity-urn or link
            entity_urn = card.get("data-entity-urn", "")
            job_id_match = re.search(r'jobPosting:(\d+)', entity_urn)
            source_job_id = job_id_match.group(1) if job_id_match else ""

            # Get job link
            link_elem = card.find("a", class_="base-card__full-link")
            job_url = link_elem.get("href") if link_elem else ""
            if job_url and not job_url.startswith("http"):
                job_url = urljoin(self.base_url, job_url)

            # Extract title
            title_elem = card.find("h3", class_="base-search-card__title")
            raw_title = title_elem.get_text(strip=True) if title_elem else ""

            # Extract company
            company_elem = card.find("h4", class_="base-search-card__subtitle")
            raw_company = company_elem.get_text(strip=True) if company_elem else ""

            # Extract location
            location_elem = card.find("span", class_="job-search-card__location")
            raw_location = location_elem.get_text(strip=True) if location_elem else ""

            # Extract posted date
            date_elem = card.find("time", class_="job-search-card__listdate")
            raw_posted_date = None
            if date_elem and date_elem.get("datetime"):
                try:
                    raw_posted_date = datetime.fromisoformat(date_elem["datetime"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            # Extract salary if available
            salary_elem = card.find("span", class_="job-search-card__salary-info")
            raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
            if salary_elem:
                salary_text = salary_elem.get_text(strip=True)
                raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)

            if not raw_title or not raw_company:
                return None

            # Use job ID from URL if not found in entity_urn
            if not source_job_id and job_url:
                url_match = re.search(r'/jobs/view/(\d+)', job_url)
                if url_match:
                    source_job_id = url_match.group(1)

            return ScrapedJob(
                source=self.source,
                source_job_id=source_job_id or f"unknown_{hash(job_url)}",
                source_url=job_url or f"{self.base_url}/jobs/view/{source_job_id}",
                raw_title=raw_title,
                raw_company=raw_company,
                raw_location=raw_location,
                raw_posted_date=raw_posted_date,
                raw_salary_min=raw_salary_min,
                raw_salary_max=raw_salary_max,
                raw_salary_currency=raw_salary_currency,
                raw_data={
                    "entity_urn": entity_urn,
                    "job_url": job_url,
                },
            )

        except Exception as exc:
            logger.warning(f"Error parsing job card: {exc}")
            return None

    async def get_job_details(self, job_url: str) -> Optional[ScrapedJob]:
        """Fetch detailed job information from LinkedIn job URL."""
        try:
            # Extract job ID from URL
            job_id_match = re.search(r'/jobs/view/(\d+)', job_url)
            if not job_id_match:
                # Try alternative URL format
                job_id_match = re.search(r'jobPosting:(\d+)', job_url)
            if not job_id_match:
                logger.warning(f"Could not extract job ID from URL: {job_url}")
                return None

            job_id = job_id_match.group(1)

            # Fetch job details
            detail_url = f"{self.JOB_DETAIL_URL}/{job_id}"
            response = await self._get(detail_url)
            soup = BeautifulSoup(response.text, "html.parser")

            # Parse detailed job info
            title_elem = soup.find("h1", class_="top-card-layout__title")
            raw_title = title_elem.get_text(strip=True) if title_elem else ""

            company_elem = soup.find("a", class_="topcard__org-name-link")
            if not company_elem:
                company_elem = soup.find("span", class_="topcard__flavor")
            raw_company = company_elem.get_text(strip=True) if company_elem else ""

            # Location
            location_elem = soup.find("span", class_="topcard__flavor--bullet")
            raw_location = location_elem.get_text(strip=True) if location_elem else ""

            # Description
            desc_elem = soup.find("div", class_="show-more-less-html__markup")
            if not desc_elem:
                desc_elem = soup.find("div", class_="description__text")
            raw_description = desc_elem.get_text(strip=True) if desc_elem else ""

            # Job criteria (type, level, etc.)
            criteria_items = soup.find_all("li", class_="description__job-criteria-item")
            raw_job_type = None
            raw_job_level = None

            for item in criteria_items:
                label_elem = item.find("h3", class_="description__job-criteria-subheader")
                value_elem = item.find("span", class_="description__job-criteria-text")
                if label_elem and value_elem:
                    label = label_elem.get_text(strip=True).lower()
                    value = value_elem.get_text(strip=True)
                    if "employment type" in label or "job type" in label:
                        raw_job_type = value
                    elif "seniority level" in label or "experience level" in label:
                        raw_job_level = value

            # Posted date
            date_elem = soup.find("time", class_="posted-time-ago__text")
            raw_posted_date = None
            if date_elem and date_elem.get("datetime"):
                try:
                    raw_posted_date = datetime.fromisoformat(date_elem["datetime"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            # Salary (rarely shown on LinkedIn)
            salary_elem = soup.find("div", class_="salary")
            raw_salary_min, raw_salary_max, raw_salary_currency = None, None, "USD"
            if salary_elem:
                salary_text = salary_elem.get_text(strip=True)
                raw_salary_min, raw_salary_max, raw_salary_currency = self._parse_salary(salary_text)

            # Normalize job type and level
            job_type = self._normalize_job_type(raw_job_type)
            job_level = self._normalize_job_level(raw_job_level)

            return ScrapedJob(
                source=self.source,
                source_job_id=job_id,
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
                    "job_id": job_id,
                    "detail_url": detail_url,
                },
            )

        except Exception as exc:
            logger.error(f"Failed to get job details from {job_url}: {exc}")
            return None