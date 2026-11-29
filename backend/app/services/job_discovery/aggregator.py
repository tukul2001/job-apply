"""Job aggregation service for multi-source job discovery."""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session, joinedload

from app.models.job_discovery import (
    DiscoveredJob,
    NormalizedJob,
    JobSource,
    JobType,
    JobLevel,
    JobStatus,
    ScrapingJob,
)
from app.services.job_discovery.normalizer import JobNormalizer
from app.services.job_discovery.scrapers.linkedin import LinkedInScraper
from app.services.job_discovery.scrapers.indeed import IndeedScraper
from app.services.job_discovery.scrapers.glassdoor import GlassdoorScraper
from app.services.job_discovery.scrapers.ziprecruiter import ZipRecruiterScraper
from app.services.job_discovery.scrapers.wellfound import WellfoundScraper
from app.services.job_discovery.scrapers.naukri import NaukriScraper
from app.services.job_discovery.scrapers.company_careers import CompanyCareersScraper

logger = logging.getLogger(__name__)


class JobAggregator:
    """Aggregates jobs from multiple sources and manages scraping jobs."""

    def __init__(self, db: Session):
        self.db = db
        self._scrapers: Dict[JobSource, Any] = {}
        # Cache for discovered job dedupe keys to avoid DB round-trips during batch processing
        self._dedupe_cache: Set[tuple[str, str]] = set()

    def get_scraper(self, source: JobSource) -> Any:
        """Get or create scraper for a source."""
        if source not in self._scrapers:
            if source == JobSource.LINKEDIN:
                self._scrapers[source] = LinkedInScraper()
            elif source == JobSource.INDEED:
                self._scrapers[source] = IndeedScraper()
            elif source == JobSource.GLASSDOOR:
                self._scrapers[source] = GlassdoorScraper()
            elif source == JobSource.ZIPRECRUITER:
                self._scrapers[source] = ZipRecruiterScraper()
            elif source == JobSource.WELLFOUND:
                self._scrapers[source] = WellfoundScraper()
            elif source == JobSource.NAUKRI:
                self._scrapers[source] = NaukriScraper()
            elif source == JobSource.COMPANY_CAREERS:
                # CompanyCareersScraper needs company-specific config
                pass
            else:
                raise ValueError(f"No scraper available for source: {source}")
        return self._scrapers[source]

    async def run_scraping_job(
        self,
        source: JobSource,
        search_params: Dict[str, Any],
        company_name: Optional[str] = None,
        career_url: Optional[str] = None,
    ) -> ScrapingResult:
        """Run a scraping job for a specific source."""
        # Create scraping job record
        scraping_job = ScrapingJob(
            source=source,
            search_params=search_params,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(scraping_job)
        self.db.commit()
        self.db.refresh(scraping_job)

        try:
            # Get appropriate scraper
            if source == JobSource.COMPANY_CAREERS:
                if not company_name or not career_url:
                    raise ValueError("Company name and career URL required for company careers source")
                scraper = CompanyCareersScraper(company_name=company_name, career_url=career_url)
            else:
                scraper = self.get_scraper(source)
            if scraper is None:
                raise ValueError(f"Scraper not available for source: {source}")

            # Run search
            result = await scraper.search(
                keywords=search_params.get("keywords"),
                location=search_params.get("location"),
                job_type=search_params.get("job_type"),
                job_level=search_params.get("job_level"),
                remote_only=search_params.get("remote_only", False),
                page=search_params.get("page", 1),
                limit=search_params.get("limit", 50),
            )

            # Store discovered jobs with dedupe
            new_jobs = 0
            for scraped_job in result.scraped_jobs:
                dedupe_key = (scraped_job.source, scraped_job.source_job_id)
                if dedupe_key in self._dedupe_cache:
                    # Already seen, skip DB insert but count
                    continue

                self._dedupe_cache.add(dedupe_key)

                discovered = DiscoveredJob(
                    source=scraped_job.source,
                    source_job_id=scraped_job.source_job_id,
                    source_url=str(scraped_job.source_url),
                    raw_title=scraped_job.raw_title,
                    raw_company=scraped_job.raw_company,
                    raw_location=scraped_job.raw_location,
                    raw_description=scraped_job.raw_description,
                    raw_requirements=scraped_job.raw_requirements,
                    raw_salary_min=scraped_job.raw_salary_min,
                    raw_salary_max=scraped_job.raw_salary_max,
                    raw_salary_currency=scraped_job.raw_salary_currency,
                    raw_job_type=scraped_job.raw_job_type,
                    raw_job_level=scraped_job.raw_job_level,
                    raw_posted_date=scraped_job.raw_posted_date,
                    raw_expires_date=scraped_job.raw_expires_date,
                    raw_data=scraped_job.raw_data,
                )
                self.db.add(discovered)
                new_jobs += 1

            # Update scraping job
            scraping_job.status = result.status
            scraping_job.jobs_found = result.jobs_found
            scraping_job.jobs_new = max(result.jobs_new, new_jobs)  # Use actual new count
            scraping_job.jobs_updated = result.jobs_updated
            scraping_job.error_message = result.error_message
            scraping_job.completed_at = datetime.now(timezone.utc)
            self.db.commit()

            await scraper.close()
            return result

        except Exception as exc:
            logger.error(f"Scraping job failed: {exc}")
            scraping_job.status = "failed"
            scraping_job.error_message = str(exc)
            scraping_job.completed_at = datetime.now(timezone.utc)
            self.db.commit()
            raise

    async def scrape_multiple_sources(
        self,
        sources: List[JobSource],
        search_params: Dict[str, Any],
        company_configs: Optional[Dict[JobSource, Dict[str, str]]] = None,
    ) -> Dict[JobSource, ScrapingResult]:
        """Scrape multiple sources in parallel."""
        async def scrape_source(source: JobSource) -> tuple[JobSource, ScrapingResult]:
            if source == JobSource.COMPANY_CAREERS and company_configs:
                config = company_configs.get(source, {})
                result = await self.run_scraping_job(
                    source,
                    search_params,
                    company_name=config.get("company_name"),
                    career_url=config.get("career_url"),
                )
            else:
                result = await self.run_scraping_job(source, search_params)
            return source, result

        tasks = [scrape_source(source) for source in sources]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        output = {}
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Scraping failed: {result}")
            else:
                source, scraping_result = result
                output[source] = scraping_result

        return output

    def get_scraping_history(
        self,
        source: Optional[JobSource] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ScrapingJob]:
        """Get scraping job history."""
        query = self.db.query(ScrapingJob)
        if source:
            query = query.filter(ScrapingJob.source == source)
        return query.order_by(ScrapingJob.created_at.desc()).offset(offset).limit(limit).all()

    def normalize_and_deduplicate(
        self,
        discovered_jobs: List[DiscoveredJob],
        existing_normalized_cache: Dict[tuple[str, str], NormalizedJob] | None = None,
    ) -> Dict[str, NormalizedJob]:
        """Normalize and deduplicate a list of discovered jobs.

        Uses a cache of existing normalized jobs keyed by (source, source_job_id)
        to avoid redundant DB queries. Returns a mapping of discovered job id -> normalized job.
        """
        normalizer = JobNormalizer(self.db)

        # Build existing dedupe map if not provided
        if existing_normalized_cache is None:
            # Query all existing discovered jobs that are normalized
            discovered_with_source = self.db.query(DiscoveredJob).filter(
                DiscoveredJob.normalized == True
            ).all()
            existing_normalized_cache = {}
            for dj in discovered_with_source:
                if dj.normalized_job_id:
                    existing_normalized_cache[(dj.source, dj.source_job_id)] = dj.normalized_job
                    # Also cache all duplicates
                    dup = dj
                    while dup:
                        existing_normalized_cache[(dup.source, dup.source_job_id)] = dj.normalized_job
                        dup = getattr(dup, 'duplicates', None)  # type: ignore

        results: Dict[str, NormalizedJob] = {}
        seen_dedupe_keys: set[tuple[str, str]] = set()

        for dj in discovered_jobs:
            dedupe_key = (dj.source, dj.source_job_id)
            if dedupe_key in seen_dedupe_keys:
                # Already processed this exact source+id combo in this batch
                continue
            seen_dedupe_keys.add(dedupe_key)

            # Check if already exists in DB or cache
            existing = existing_normalized_cache.get(dedupe_key)
            if existing is None:
                existing = normalizer.find_duplicate(dj)
                if existing is None:
                    # Create new normalized job
                    normalized = normalizer.normalize_job(dj)
                    self.db.add(normalized)
                    self.db.flush()
                    dj.normalized = True
                    dj.normalized_job_id = normalized.id
                    dj.processed_at = datetime.now(timezone.utc)
                    existing_normalized_cache[dedupe_key] = normalized
                    existing = normalized
                else:
                    existing_normalized_cache[dedupe_key] = existing

            dj.normalized = True
            dj.normalized_job_id = existing.id
            dj.processed_at = datetime.now(timezone.utc)
            results[dj.id] = existing

        self.db.commit()
        return results