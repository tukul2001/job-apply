"""Job normalization and deduplication service."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.models.job_discovery import (
    DiscoveredJob,
    NormalizedJob,
    JobSource,
    JobType,
    JobLevel,
    JobStatus,
)
from app.services.ai_providers.factory import get_factory

logger = logging.getLogger(__name__)


class JobNormalizer:
    """Normalizes and deduplicates discovered jobs into unified schema."""

    def __init__(self, db: Session):
        self.db = db
        self._similarity_threshold = 0.85

    def normalize_job(self, discovered: DiscoveredJob) -> NormalizedJob:
        """Convert a DiscoveredJob to NormalizedJob."""
        # Normalize job type
        job_type = self._normalize_job_type(discovered.raw_job_type)

        # Normalize job level
        job_level = self._normalize_job_level(discovered.raw_job_level)

        # Parse salary
        salary_min, salary_max, salary_currency = self._parse_salary(
            discovered.raw_salary_min,
            discovered.raw_salary_max,
            discovered.raw_salary_currency,
        )

        # Extract skills from description and requirements
        skills_required, skills_preferred = self._extract_skills(discovered)

        # Determine remote type
        remote_type = self._determine_remote_type(discovered.raw_location, discovered.raw_description)

        # Generate categories/tags
        categories = self._generate_categories(discovered)

        return NormalizedJob(
            title=self._clean_title(discovered.raw_title),
            company_name=self._clean_company(discovered.raw_company),
            company_profile_id=None,  # Would be linked separately
            location=self._clean_location(discovered.raw_location),
            remote_type=remote_type,
            description=self._clean_description(discovered.raw_description),
            requirements=self._clean_description(discovered.raw_requirements),
            responsibilities=None,
            benefits=None,
            job_type=job_type,
            job_level=job_level,
            categories=categories,
            skills_required=skills_required,
            skills_preferred=skills_preferred,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=salary_currency,
            salary_period="yearly",
            equity=None,
            application_url=str(discovered.source_url) if discovered.source_url else None,
            application_email=None,
            application_instructions=None,
            deadline=discovered.raw_expires_date,
            status=JobStatus.ACTIVE,
            posted_date=discovered.raw_posted_date,
            expires_date=discovered.raw_expires_date,
            source_count=1,
            confidence_score=100.0,
            last_synced_at=datetime.now(timezone.utc),
        )

    def _normalize_job_type(self, raw_type: Optional[str]) -> JobType:
        """Normalize job type string to JobType enum."""
        if not raw_type:
            return JobType.FULL_TIME
        raw_lower = raw_type.lower()
        mapping = {
            "full": JobType.FULL_TIME,
            "full-time": JobType.FULL_TIME,
            "fulltime": JobType.FULL_TIME,
            "permanent": JobType.FULL_TIME,
            "part": JobType.PART_TIME,
            "part-time": JobType.PART_TIME,
            "parttime": JobType.PART_TIME,
            "contract": JobType.CONTRACT,
            "contractor": JobType.CONTRACT,
            "freelance": JobType.CONTRACT,
            "intern": JobType.INTERNSHIP,
            "internship": JobType.INTERNSHIP,
            "temp": JobType.TEMPORARY,
            "temporary": JobType.TEMPORARY,
            "seasonal": JobType.TEMPORARY,
            "volunteer": JobType.VOLUNTEER,
        }
        for key, value in mapping.items():
            if key in raw_lower:
                return value
        return JobType.FULL_TIME

    def _normalize_job_level(self, raw_level: Optional[str]) -> Optional[JobLevel]:
        """Normalize job level string to JobLevel enum."""
        if not raw_level:
            return None
        raw_lower = raw_level.lower()
        mapping = {
            "entry": JobLevel.ENTRY,
            "junior": JobLevel.JUNIOR,
            "jr": JobLevel.JUNIOR,
            "mid": JobLevel.MID,
            "middle": JobLevel.MID,
            "intermediate": JobLevel.MID,
            "senior": JobLevel.SENIOR,
            "sr": JobLevel.SENIOR,
            "lead": JobLevel.LEAD,
            "principal": JobLevel.PRINCIPAL,
            "staff": JobLevel.PRINCIPAL,
            "director": JobLevel.DIRECTOR,
            "vp": JobLevel.VP,
            "vice president": JobLevel.VP,
            "head": JobLevel.DIRECTOR,
            "cxo": JobLevel.CXO,
            "chief": JobLevel.CXO,
            "executive": JobLevel.CXO,
        }
        for key, value in mapping.items():
            if key in raw_lower:
                return value
        return None

    def _parse_salary(
        self,
        raw_min: Optional[int],
        raw_max: Optional[int],
        currency: str,
    ) -> Tuple[Optional[int], Optional[int], str]:
        """Parse and validate salary."""
        if raw_min is not None and raw_max is not None:
            return min(raw_min, raw_max), max(raw_min, raw_max), currency or "USD"
        elif raw_min is not None:
            return raw_min, raw_min, currency or "USD"
        elif raw_max is not None:
            return raw_max, raw_max, currency or "USD"
        return None, None, currency or "USD"

    def _clean_title(self, title: str) -> str:
        """Clean and standardize job title."""
        if not title:
            return "Untitled Position"
        # Remove extra whitespace, special chars
        title = re.sub(r'\s+', ' ', title.strip())
        # Remove common prefixes/suffixes
        title = re.sub(r'^(job|position|opening):\s*', '', title, flags=re.IGNORECASE)
        return title[:200]  # Limit length

    def _clean_company(self, company: str) -> str:
        """Clean and standardize company name."""
        if not company:
            return "Unknown Company"
        company = re.sub(r'\s+', ' ', company.strip())
        # Remove common corporate suffixes (but not when they're part of the name like "New Corp")
        # Only remove if preceded by comma or space and at the end
        company = re.sub(r'\s+(inc\.?|llc\.?|ltd\.?|corporation|company|co\.?)$', '', company, flags=re.IGNORECASE)
        # Also handle " Corp." with period but not " Corp" without period
        company = re.sub(r'\s+corp\.$', '', company, flags=re.IGNORECASE)
        return company[:200]

    def _clean_location(self, location: Optional[str]) -> Optional[str]:
        """Clean and standardize location."""
        if not location:
            return None
        location = re.sub(r'\s+', ' ', location.strip())
        # Remove "remote" from location if it's a separate indicator
        location = re.sub(r'\b(remote|work from home|wfh)\b', '', location, flags=re.IGNORECASE).strip()
        # Clean up separators
        location = re.sub(r'\s*,\s*', ', ', location)
        return location[:200] if location else None

    def _clean_description(self, description: Optional[str]) -> Optional[str]:
        """Clean job description."""
        if not description:
            return None
        # Remove extra whitespace
        description = re.sub(r'\s+', ' ', description.strip())
        # Limit length
        return description[:50000]

    def _determine_remote_type(self, location: Optional[str], description: Optional[str]) -> Optional[str]:
        """Determine remote type from location and description."""
        text = f"{location or ''} {description or ''}".lower()

        remote_keywords = ["remote", "work from home", "wfh", "distributed", "anywhere", "virtual"]
        hybrid_keywords = ["hybrid", "flexible", "partially remote", "some remote"]
        onsite_keywords = ["onsite", "on-site", "in office", "in-office", "office required"]

        if any(kw in text for kw in remote_keywords):
            return "remote"
        elif any(kw in text for kw in hybrid_keywords):
            return "hybrid"
        elif any(kw in text for kw in onsite_keywords):
            return "onsite"
        return None

    def _extract_skills(self, discovered: DiscoveredJob) -> Tuple[List[str], List[str]]:
        """Extract skills from job description and requirements."""
        # Common tech skills to look for
        skill_keywords = [
            "python", "java", "javascript", "typescript", "go", "golang", "rust", "c++", "c#", "ruby", "php",
            "swift", "kotlin", "scala", "r", "matlab", "sql", "nosql", "mongodb", "postgresql", "mysql",
            "redis", "elasticsearch", "kafka", "rabbitmq", "aws", "azure", "gcp", "google cloud",
            "docker", "kubernetes", "k8s", "terraform", "ansible", "jenkins", "gitlab", "github actions",
            "react", "vue", "angular", "svelte", "next.js", "nuxt", "node.js", "express", "fastapi",
            "django", "flask", "spring", "spring boot", "hibernate", "jpa", "graphql", "rest", "grpc",
            "machine learning", "ml", "ai", "deep learning", "nlp", "computer vision", "tensorflow",
            "pytorch", "scikit-learn", "pandas", "numpy", "spark", "hadoop", "airflow", "dbt",
            "tableau", "power bi", "looker", "metabase", "git", "jira", "confluence", "agile", "scrum",
        ]

        text = f"{discovered.raw_description or ''} {discovered.raw_requirements or ''}".lower()

        found_skills = []
        for skill in skill_keywords:
            if skill in text:
                found_skills.append(skill)

        # Separate required vs preferred (heuristic)
        required = []
        preferred = []

        # Look for "required", "must have", "essential" sections
        req_sections = re.findall(r'(required|must have|essential|minimum qualifications)[\s:]*([^.]*)', text, re.IGNORECASE)
        pref_sections = re.findall(r'(preferred|nice to have|bonus|plus|desired)[\s:]*([^.]*)', text, re.IGNORECASE)

        req_text = " ".join([s[1] for s in req_sections]).lower()
        pref_text = " ".join([s[1] for s in pref_sections]).lower()

        for skill in found_skills:
            if skill in req_text:
                required.append(skill)
            elif skill in pref_text:
                preferred.append(skill)
            else:
                # Default to required if not explicitly categorized
                required.append(skill)

        return list(set(required)), list(set(preferred))

    def _generate_categories(self, discovered: DiscoveredJob) -> List[str]:
        """Generate category tags for the job."""
        categories = []
        text = f"{discovered.raw_title or ''} {discovered.raw_description or ''}".lower()

        # Industry categories
        industry_map = {
            "software": ["software", "engineering", "developer", "programmer"],
            "data": ["data", "analytics", "scientist", "analyst", "ml", "ai"],
            "devops": ["devops", "infrastructure", "platform", "sre", "reliability"],
            "frontend": ["frontend", "front-end", "ui", "ux", "react", "vue", "angular"],
            "backend": ["backend", "back-end", "api", "server", "microservices"],
            "mobile": ["mobile", "ios", "android", "react native", "flutter"],
            "security": ["security", "cybersecurity", "infosec", "penetration"],
            "qa": ["qa", "quality", "test", "automation", "sdет"],
            "management": ["manager", "lead", "director", "head", "vp", "cto"],
        }

        for cat, keywords in industry_map.items():
            if any(kw in text for kw in keywords):
                categories.append(cat)

        # Add job type as category
        if discovered.raw_job_type:
            categories.append(discovered.raw_job_type.lower().replace(" ", "-"))

        return list(set(categories))

    def find_duplicate(
        self,
        discovered: DiscoveredJob,
        threshold: float = 0.85,
    ) -> Optional[NormalizedJob]:
        """Find existing normalized job that matches this discovered job."""
        # First, check exact match by source and source_job_id
        existing_normalized = self.db.query(NormalizedJob).join(DiscoveredJob).filter(
            DiscoveredJob.source == discovered.source,
            DiscoveredJob.source_job_id == discovered.source_job_id,
        ).first()

        if existing_normalized:
            return existing_normalized

        # Fuzzy match by title and company
        title_words = set(self._clean_title(discovered.raw_title).lower().split())
        company_clean = self._clean_company(discovered.raw_company).lower()

        # Query potential matches
        candidates = self.db.query(NormalizedJob).filter(
            func.lower(NormalizedJob.company_name) == company_clean,
            NormalizedJob.status == JobStatus.ACTIVE,
        ).all()

        for candidate in candidates:
            candidate_title_words = set(candidate.title.lower().split())

            # Jaccard similarity
            intersection = title_words & candidate_title_words
            union = title_words | candidate_title_words

            if union and len(intersection) / len(union) >= threshold:
                return candidate

        return None

    def merge_jobs(self, existing: NormalizedJob, discovered: DiscoveredJob) -> NormalizedJob:
        """Merge discovered job data into existing normalized job."""
        # Update source count
        existing.source_count += 1

        # Update last synced
        existing.last_synced_at = datetime.now(timezone.utc)

        # Merge salary info if new data has it
        if discovered.raw_salary_min and not existing.salary_min:
            existing.salary_min = discovered.raw_salary_min
        if discovered.raw_salary_max and not existing.salary_max:
            existing.salary_max = discovered.raw_salary_max

        # Merge location if more specific
        if discovered.raw_location and not existing.location:
            existing.location = self._clean_location(discovered.raw_location)

        # Merge description if longer
        if discovered.raw_description and len(discovered.raw_description) > len(existing.description or ""):
            existing.description = self._clean_description(discovered.raw_description)

        # Merge requirements
        if discovered.raw_requirements and len(discovered.raw_requirements) > len(existing.requirements or ""):
            existing.requirements = self._clean_description(discovered.raw_requirements)

        # Merge skills
        new_skills_req, new_skills_pref = self._extract_skills(discovered)
        if new_skills_req:
            existing_skills = set(existing.skills_required or [])
            existing_skills.update(new_skills_req)
            existing.skills_required = list(existing_skills)
        if new_skills_pref:
            existing_skills = set(existing.skills_preferred or [])
            existing_skills.update(new_skills_pref)
            existing.skills_preferred = list(existing_skills)

        # Update confidence (average of existing and new)
        existing.confidence_score = (existing.confidence_score + 100.0) / 2

        return existing

    async def enrich_with_ai(self, job: NormalizedJob) -> NormalizedJob:
        """Use AI to enrich job data."""
        try:
            factory = get_factory()
            provider = factory.get_best_provider()
            if not provider:
                return job

            # Extract additional skills and improve categorization
            if job.description:
                prompt = f"""Analyze this job description and extract:
1. Technical skills (programming languages, frameworks, tools, platforms)
2. Soft skills
3. Industry domain
4. Seniority indicators

Return as JSON with keys: technical_skills, soft_skills, industry, seniority_indicators

Job Description:
{job.description[:3000]}"""

                response = await provider.generate(prompt, max_tokens=500, temperature=0.1)
                try:
                    import json
                    enrichment = json.loads(response.text.strip())
                    if isinstance(enrichment, dict):
                        if enrichment.get("technical_skills"):
                            existing = set(job.skills_required or [])
                            existing.update(enrichment["technical_skills"])
                            job.skills_required = list(existing)
                        if enrichment.get("industry"):
                            existing = set(job.categories or [])
                            existing.add(enrichment["industry"])
                            job.categories = list(existing)
                except json.JSONDecodeError:
                    pass

        except Exception as exc:
            logger.debug(f"AI enrichment failed: {exc}")

        return job

    def process_discovered_job(self, discovered: DiscoveredJob) -> NormalizedJob:
        """Process a discovered job: normalize, deduplicate, and merge or create."""
        # Check for duplicate
        existing = self.find_duplicate(discovered)

        if existing:
            # Merge into existing
            merged = self.merge_jobs(existing, discovered)
            discovered.normalized = True
            discovered.normalized_job_id = merged.id
            discovered.processed_at = datetime.now(timezone.utc)
            self.db.commit()
            return merged
        else:
            # Create new normalized job
            normalized = self.normalize_job(discovered)
            self.db.add(normalized)
            self.db.flush()  # Get ID

            discovered.normalized = True
            discovered.normalized_job_id = normalized.id
            discovered.processed_at = datetime.now(timezone.utc)
            self.db.commit()
            return normalized

    def process_batch(self, discovered_jobs: List[DiscoveredJob]) -> Dict[str, int]:
        """Process a batch of discovered jobs."""
        stats = {"created": 0, "merged": 0, "skipped": 0}

        for discovered in discovered_jobs:
            try:
                existing = self.find_duplicate(discovered)
                if existing:
                    self.merge_jobs(existing, discovered)
                    stats["merged"] += 1
                else:
                    self.process_discovered_job(discovered)
                    stats["created"] += 1
            except Exception as exc:
                logger.error(f"Failed to process job {discovered.id}: {exc}")
                stats["skipped"] += 1

        self.db.commit()
        return stats