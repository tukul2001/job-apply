"""Contact Relevance Scorer - scores contacts against specific job requirements."""
from __future__ import annotations

import re
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyContact,
    JobContactRelationship,
    SeniorityLevel,
)
from app.models.models import Job
from app.services.ai.service import ai_service
from app.services.ai.llm import LLMTask, Result


# Seniority hierarchy for scoring
SENIORITY_WEIGHTS = {
    SeniorityLevel.JUNIOR: 1,
    SeniorityLevel.MID: 2,
    SeniorityLevel.SENIOR: 3,
    SeniorityLevel.LEAD: 4,
    SeniorityLevel.DIRECTOR: 5,
    SeniorityLevel.VP: 6,
    SeniorityLevel.CXO: 7,
}

# Department relevance for different job types
DEPARTMENT_RELEVANCE = {
    "engineering": ["engineering", "software", "development", "devops", "platform", "backend", "frontend", "fullstack", "data", "ml", "ai", "infrastructure"],
    "product": ["product", "design", "ux", "ui", "research"],
    "data": ["data", "analytics", "machine learning", "ml", "ai", "business intelligence"],
    "sales": ["sales", "business development", "account", "revenue", "growth"],
    "marketing": ["marketing", "growth", "brand", "content", "seo", "performance"],
    "operations": ["operations", "ops", "finance", "legal", "hr", "people", "recruiting"],
    "executive": ["ceo", "cto", "cfo", "coo", "vp", "director", "head of", "chief"],
}


class ContactRelevanceScorer:
    """Scores contacts for relevance to a specific job."""

    def __init__(self, db: Session):
        self.db = db

    def score_contacts(self, job: Job, contacts: List[CompanyContact]) -> List[JobContactRelationship]:
        """Score all contacts for a job and save relationships."""
        scored = []

        for contact in contacts:
            score, reason = self._calculate_score(job, contact)

            # Check if relationship already exists
            existing = self.db.query(JobContactRelationship).filter(
                JobContactRelationship.job_id == job.id,
                JobContactRelationship.company_contact_id == contact.id
            ).first()

            if existing:
                existing.relevance_score = score
                existing.relevance_reason = reason
                # Keep is_primary_contact as-is unless this is the highest
                scored.append(existing)
            else:
                rel = JobContactRelationship(
                    job_id=job.id,
                    company_contact_id=contact.id,
                    relevance_score=score,
                    relevance_reason=reason,
                    is_primary_contact=False,  # Will be set after all scored
                )
                self.db.add(rel)
                scored.append(rel)

        # Mark highest scoring as primary contact
        if scored:
            highest = max(scored, key=lambda x: x.relevance_score)
            highest.is_primary_contact = True

        self.db.commit()

        # Refresh all
        for rel in scored:
            self.db.refresh(rel)

        return scored

    def _calculate_score(self, job: Job, contact: CompanyContact) -> tuple[float, str]:
        """Calculate relevance score (0-100) and reason."""
        score = 0.0
        reasons = []

        # 1. Seniority match (0-25 points)
        seniority_score = self._score_seniority(job, contact)
        score += seniority_score
        if seniority_score > 15:
            reasons.append(f"Seniority match: {contact.seniority_level or 'unknown'}")

        # 2. Department/role relevance (0-30 points)
        dept_score = self._score_department(job, contact)
        score += dept_score
        if dept_score > 20:
            reasons.append(f"Department match: {contact.department or contact.job_title}")

        # 3. Title keyword match (0-25 points)
        title_score = self._score_title_keywords(job, contact)
        score += title_score
        if title_score > 15:
            reasons.append(f"Title keywords match")

        # 4. Email verification bonus (0-10 points)
        verify_score = self._score_verification(contact)
        score += verify_score
        if verify_score > 5:
            reasons.append(f"Verified contact")

        # 5. Confidence score from discovery (0-10 points)
        score += min(contact.confidence_score / 10, 10)

        # Normalize to 0-100
        score = min(score, 100.0)

        reason = "; ".join(reasons) if reasons else "General relevance"

        return score, reason

    def _score_seniority(self, job: Job, contact: CompanyContact) -> float:
        """Score based on seniority alignment with job level."""
        if not contact.seniority_level:
            return 5.0  # Neutral

        # Infer job seniority from title/description
        job_seniority = self._infer_job_seniority(job)
        contact_level = SENIORITY_WEIGHTS.get(SeniorityLevel(contact.seniority_level), 0)
        job_level = SENIORITY_WEIGHTS.get(job_seniority, 3)  # Default mid

        # Best match: contact is same level or one level above (hiring manager)
        diff = contact_level - job_level

        if diff == 0:
            return 25.0  # Perfect peer match
        elif diff == 1:
            return 20.0  # One level up (likely hiring manager)
        elif diff == -1:
            return 15.0  # One level down (peer)
        elif diff >= 2:
            return 10.0  # Too senior (executive)
        else:
            return 5.0   # Too junior

    def _infer_job_seniority(self, job: Job) -> SeniorityLevel:
        """Infer seniority level from job title/description."""
        text = f"{job.title or ''} {job.description or ''}".lower()

        if any(kw in text for kw in ["intern", "junior", "entry", "graduate", "trainee"]):
            return SeniorityLevel.JUNIOR
        elif any(kw in text for kw in ["senior", "lead", "principal", "staff", "architect"]):
            return SeniorityLevel.SENIOR
        elif any(kw in text for kw in ["manager", "head of", "director"]):
            return SeniorityLevel.DIRECTOR
        elif any(kw in text for kw in ["vp", "vice president", "chief", "cxo"]):
            return SeniorityLevel.VP
        else:
            return SeniorityLevel.MID

    def _score_department(self, job: Job, contact: CompanyContact) -> float:
        """Score based on department relevance."""
        if not contact.department and not contact.job_title:
            return 5.0

        dept_text = f"{contact.department or ''} {contact.job_title or ''}".lower()
        job_text = f"{job.title or ''} {job.description or ''}".lower()

        # Check for recruiting/HR department (always relevant)
        if any(kw in dept_text for kw in ["recruit", "talent", "hr", "human resources", "people", "hiring"]):
            return 30.0

        # Check department alignment
        for dept, keywords in DEPARTMENT_RELEVANCE.items():
            if any(kw in job_text for kw in keywords):
                if any(kw in dept_text for kw in keywords):
                    return 25.0

        return 10.0  # Some relevance

    def _score_title_keywords(self, job: Job, contact: CompanyContact) -> float:
        """Score based on keyword overlap between job and contact title."""
        job_keywords = self._extract_keywords(job.title or "")
        contact_keywords = self._extract_keywords(contact.job_title or "")

        if not job_keywords or not contact_keywords:
            return 5.0

        overlap = job_keywords & contact_keywords
        if not overlap:
            return 5.0

        # Score based on overlap ratio
        ratio = len(overlap) / max(len(job_keywords), 1)
        return min(ratio * 25, 25.0)

    def _extract_keywords(self, text: str) -> set:
        """Extract meaningful keywords from text."""
        # Simple keyword extraction
        stopwords = {"the", "and", "or", "of", "for", "in", "at", "to", "a", "an", "senior", "junior", "lead", "principal", "staff"}
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        return {w for w in words if w not in stopwords}

    def _score_verification(self, contact: CompanyContact) -> float:
        """Score based on email verification status."""
        status = contact.email_verification_status
        if status == "source_verified":
            return 10.0
        elif status == "delivery_confirmed":
            return 10.0
        elif status == "domain_checked":
            return 5.0
        elif status == "format_valid":
            return 3.0
        elif status == "mailbox_unconfirmed":
            return 2.0
        else:
            return 0.0

    def get_top_contacts(self, job_id: int, limit: int = 5) -> List[JobContactRelationship]:
        """Get top-scored contacts for a job."""
        return self.db.query(JobContactRelationship).filter(
            JobContactRelationship.job_id == job_id
        ).order_by(JobContactRelationship.relevance_score.desc()).limit(limit).all()

    def rescore_with_ai(self, job: Job, contact: CompanyContact) -> tuple[float, str]:
        """Use AI for more nuanced scoring (fallback to deterministic)."""
        prompt = f"""Score the relevance of this contact for the job (0-100).

JOB:
Title: {job.title}
Company: {job.company}
Description: {(job.description or '')[:1000]}

CONTACT:
Name: {contact.full_name}
Title: {contact.job_title}
Department: {contact.department or 'Unknown'}
Seniority: {contact.seniority_level or 'Unknown'}
Email verified: {contact.email_verification_status}

Consider:
- Is this person likely the hiring manager or recruiter for this role?
- Does their department/title align with the job function?
- Is their seniority appropriate for making hiring decisions?

Return ONLY a JSON object: {{"score": number, "reason": "brief explanation"}}"""

        result: Result = ai_service.run(
            LLMTask.CHAT,
            prompt=prompt,
            fallback=lambda: '{"score": 50, "reason": "AI unavailable, using heuristic score"}',
            untrusted_content=[job.description or ""],
        )

        try:
            import json
            data = json.loads(result.value)
            return float(data.get("score", 50)), data.get("reason", "AI scored")
        except Exception:
            # Fallback to deterministic
            return self._calculate_score(job, contact)