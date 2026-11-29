"""Main orchestration service for Company Intelligence module."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyProfile,
    CompanyContact,
    JobCompanyRelationship,
    JobContactRelationship,
    ContactResearchJob,
    ResearchStatus,
    ContactSourceType,
)
from app.models.models import Job, User
from app.services.company_intelligence.research_agent import CompanyResearchAgent
from app.services.company_intelligence.contact_discovery import HRContactDiscoveryAgent
from app.services.company_intelligence.email_verification import EmailVerificationAgent
from app.services.company_intelligence.relevance_scoring import ContactRelevanceScorer
from app.services.company_intelligence.outreach_generator import OutreachEmailGenerator


class CompanyIntelligenceService:
    """Orchestrates all Company Intelligence operations."""

    def __init__(self, db: Session):
        self.db = db
        self.research_agent = CompanyResearchAgent(db)
        self.contact_discovery = HRContactDiscoveryAgent(db)
        self.email_verifier = EmailVerificationAgent(db)
        self.relevance_scorer = ContactRelevanceScorer(db)
        self.outreach_generator = OutreachEmailGenerator(db)

    # --- Company Profile Operations ---

    def get_or_create_company(self, name: str) -> CompanyProfile:
        """Get existing company profile or create new one."""
        company = self.db.query(CompanyProfile).filter(CompanyProfile.name.ilike(name)).first()
        if company:
            return company

        company = CompanyProfile(name=name)
        self.db.add(company)
        self.db.commit()
        self.db.refresh(company)
        return company

    def get_company_by_id(self, company_id: int) -> Optional[CompanyProfile]:
        return self.db.get(CompanyProfile, company_id)

    def list_companies(
        self,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[CompanyProfile]:
        q = self.db.query(CompanyProfile)
        if search:
            needle = f"%{search}%"
            q = q.filter(CompanyProfile.name.ilike(needle))
        return q.order_by(CompanyProfile.created_at.desc()).offset(offset).limit(limit).all()

    def update_company(self, company_id: int, **updates) -> Optional[CompanyProfile]:
        company = self.get_company_by_id(company_id)
        if not company:
            return None

        for key, value in updates.items():
            if hasattr(company, key):
                setattr(company, key, value)

        self.db.commit()
        self.db.refresh(company)
        return company

    # --- Research Operations ---

    def start_research(
        self,
        user_id: int,
        company_name: str,
        job_id: Optional[int] = None,
        force_refresh: bool = False
    ) -> ContactResearchJob:
        """Start a background research job for a company."""
        # Check if we already have a recent completed research
        company = self.get_or_create_company(company_name)

        if not force_refresh and company.research_status == ResearchStatus.COMPLETED:
            # Return existing job or create a "cached" one
            existing_job = self.db.query(ContactResearchJob).filter(
                ContactResearchJob.company_profile_id == company.id,
                ContactResearchJob.status == ResearchStatus.COMPLETED
            ).order_by(ContactResearchJob.completed_at.desc()).first()
            if existing_job:
                return existing_job

        # Create new research job
        research_job = ContactResearchJob(
            user_id=user_id,
            company_profile_id=company.id,
            company_name=company_name,
            job_id=job_id,
            status=ResearchStatus.PENDING,
        )
        self.db.add(research_job)
        self.db.commit()
        self.db.refresh(research_job)

        # Run research synchronously (in production, this would be async/background)
        self._run_research_job(research_job.id)

        return research_job

    def _run_research_job(self, job_id: int) -> None:
        """Execute a research job."""
        job = self.db.get(ContactResearchJob, job_id)
        if not job:
            return

        job.status = ResearchStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        self.db.commit()

        try:
            # Run company research
            company = self.research_agent.research_company(job.company_name)

            if company:
                job.company_profile_id = company.id
                job.result_summary = {
                    "company_id": company.id,
                    "contacts_found": len(company.contacts),
                    "research_status": company.research_status.value if hasattr(company.research_status, 'value') else company.research_status,
                }
                job.status = ResearchStatus.COMPLETED
            else:
                job.status = ResearchStatus.FAILED
                job.error_message = "Failed to research company"

            job.completed_at = datetime.now(timezone.utc)
            self.db.commit()

        except Exception as e:
            job.status = ResearchStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now(timezone.utc)
            self.db.commit()

    def get_research_job(self, job_id: int) -> Optional[ContactResearchJob]:
        return self.db.get(ContactResearchJob, job_id)

    def list_research_jobs(
        self,
        user_id: int,
        limit: int = 50,
        offset: int = 0
    ) -> List[ContactResearchJob]:
        return self.db.query(ContactResearchJob).filter(
            ContactResearchJob.user_id == user_id
        ).order_by(ContactResearchJob.created_at.desc()).offset(offset).limit(limit).all()

    # --- Contact Operations ---

    def discover_contacts(
        self,
        company_profile_id: int,
        source_urls: Optional[List[str]] = None
    ) -> List[CompanyContact]:
        """Discover HR/recruiter contacts for a company."""
        company = self.get_company_by_id(company_profile_id)
        if not company:
            raise ValueError("Company not found")

        contacts = self.contact_discovery.discover(company, source_urls)

        # Link contacts to job if this research was for a specific job
        # (handled by the research job flow)

        return contacts

    def get_contacts(
        self,
        company_profile_id: int,
        verified_only: bool = False
    ) -> List[CompanyContact]:
        q = self.db.query(CompanyContact).filter(
            CompanyContact.company_profile_id == company_profile_id
        )
        if verified_only:
            q = q.filter(CompanyContact.is_verified == True)
        return q.order_by(CompanyContact.confidence_score.desc()).all()

    def get_contact(self, contact_id: int) -> Optional[CompanyContact]:
        return self.db.get(CompanyContact, contact_id)

    def verify_contact_email(self, contact_id: int) -> CompanyContact:
        """Verify a single contact's email."""
        contact = self.get_contact(contact_id)
        if not contact:
            raise ValueError("Contact not found")

        return self.email_verifier.verify(contact)

    def bulk_verify_contacts(self, contact_ids: List[int]) -> Dict[str, Any]:
        """Verify multiple contacts' emails."""
        from app.schemas.company_intelligence import EmailVerificationResult, VerificationLevel, VerificationMethod

        results = []
        summary = {"verified": 0, "invalid": 0, "unchanged": 0, "errors": 0}

        for contact_id in contact_ids:
            try:
                contact = self.verify_contact_email(contact_id)
                status = contact.email_verification_status

                result = EmailVerificationResult(
                    email=contact.professional_email or "",
                    verification_level=VerificationLevel(status),
                    verification_method=VerificationMethod.DNS_MX,  # Default method
                    details=contact.verification_details or {},
                    is_deliverable=contact.is_verified,
                )
                results.append(result)

                if status == VerificationLevel.SOURCE_VERIFIED.value:
                    summary["verified"] += 1
                elif status == VerificationLevel.INVALID.value:
                    summary["invalid"] += 1
                else:
                    summary["unchanged"] += 1

            except Exception as e:
                # Create error result
                result = EmailVerificationResult(
                    email="",
                    verification_level=VerificationLevel.INVALID,
                    verification_method=VerificationMethod.DNS_MX,
                    details={"error": str(e)},
                    is_deliverable=False,
                )
                results.append(result)
                summary["errors"] += 1

        return {"results": results, "summary": summary}

    # --- Relevance Scoring ---

    def score_contacts_for_job(
        self,
        job_id: int,
        company_profile_id: Optional[int] = None
    ) -> List[JobContactRelationship]:
        """Score all contacts for a specific job."""
        job = self.db.get(Job, job_id)
        if not job:
            raise ValueError("Job not found")

        # Get company profile (auto-link if needed)
        if not company_profile_id:
            company_rel = self.db.query(JobCompanyRelationship).filter(
                JobCompanyRelationship.job_id == job_id
            ).first()
            if company_rel:
                company_profile_id = company_rel.company_profile_id

        if not company_profile_id:
            raise ValueError("No company profile linked to job")

        contacts = self.get_contacts(company_profile_id)
        scored = self.relevance_scorer.score_contacts(job, contacts)

        return scored

    def get_scored_contacts(self, job_id: int) -> List[JobContactRelationship]:
        """Get contacts already scored for a job."""
        return self.db.query(JobContactRelationship).filter(
            JobContactRelationship.job_id == job_id
        ).order_by(JobContactRelationship.relevance_score.desc()).all()

    # --- Job-Company Linking ---

    def link_job_to_company(
        self,
        job_id: int,
        company_profile_id: int,
        matched_by: str = "auto",
        confidence: float = 100.0
    ) -> JobCompanyRelationship:
        """Link a job to a company profile."""
        existing = self.db.query(JobCompanyRelationship).filter(
            JobCompanyRelationship.job_id == job_id
        ).first()

        if existing:
            existing.company_profile_id = company_profile_id
            existing.matched_by = matched_by
            existing.confidence = confidence
            self.db.commit()
            self.db.refresh(existing)
            return existing

        rel = JobCompanyRelationship(
            job_id=job_id,
            company_profile_id=company_profile_id,
            matched_by=matched_by,
            confidence=confidence,
        )
        self.db.add(rel)
        self.db.commit()
        self.db.refresh(rel)
        return rel

    def auto_link_job(self, job_id: int) -> Optional[JobCompanyRelationship]:
        """Attempt to auto-link a job to a company profile by name."""
        job = self.db.get(Job, job_id)
        if not job or not job.company:
            return None

        company = self.get_or_create_company(job.company)
        return self.link_job_to_company(job_id, company.id, matched_by="auto", confidence=90.0)

    # --- Outreach Generation ---

    def generate_outreach(
        self,
        template_type: str,
        job_id: int,
        resume_id: Optional[int] = None,
        contact_id: Optional[int] = None,
        custom_context: Optional[Dict[str, Any]] = None,
        use_llm: bool = True
    ) -> Dict[str, Any]:
        """Generate an outreach email draft."""
        return self.outreach_generator.generate(
            template_type=template_type,
            job_id=job_id,
            resume_id=resume_id,
            contact_id=contact_id,
            custom_context=custom_context,
            use_llm=use_llm
        )

    def get_templates(self) -> List[Dict[str, Any]]:
        """Get available outreach templates."""
        return self.outreach_generator.get_templates()

    def save_draft(
        self,
        user_id: int,
        template_type: str,
        subject: str,
        body: str,
        job_id: Optional[int] = None,
        contact_id: Optional[int] = None,
        resume_id: Optional[int] = None,
        context_snapshot: Optional[Dict[str, Any]] = None
    ):
        """Save an outreach draft."""
        from app.models.company_intelligence import OutreachEmailDraft, DraftStatus

        draft = OutreachEmailDraft(
            user_id=user_id,
            job_id=job_id,
            company_contact_id=contact_id,
            resume_id=resume_id,
            template_type=template_type,
            subject=subject,
            body=body,
            status=DraftStatus.DRAFT.value,
            context_snapshot=context_snapshot,
        )
        self.db.add(draft)
        self.db.commit()
        self.db.refresh(draft)
        return draft

    def list_drafts(
        self,
        user_id: int,
        job_id: Optional[int] = None,
        contact_id: Optional[int] = None
    ):
        from app.models.company_intelligence import OutreachEmailDraft

        q = self.db.query(OutreachEmailDraft).filter(
            OutreachEmailDraft.user_id == user_id
        )
        if job_id:
            q = q.filter(OutreachEmailDraft.job_id == job_id)
        if contact_id:
            q = q.filter(OutreachEmailDraft.company_contact_id == contact_id)

        return q.order_by(OutreachEmailDraft.created_at.desc()).all()

    def get_draft(self, draft_id: int, user_id: int):
        """Get a specific draft by ID."""
        from app.models.company_intelligence import OutreachEmailDraft

        return self.db.query(OutreachEmailDraft).filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == user_id
        ).first()

    def update_draft(self, draft_id: int, user_id: int, **updates):
        from app.models.company_intelligence import OutreachEmailDraft

        draft = self.db.query(OutreachEmailDraft).filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == user_id
        ).first()

        if not draft:
            return None

        for key, value in updates.items():
            if hasattr(draft, key):
                setattr(draft, key, value)

        self.db.commit()
        self.db.refresh(draft)
        return draft

    def delete_draft(self, draft_id: int, user_id: int) -> bool:
        from app.models.company_intelligence import OutreachEmailDraft

        draft = self.db.query(OutreachEmailDraft).filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == user_id
        ).first()

        if not draft:
            return False

        self.db.delete(draft)
        self.db.commit()
        return True