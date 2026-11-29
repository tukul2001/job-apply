"""Background sync service for job discovery integrations."""
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.integrations import JobProvider, JobSyncLog
from app.models.job_discovery import DiscoveredJob, NormalizedJob, JobSource, JobType, JobLevel, JobStatus
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData
from app.services.integrations.provider_factory import ProviderFactory
from app.services.job_discovery.normalizer import JobNormalizer

logger = logging.getLogger(__name__)


class SyncService:
    """Service for synchronizing jobs from external providers."""

    def __init__(
        self,
        db: Session,
        provider_factory: Optional[ProviderFactory] = None
    ):
        self.db = db
        self.provider_factory = provider_factory or ProviderFactory()
        self.max_retries = 3
        self.base_retry_delay = 1.0  # seconds
        self.normalizer = JobNormalizer(db)

    def sync_provider(
        self,
        provider_id: int,
        search_params: Optional[Dict[str, Any]] = None,
        credentials: Optional[Dict[str, str]] = None
    ) -> JobSyncLog:
        """Sync jobs from a specific provider.

        Args:
            provider_id: The provider's database ID
            search_params: Search parameters (keywords, location, etc.)
            credentials: Provider credentials (api_key, etc.)

        Returns:
            JobSyncLog recording the sync operation
        """
        search_params = search_params or {}
        credentials = credentials or {}

        # Fetch provider configuration
        provider = self.db.query(JobProvider).filter(JobProvider.id == provider_id).first()
        if not provider:
            raise ValueError(f"Provider {provider_id} not found")

        if not provider.enabled:
            return self._create_sync_log(provider, status="skipped", error_message="Provider is disabled")

        # Create sync log entry
        sync_log = JobSyncLog(
            provider_id=provider_id,
            status="running",
            started_at=datetime.now(timezone.utc),
            search_params=search_params
        )
        self.db.add(sync_log)
        self.db.commit()
        self.db.refresh(sync_log)

        try:
            # Get the API key from credentials
            api_key = credentials.get("api_key", "")
            if not api_key:
                raise ValueError("API key not provided")

            # Create provider config
            config = ProviderConfig(
                api_key=api_key,
                base_url=provider.base_url or "",
                rate_limit_per_minute=provider.rate_limit_per_minute,
                rate_limit_per_hour=provider.rate_limit_per_hour,
                config=provider.config or {}
            )

            # Create provider adapter
            adapter = self.provider_factory.create(provider.source_type, config)

            # Extract search parameters
            keywords = search_params.get("keywords", [])
            location = search_params.get("location")
            job_type = search_params.get("job_type")
            job_level = search_params.get("job_level")
            remote_only = search_params.get("remote_only", False)
            page = search_params.get("page", 1)
            limit = search_params.get("limit", 50)

            # Perform search with retry logic
            all_jobs = []
            retry_count = 0

            while retry_count < self.max_retries:
                try:
                    jobs = self._fetch_with_retry(
                        adapter,
                        keywords, location, job_type, job_level, remote_only, page, limit
                    )
                    all_jobs = jobs
                    break
                except Exception as e:
                    retry_count += 1
                    if retry_count >= self.max_retries:
                        raise
                    delay = self.base_retry_delay * (2 ** retry_count)
                    logger.warning(f"Retry {retry_count}/{self.max_retries} after error: {e}")
                    time.sleep(delay)

            # Process and deduplicate jobs
            created, merged, skipped, deduplicated = self._process_jobs(all_jobs, provider.source_type)

            # Update sync log
            sync_log.status = "completed"
            sync_log.jobs_found = len(all_jobs)
            sync_log.jobs_new = len(created)
            sync_log.jobs_updated = len(merged)
            sync_log.jobs_skipped = len(skipped)
            sync_log.jobs_deduplicated = deduplicated
            sync_log.completed_at = datetime.now(timezone.utc)
            # Calculate duration
            started = sync_log.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            sync_log.sync_duration_ms = int((sync_log.completed_at - started).total_seconds() * 1000)

            self.db.commit()
            logger.info(f"Sync completed: {len(all_jobs)} jobs found, {len(created)} new, {len(merged)} updated")

            return sync_log

        except Exception as e:
            sync_log.status = "failed"
            sync_log.error_message = str(e)
            sync_log.completed_at = datetime.now(timezone.utc)
            # Calculate duration only if started_at was set
            if sync_log.started_at:
                # Handle both timezone-aware and naive datetimes
                started = sync_log.started_at
                completed = sync_log.completed_at
                # If started is naive, make it aware
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                sync_log.sync_duration_ms = int((completed - started).total_seconds() * 1000)
            else:
                sync_log.sync_duration_ms = 0

            # Update provider status to error
            provider.enabled = False
            self.db.commit()

            logger.error(f"Sync failed for provider {provider.name}: {e}")
            return sync_log

    def sync_all_providers(
        self,
        search_params: Optional[Dict[str, Any]] = None,
        user_id: Optional[int] = None
    ) -> List[JobSyncLog]:
        """Sync jobs from all enabled providers.

        Args:
            search_params: Default search parameters for all providers
            user_id: Optional user ID to filter providers with user credentials

        Returns:
            List of JobSyncLog entries for each provider sync
        """
        providers = self.db.query(JobProvider).filter(JobProvider.enabled == True).all()

        results = []
        for provider in providers:
            # Get credentials for this provider
            from app.services.integrations.credential_service import CredentialService
            cred_service = CredentialService(self.db)

            api_key = None
            if user_id:
                api_key = cred_service.get_provider_credential(user_id, provider.id)

            if not api_key:
                logger.warning(f"No API key found for provider {provider.name}, skipping")
                continue

            sync_params = search_params.copy() if search_params else {}
            result = self.sync_provider(provider.id, sync_params, {"api_key": api_key})
            results.append(result)

        return results

    def get_sync_history(
        self,
        provider_id: int,
        limit: int = 10
    ) -> List[JobSyncLog]:
        """Get sync history for a provider.

        Args:
            provider_id: The provider's database ID
            limit: Maximum number of logs to return

        Returns:
            List of JobSyncLog entries, most recent first
        """
        return (
            self.db.query(JobSyncLog)
            .filter(JobSyncLog.provider_id == provider_id)
            .order_by(desc(JobSyncLog.created_at))
            .limit(limit)
            .all()
        )

    def _fetch_with_retry(
        self,
        adapter: BaseProvider,
        keywords: List[str],
        location: Optional[str],
        job_type: Optional[str],
        job_level: Optional[str],
        remote_only: bool,
        page: int,
        limit: int
    ) -> List[NormalizedJobData]:
        """Fetch jobs from provider with exponential backoff retry."""
        import asyncio

        for attempt in range(self.max_retries):
            try:
                if hasattr(adapter, 'search_jobs') and asyncio.iscoroutinefunction(adapter.search_jobs):
                    return asyncio.get_event_loop().run_until_complete(
                        adapter.search_jobs(
                            keywords=keywords,
                            location=location,
                            job_type=job_type,
                            job_level=job_level,
                            remote_only=remote_only,
                            page=page,
                            limit=limit
                        )
                    )
                else:
                    # Sync adapter
                    return adapter.search_jobs(
                        keywords=keywords,
                        location=location,
                        job_type=job_type,
                        job_level=job_level,
                        remote_only=remote_only,
                        page=page,
                        limit=limit
                    )
            except Exception as e:
                if "429" in str(e) or "rate" in str(e).lower():
                    # Rate limit error
                    wait_time = self._calculate_backoff(attempt)
                    logger.warning(f"Rate limited, waiting {wait_time}s (attempt {attempt + 1})")
                    time.sleep(wait_time)
                    continue

                if "401" in str(e) or "403" in str(e):
                    # Auth error - no point retrying
                    raise

                if attempt < self.max_retries - 1:
                    wait_time = self._calculate_backoff(attempt)
                    logger.warning(f"Retry after error: {e}, waiting {wait_time}s")
                    time.sleep(wait_time)
                    continue

                raise

        return []

    def _calculate_backoff(self, attempt: int) -> float:
        """Calculate exponential backoff time."""
        import random
        base = self.base_retry_delay * (2 ** attempt)
        # Add jitter
        return base * (0.5 + random.random() * 0.5)

    def _process_jobs(
        self,
        jobs: List[NormalizedJobData],
        source_type: str
    ) -> tuple:
        """Process and deduplicate jobs.

        Returns:
            Tuple of (created_count, merged_count, skipped_count, deduplicated_count)
        """
        created = []
        merged = []
        skipped = []
        deduplicated_count = 0

        source = JobSource(source_type) if source_type in [s.value for s in JobSource] else JobSource.OTHER

        for job_data in jobs:
            # Create DiscoveredJob
            discovered = DiscoveredJob(
                source=source,
                source_job_id=job_data.source_job_id,
                source_url=str(job_data.source_url) if job_data.source_url else "",
                raw_title=job_data.title,
                raw_company=job_data.company_name,
                raw_location=job_data.location,
                raw_description=job_data.description,
                raw_salary_min=job_data.salary_min,
                raw_salary_max=job_data.salary_max,
                raw_job_type=job_data.job_type.value if job_data.job_type else None,
                raw_job_level=job_data.job_level.value if job_data.job_level else None
            )

            # Normalize and deduplicate
            existing = self.normalizer.find_duplicate(discovered)

            if existing:
                self.normalizer.merge_jobs(existing, discovered)
                merged.append(discovered)
                deduplicated_count += 1
            else:
                normalized = self.normalizer.normalize_job(discovered)
                # Carry skills from source data onto the normalized job
                if job_data.skills_required and not normalized.skills_required:
                    normalized.skills_required = list(job_data.skills_required)
                self.db.add(normalized)
                self.db.add(discovered)
                discovered.normalized_job_id = normalized.id
                discovered.normalized = True
                created.append(discovered)

        self.db.commit()
        return created, merged, skipped, deduplicated_count

    def _create_sync_log(
        self,
        provider: JobProvider,
        status: str,
        error_message: Optional[str] = None
    ) -> JobSyncLog:
        """Create a sync log entry."""
        sync_log = JobSyncLog(
            provider_id=provider.id,
            status=status,
            error_message=error_message,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc)
        )
        self.db.add(sync_log)
        self.db.commit()
        self.db.refresh(sync_log)
        return sync_log