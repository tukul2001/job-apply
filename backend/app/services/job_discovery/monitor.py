"""Job monitoring and alerting service."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from app.models.job_discovery import (
    NormalizedJob,
    JobAlert,
    JobMonitorConfig,
    JobSource,
    JobType,
    JobLevel,
    JobStatus,
    ScrapingJob,
)
from app.services.job_discovery.aggregator import JobAggregator
from app.services.job_discovery.normalizer import JobNormalizer

logger = logging.getLogger(__name__)


class JobMonitor:
    """Monitors job sources and sends alerts based on user preferences."""

    def __init__(self, db: Session):
        self.db = db
        self.aggregator = JobAggregator(db)
        self.normalizer = JobNormalizer(db)
        self.email_service = None  # Initialize lazily when needed

    # ── Job Alert Matching ──────────────────────────────────────────

    def match_jobs_for_alert(self, alert: JobAlert, since: Optional[datetime] = None) -> List[NormalizedJob]:
        """Find jobs matching an alert's criteria."""
        query = self.db.query(NormalizedJob).filter(NormalizedJob.status == JobStatus.ACTIVE)

        # Time filter
        if since:
            query = query.filter(NormalizedJob.posted_date >= since)
        elif alert.last_sent_at:
            query = query.filter(NormalizedJob.posted_date > alert.last_sent_at)
        else:
            # Default to last 7 days for first run
            query = query.filter(NormalizedJob.posted_date >= datetime.now(timezone.utc) - timedelta(days=7))

        # Keywords filter
        if alert.keywords:
            keyword_conditions = []
            for kw in alert.keywords:
                keyword_conditions.append(NormalizedJob.title.ilike(f"%{kw}%"))
                keyword_conditions.append(NormalizedJob.description.ilike(f"%{kw}%"))
                keyword_conditions.append(NormalizedJob.requirements.ilike(f"%{kw}%"))
            query = query.filter(or_(*keyword_conditions))

        # Companies filter
        if alert.companies:
            company_conditions = [NormalizedJob.company_name.ilike(f"%{c}%") for c in alert.companies]
            query = query.filter(or_(*company_conditions))

        # Locations filter
        if alert.locations:
            location_conditions = [NormalizedJob.location.ilike(f"%{l}%") for l in alert.locations]
            query = query.filter(or_(*location_conditions))

        # Job types filter
        if alert.job_types:
            query = query.filter(NormalizedJob.job_type.in_(alert.job_types))

        # Job levels filter
        if alert.job_levels:
            query = query.filter(NormalizedJob.job_level.in_(alert.job_levels))

        # Salary filter
        if alert.salary_min:
            query = query.filter(
                or_(
                    NormalizedJob.salary_min >= alert.salary_min,
                    NormalizedJob.salary_max >= alert.salary_min,
                )
            )

        # Remote only filter
        if alert.remote_only:
            query = query.filter(NormalizedJob.remote_type == "remote")

        # Exclude keywords
        if alert.exclude_keywords:
            for kw in alert.exclude_keywords:
                # Exclude from title (required - not NULL)
                query = query.filter(~NormalizedJob.title.ilike(f"%{kw}%"))
                # Exclude from description/requirements (handle NULL)
                query = query.filter(
                    or_(
                        NormalizedJob.description.is_(None),
                        ~NormalizedJob.description.ilike(f"%{kw}%"),
                    ),
                    or_(
                        NormalizedJob.requirements.is_(None),
                        ~NormalizedJob.requirements.ilike(f"%{kw}%"),
                    ),
                )

        # Exclude companies
        if alert.exclude_companies:
            for comp in alert.exclude_companies:
                query = query.filter(~NormalizedJob.company_name.ilike(f"%{comp}%"))

        return query.order_by(NormalizedJob.posted_date.desc()).limit(50).all()

    def check_all_alerts(self) -> Dict[int, List[NormalizedJob]]:
        """Check all active alerts and return matching jobs per alert."""
        alerts = self.db.query(JobAlert).filter(JobAlert.active == True).all()
        results = {}

        for alert in alerts:
            matches = self.match_jobs_for_alert(alert)
            if matches:
                results[alert.id] = matches
                # Update last sent time
                alert.last_sent_at = datetime.now(timezone.utc)
                self.db.commit()

        return results

    # ── Job Alert Notifications ─────────────────────────────────────

    async def send_alert_notification(
        self,
        alert: JobAlert,
        jobs: List[NormalizedJob],
    ) -> bool:
        """Send notification for job alert matches."""
        if not jobs:
            return False

        # Prepare email content
        subject = f"Job Alert: {len(jobs)} new matches for '{alert.name}'"
        body = self._format_alert_email(alert, jobs)

        # Send email if enabled (placeholder - requires email service implementation)
        if alert.notify_email:
            logger.info(f"Would send email to user {alert.user_id}: {subject}")

        # In-app notification would be handled by notification system
        if alert.notify_in_app:
            # TODO: Integrate with notification system
            pass

        return True

    def _format_alert_email(self, alert: JobAlert, jobs: List[NormalizedJob]) -> str:
        """Format email body for job alert."""
        lines = [
            f"Hi there,\n",
            f"Your job alert '{alert.name}' found {len(jobs)} new matches:\n",
        ]

        for i, job in enumerate(jobs[:10], 1):
            lines.append(f"{i}. {job.title} at {job.company_name}")
            if job.location:
                lines.append(f"   Location: {job.location}")
            if job.remote_type:
                lines.append(f"   Type: {job.remote_type}")
            if job.salary_min or job.salary_max:
                salary_parts = []
                if job.salary_min:
                    salary_parts.append(f"${job.salary_min:,}")
                if job.salary_max and job.salary_max != job.salary_min:
                    salary_parts.append(f"${job.salary_max:,}")
                if salary_parts:
                    lines.append(f"   Salary: {' - '.join(salary_parts)}/year")
            if job.application_url:
                lines.append(f"   Apply: {job.application_url}")
            lines.append("")

        if len(jobs) > 10:
            lines.append(f"... and {len(jobs) - 10} more matches.")

        lines.append("\n---\n")
        lines.append("You can manage your alerts at the AI Career Agent platform.")

        return "\n".join(lines)

    # ── Company Monitoring ──────────────────────────────────────────

    async def check_company_monitors(self) -> Dict[int, List[NormalizedJob]]:
        """Check all active company monitor configs for new jobs."""
        configs = self.db.query(JobMonitorConfig).filter(JobMonitorConfig.active == True).all()
        results = {}

        for config in configs:
            # Check if it's time to run
            if config.last_checked_at:
                next_check = config.last_checked_at + timedelta(hours=config.check_frequency_hours)
                if datetime.now(timezone.utc) < next_check:
                    continue

            try:
                new_jobs = await self._check_company(config)
                if new_jobs:
                    results[config.id] = new_jobs

                config.last_checked_at = datetime.now(timezone.utc)
                self.db.commit()

            except Exception as exc:
                logger.error(f"Company monitor check failed for config {config.id}: {exc}")

        return results

    async def _check_company(self, config: JobMonitorConfig) -> List[NormalizedJob]:
        """Check a specific company for new jobs."""
        new_jobs = []

        # Determine source and search params
        if config.career_page_url:
            # Scrape company careers page
            result = await self.aggregator.run_scraping_job(
                source=JobSource.COMPANY_CAREERS,
                search_params={},
                company_name=config.company_name or "Unknown",
                career_url=config.career_page_url,
            )

            # Process discovered jobs
            for discovered in result.scraped_jobs:
                # Convert to DiscoveredJob model and normalize
                from app.models.job_discovery import DiscoveredJob
                dj = DiscoveredJob(
                    source=discovered.source,
                    source_job_id=discovered.source_job_id,
                    source_url=str(discovered.source_url),
                    raw_title=discovered.raw_title,
                    raw_company=discovered.raw_company,
                    raw_location=discovered.raw_location,
                    raw_description=discovered.raw_description,
                    raw_requirements=discovered.raw_requirements,
                    raw_salary_min=discovered.raw_salary_min,
                    raw_salary_max=discovered.raw_salary_max,
                    raw_salary_currency=discovered.raw_salary_currency,
                    raw_job_type=discovered.raw_job_type,
                    raw_job_level=discovered.raw_job_level,
                    raw_posted_date=discovered.raw_posted_date,
                    raw_expires_date=discovered.raw_expires_date,
                    raw_data=discovered.raw_data,
                )
                self.db.add(dj)
                self.db.flush()

                normalized = self.normalizer.process_discovered_job(dj)

                # Check if it's new (posted after last check)
                if config.last_checked_at and normalized.posted_date:
                    if normalized.posted_date > config.last_checked_at:
                        new_jobs.append(normalized)
                elif not config.last_checked_at:
                    new_jobs.append(normalized)

        elif config.company_profile_id:
            # Search job boards for this company
            result = await self.aggregator.run_scraping_job(
                source=JobSource.LINKEDIN,
                search_params={
                    "keywords": [config.company_name] if config.company_name else [],
                    "limit": 20,
                },
            )

            # Process similar to above
            for discovered in result.scraped_jobs:
                from app.models.job_discovery import DiscoveredJob
                dj = DiscoveredJob(
                    source=discovered.source,
                    source_job_id=discovered.source_job_id,
                    source_url=str(discovered.source_url),
                    raw_title=discovered.raw_title,
                    raw_company=discovered.raw_company,
                    raw_location=discovered.raw_location,
                    raw_description=discovered.raw_description,
                    raw_requirements=discovered.raw_requirements,
                    raw_salary_min=discovered.raw_salary_min,
                    raw_salary_max=discovered.raw_salary_max,
                    raw_salary_currency=discovered.raw_salary_currency,
                    raw_job_type=discovered.raw_job_type,
                    raw_job_level=discovered.raw_job_level,
                    raw_posted_date=discovered.raw_posted_date,
                    raw_expires_date=discovered.raw_expires_date,
                    raw_data=discovered.raw_data,
                )
                self.db.add(dj)
                self.db.flush()

                normalized = self.normalizer.process_discovered_job(dj)

                if config.last_checked_at and normalized.posted_date:
                    if normalized.posted_date > config.last_checked_at:
                        new_jobs.append(normalized)
                elif not config.last_checked_at:
                    new_jobs.append(normalized)

        # Send notifications if configured
        if new_jobs and config.notify_on_new:
            # Get user and send email (placeholder - requires email service implementation)
            from app.models.models import User
            user = self.db.query(User).filter(User.id == config.user_id).first()
            if user and user.email:
                subject = f"New jobs at {config.company_name or 'monitored company'}"
                body = self._format_company_alert_email(config, new_jobs)
                logger.info(f"Would send email to {user.email}: {subject}")

        return new_jobs

    def _format_company_alert_email(self, config: JobMonitorConfig, jobs: List[NormalizedJob]) -> str:
        """Format email for company monitor alert."""
        lines = [
            f"Hi there,\n",
            f"New job postings detected for {config.company_name or 'monitored company'}:\n",
        ]

        for i, job in enumerate(jobs[:10], 1):
            lines.append(f"{i}. {job.title}")
            if job.location:
                lines.append(f"   Location: {job.location}")
            if job.remote_type:
                lines.append(f"   Type: {job.remote_type}")
            if job.application_url:
                lines.append(f"   Apply: {job.application_url}")
            lines.append("")

        if len(jobs) > 10:
            lines.append(f"... and {len(jobs) - 10} more positions.")

        return "\n".join(lines)

    # ── Scheduled Jobs ──────────────────────────────────────────────

    async def run_scheduled_checks(self) -> Dict[str, Any]:
        """Run all scheduled monitoring checks."""
        results = {
            "alerts_checked": 0,
            "alerts_triggered": 0,
            "companies_checked": 0,
            "companies_with_new_jobs": 0,
            "errors": [],
        }

        # Check job alerts
        try:
            alert_results = self.check_all_alerts()
            results["alerts_checked"] = len(alert_results)
            results["alerts_triggered"] = len(alert_results)

            # Send notifications
            for alert_id, jobs in alert_results.items():
                alert = self.db.query(JobAlert).filter(JobAlert.id == alert_id).first()
                if alert:
                    await self.send_alert_notification(alert, jobs)
        except Exception as exc:
            logger.error(f"Alert check failed: {exc}")
            results["errors"].append(f"Alert check: {exc}")

        # Check company monitors
        try:
            company_results = await self.check_company_monitors()
            results["companies_checked"] = len(company_results)
            results["companies_with_new_jobs"] = len(company_results)
        except Exception as exc:
            logger.error(f"Company monitor check failed: {exc}")
            results["errors"].append(f"Company monitor: {exc}")

        return results