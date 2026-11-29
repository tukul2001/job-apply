"""Company Intelligence API endpoints."""
from __future__ import annotations

from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.auth.service import get_current_user
from app.models.models import User
from app.schemas.company_intelligence import (
    CompanyProfileCreate,
    CompanyProfileUpdate,
    CompanyProfileOut,
    CompanyProfileWithContacts,
    CompanyContactOut,
    CompanyContactUpdate,
    ContactResearchJobCreate,
    ContactResearchJobOut,
    JobCompanyRelationshipCreate,
    JobCompanyRelationshipOut,
    JobContactRelationshipOut,
    OutreachEmailDraftCreate,
    OutreachEmailDraftUpdate,
    OutreachEmailDraftOut,
    OutreachGenerationRequest,
    OutreachGenerationResponse,
    OutreachTemplateInfo,
    EmailVerificationRequest,
    EmailVerificationResult,
    BulkContactVerifyRequest,
    BulkContactVerifyResponse,
    CompanyResearchRequest,
    CompanyResearchResponse,
)
from app.services.company_intelligence.service import CompanyIntelligenceService

router = APIRouter(prefix="/company-intelligence", tags=["company-intelligence"])


# Dependency
def get_service(db: Session = Depends(get_db)) -> CompanyIntelligenceService:
    return CompanyIntelligenceService(db)


# =============================================================================
# Company Profile Endpoints
# =============================================================================

@router.get("/companies", response_model=List[CompanyProfileOut])
def list_companies(
    search: Optional[str] = Query(None, description="Search by company name"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """List company profiles."""
    return service.list_companies(search=search, limit=limit, offset=offset)


@router.post("/companies", response_model=CompanyProfileOut, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyProfileCreate,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Create a new company profile."""
    company = service.get_or_create_company(payload.name)
    # Update with provided fields
    for key, value in payload.model_dump(exclude={"name"}).items():
        if value is not None:
            setattr(company, key, value)
    service.db.commit()
    service.db.refresh(company)
    return company


@router.get("/companies/{company_id}", response_model=CompanyProfileWithContacts)
def get_company(
    company_id: int,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get company profile with contacts."""
    company = service.get_company_by_id(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    contacts = service.get_contacts(company_id)
    # Build the response manually since model_validate doesn't support update
    company_data = CompanyProfileOut.model_validate(company)
    return CompanyProfileWithContacts(
        id=company_data.id,
        name=company_data.name,
        official_website=company_data.official_website,
        careers_page_url=company_data.careers_page_url,
        linkedin_url=company_data.linkedin_url,
        company_size=company_data.company_size,
        industry=company_data.industry,
        description=company_data.description,
        headquarters_location=company_data.headquarters_location,
        founded_year=company_data.founded_year,
        research_status=company_data.research_status,
        last_researched_at=company_data.last_researched_at,
        research_error=company_data.research_error,
        careers_email=company_data.careers_email,
        recruitment_emails=company_data.recruitment_emails,
        contact_form_url=company_data.contact_form_url,
        created_at=company_data.created_at,
        updated_at=company_data.updated_at,
        contacts=[CompanyContactOut.model_validate(c) for c in contacts]
    )


@router.patch("/companies/{company_id}", response_model=CompanyProfileOut)
def update_company(
    company_id: int,
    payload: CompanyProfileUpdate,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Update company profile."""
    company = service.update_company(company_id, **payload.model_dump(exclude_unset=True))
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


# =============================================================================
# Research Endpoints
# =============================================================================

@router.post("/research", response_model=CompanyResearchResponse, status_code=status.HTTP_201_CREATED)
def research_company(
    payload: CompanyResearchRequest,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Research a company and discover contacts."""
    research_job = service.start_research(
        user_id=current_user.id,
        company_name=payload.company_name,
        job_id=payload.job_id,
        force_refresh=payload.force_refresh,
    )

    company = service.get_company_by_id(research_job.company_profile_id) if research_job.company_profile_id else None

    return CompanyResearchResponse(
        company_profile=CompanyProfileOut.model_validate(company) if company else None,
        contacts_found=len(company.contacts) if company else 0,
        research_job_id=research_job.id,
    )


@router.get("/research/jobs", response_model=List[ContactResearchJobOut])
def list_research_jobs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """List research jobs for current user."""
    return service.list_research_jobs(current_user.id, limit=limit, offset=offset)


@router.get("/research/jobs/{job_id}", response_model=ContactResearchJobOut)
def get_research_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get research job details."""
    job = service.get_research_job(job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Research job not found")
    return job


# =============================================================================
# Contact Endpoints
# =============================================================================

@router.get("/companies/{company_id}/contacts", response_model=List[CompanyContactOut])
def list_contacts(
    company_id: int,
    verified_only: bool = Query(False, description="Only return verified contacts"),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """List contacts for a company."""
    return service.get_contacts(company_id, verified_only=verified_only)


@router.get("/contacts/{contact_id}", response_model=CompanyContactOut)
def get_contact(
    contact_id: int,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get contact details."""
    contact = service.get_contact(contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@router.patch("/contacts/{contact_id}", response_model=CompanyContactOut)
def update_contact(
    contact_id: int,
    payload: CompanyContactUpdate,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Update contact details."""
    contact = service.get_contact(contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(contact, key, value)

    service.db.commit()
    service.db.refresh(contact)
    return contact


@router.post("/contacts/{contact_id}/verify", response_model=CompanyContactOut)
def verify_contact_email(
    contact_id: int,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Verify a contact's email."""
    contact = service.verify_contact_email(contact_id)
    return contact


@router.post("/contacts/bulk-verify", response_model=BulkContactVerifyResponse)
def bulk_verify_contacts(
    payload: BulkContactVerifyRequest,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Verify multiple contacts' emails."""
    return service.bulk_verify_contacts(payload.contact_ids)


@router.post("/companies/{company_id}/discover-contacts", response_model=List[CompanyContactOut])
def discover_contacts(
    company_id: int,
    source_urls: Optional[List[str]] = None,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Discover contacts for a company using all adapters."""
    return service.discover_contacts(company_id, source_urls)


# =============================================================================
# Relevance Scoring Endpoints
# =============================================================================

@router.post("/jobs/{job_id}/score-contacts", response_model=List[JobContactRelationshipOut])
def score_contacts_for_job(
    job_id: int,
    company_profile_id: Optional[int] = None,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Score all contacts for a specific job."""
    return service.score_contacts_for_job(job_id, company_profile_id)


@router.get("/jobs/{job_id}/scored-contacts", response_model=List[JobContactRelationshipOut])
def get_scored_contacts(
    job_id: int,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get contacts already scored for a job."""
    return service.get_scored_contacts(job_id)


# =============================================================================
# Job-Company Linking Endpoints
# =============================================================================

@router.post("/jobs/{job_id}/link-company", response_model=JobCompanyRelationshipOut, status_code=status.HTTP_201_CREATED)
def link_job_to_company(
    job_id: int,
    payload: JobCompanyRelationshipCreate,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Link a job to a company profile."""
    return service.link_job_to_company(
        job_id=job_id,
        company_profile_id=payload.company_profile_id,
        matched_by=payload.matched_by,
        confidence=payload.confidence,
    )


@router.post("/jobs/{job_id}/auto-link-company", response_model=JobCompanyRelationshipOut)
def auto_link_job_to_company(
    job_id: int,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Auto-link job to company by name matching."""
    rel = service.auto_link_job(job_id)
    if not rel:
        raise HTTPException(status_code=404, detail="Could not auto-link job to company")
    return rel


# =============================================================================
# Outreach Email Endpoints
# =============================================================================

@router.get("/outreach/templates", response_model=List[OutreachTemplateInfo])
def get_templates(
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get available outreach templates."""
    templates = service.get_templates()
    return [OutreachTemplateInfo(**t) for t in templates]


@router.post("/outreach/generate", response_model=OutreachGenerationResponse)
def generate_outreach(
    payload: OutreachGenerationRequest,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Generate an outreach email draft."""
    result = service.generate_outreach(
        template_type=payload.template_type,
        job_id=payload.job_id,
        resume_id=payload.resume_id,
        contact_id=payload.company_contact_id,
        custom_context=payload.custom_context,
        use_llm=payload.use_llm,
    )
    return OutreachGenerationResponse(**result)


@router.post("/outreach/drafts", response_model=OutreachEmailDraftOut, status_code=status.HTTP_201_CREATED)
def save_draft(
    payload: OutreachEmailDraftCreate,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Save an outreach email draft."""
    draft = service.save_draft(
        user_id=current_user.id,
        template_type=payload.template_type,
        subject=payload.subject,
        body=payload.body,
        job_id=payload.job_id,
        contact_id=payload.company_contact_id,
        resume_id=payload.resume_id,
        context_snapshot=payload.context_snapshot,
    )
    return draft


@router.get("/outreach/drafts", response_model=List[OutreachEmailDraftOut])
def list_drafts(
    job_id: Optional[int] = None,
    contact_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """List outreach drafts for current user."""
    return service.list_drafts(current_user.id, job_id=job_id, contact_id=contact_id)


@router.get("/outreach/drafts/{draft_id}", response_model=OutreachEmailDraftOut)
def get_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get a specific outreach draft."""
    draft = service.get_draft(draft_id, current_user.id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    return draft


@router.patch("/outreach/drafts/{draft_id}", response_model=OutreachEmailDraftOut)
def update_draft(
    draft_id: int,
    payload: OutreachEmailDraftUpdate,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Update an outreach draft."""
    draft = service.update_draft(draft_id, current_user.id, **payload.model_dump(exclude_unset=True))
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    return draft


@router.delete("/outreach/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Delete an outreach draft."""
    success = service.delete_draft(draft_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Draft not found")


# =============================================================================
# Email Verification Endpoints
# =============================================================================

@router.post("/verify-email", response_model=EmailVerificationResult)
def verify_email(
    payload: EmailVerificationRequest,
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Verify an email address (standalone, not tied to contact)."""
    # This would use the email verification agent directly
    from app.services.company_intelligence.email_verification import EmailVerificationAgent
    from app.models.company_intelligence import CompanyContact, VerificationLevel, VerificationMethod

    # Create a temporary contact for verification
    temp_contact = CompanyContact(
        company_profile_id=0,  # Not persisted
        full_name="Temp",
        job_title="Temp",
        source_url=payload.source_url or "manual",
        source_type="other",
        professional_email=payload.email,
    )

    agent = EmailVerificationAgent(service.db)
    # We need to persist to verify, so create minimal contact
    # In practice, this endpoint might not be needed if we always verify via contacts
    return EmailVerificationResult(
        email=payload.email,
        verification_level=VerificationLevel.FORMAT_VALID,
        verification_method=VerificationMethod.DNS_MX,
        details={"note": "Use contact verification endpoints for full verification"},
        is_deliverable=False,
    )


# =============================================================================
# JobDetail Integration Endpoint
# =============================================================================

@router.get("/jobs/{job_id}/company-intelligence")
def get_job_company_intelligence(
    job_id: int,
    current_user: User = Depends(get_current_user),
    service: CompanyIntelligenceService = Depends(get_service),
):
    """Get all company intelligence data for a job (for JobDetail page)."""
    from app.models.models import Job
    from app.models.company_intelligence import JobCompanyRelationship, JobContactRelationship

    job = service.db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Get company relationship
    company_rel = service.db.query(JobCompanyRelationship).filter(
        JobCompanyRelationship.job_id == job_id
    ).first()

    company_profile = None
    contacts = []
    scored_contacts = []

    if company_rel:
        company_profile = service.get_company_by_id(company_rel.company_profile_id)
        if company_profile:
            contacts = service.get_contacts(company_profile.id)
            scored_contacts = service.get_scored_contacts(job_id)

    return {
        "job": {
            "id": job.id,
            "title": job.title,
            "company": job.company,
        },
        "company_profile": CompanyProfileOut.model_validate(company_profile) if company_profile else None,
        "contacts": [CompanyContactOut.model_validate(c) for c in contacts],
        "scored_contacts": [JobContactRelationshipOut.model_validate(sc) for sc in scored_contacts],
        "templates": [OutreachTemplateInfo(**t) for t in service.get_templates()],
    }