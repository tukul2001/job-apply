"""Tests for Company Intelligence module."""
import pytest
from datetime import datetime, timezone
from typing import Dict, Any, List
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.ai.llm import Result
from app.models.company_intelligence import (
    CompanyProfile,
    CompanyContact,
    JobCompanyRelationship,
    JobContactRelationship,
    ContactResearchJob,
    ContactSource,
    ContactVerificationHistory,
    OutreachEmailDraft,
    RecruiterProfile,
    VerificationLevel,
    VerificationMethod,
    ContactSourceType,
    ResearchStatus,
    SeniorityLevel,
    CompanySize,
    OutreachTemplateType,
    DraftStatus,
)
from app.models.models import Job, User, CandidateProfile
from app.models.resume import Resume, ResumeStatus
from app.schemas.company_intelligence import (
    CompanyProfileCreate,
    CompanyProfileUpdate,
    CompanyContactCreate,
    JobCompanyRelationshipCreate,
    OutreachEmailDraftCreate,
    ContactResearchJobCreate,
    OutreachGenerationRequest,
)
from app.services.company_intelligence.service import CompanyIntelligenceService
from app.services.company_intelligence.research_agent import CompanyResearchAgent
from app.services.company_intelligence.contact_discovery import (
    HRContactDiscoveryAgent,
    CareersPageAdapter,
    CompanyWebsiteAdapter,
    LinkedInAdapter,
    PublicDirectoryAdapter,
    AdapterRegistry,
)
from app.services.company_intelligence.email_verification import EmailVerificationAgent
from app.services.company_intelligence.relevance_scoring import ContactRelevanceScorer
from app.services.company_intelligence.outreach_generator import OutreachEmailGenerator
from tests.utils import assert_response_ok, create_test_user


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def test_user(db_session):
    """Create a test user."""
    user = User(email="ci_test@test.dev", hashed_password="testpass123")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_job(db_session, test_user):
    """Create a test job."""
    job = Job(
        title="Senior Python Engineer",
        company="TechCorp Inc",
        location="San Francisco, CA",
        description="We are looking for a Senior Python Engineer with 5+ years experience in FastAPI, PostgreSQL, and AWS. Must have experience with microservices and CI/CD pipelines.",
        salary_range="$150,000 - $200,000",
        remote=True,
        external_id="test_job_123",
        source="test",
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


@pytest.fixture
def test_company(db_session):
    """Create a test company profile."""
    company = CompanyProfile(
        name="TechCorp Inc",
        official_website="https://techcorp.com",
        careers_page_url="https://techcorp.com/careers",
        company_size=CompanySize.SIZE_501_1000.value,
        industry="Technology",
        description="A leading technology company",
        headquarters_location="San Francisco, CA",
        founded_year=2010,
        research_status=ResearchStatus.COMPLETED.value,
    )
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)
    return company


@pytest.fixture
def test_contact(db_session, test_company):
    """Create a test company contact."""
    contact = CompanyContact(
        company_profile_id=test_company.id,
        full_name="Jane Smith",
        job_title="Senior Technical Recruiter",
        department="Talent Acquisition",
        seniority_level=SeniorityLevel.SENIOR.value,
        professional_email="jane.smith@techcorp.com",
        email_verification_status=VerificationLevel.SOURCE_VERIFIED.value,
        is_verified=True,
        linkedin_url="https://linkedin.com/in/janesmith",
        source_url="https://techcorp.com/careers",
        source_type=ContactSourceType.CAREERS_PAGE.value,
        confidence_score=90.0,
    )
    db_session.add(contact)
    db_session.commit()
    db_session.refresh(contact)
    return contact


@pytest.fixture
def test_candidate_profile(db_session, test_user):
    """Create a test candidate profile."""
    profile = CandidateProfile(
        user_id=test_user.id,
        skills=["Python", "FastAPI", "PostgreSQL", "AWS", "Docker", "Kubernetes"],
        experience_years=7.0,
        education_level="bachelor",
        location_preference="San Francisco, CA",
        remote_preference=True,
        target_roles=["Senior Backend Engineer", "Staff Engineer"],
        summary="Experienced backend engineer with 7 years building scalable systems",
    )
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(profile)
    return profile


@pytest.fixture
def test_resume(db_session, test_user, test_candidate_profile):
    """Create a test resume."""
    resume = Resume(
        user_id=test_user.id,
        title="John Doe - Senior Backend Engineer",
        filename="resume.pdf",
        file_path="resumes/resume.pdf",
        file_size=1024,
        parsed_text="John Doe\nSenior Backend Engineer\n7 years experience\nPython, FastAPI, PostgreSQL, AWS, Docker, Kubernetes\nBuilt microservices at ScaleCorp\nLed team of 5 engineers",
        parsed_skills=["Python", "FastAPI", "PostgreSQL", "AWS", "Docker", "Kubernetes"],
        status=ResumeStatus.PUBLISHED.value,
    )
    db_session.add(resume)
    db_session.commit()
    db_session.refresh(resume)
    return resume


@pytest.fixture
def service(db_session):
    """Create a CompanyIntelligenceService instance."""
    return CompanyIntelligenceService(db_session)


# =============================================================================
# Company Profile CRUD Tests
# =============================================================================

class TestCompanyProfileCRUD:
    """Test CompanyProfile CRUD operations."""

    def test_get_or_create_company_new(self, service):
        """Test creating a new company profile."""
        company = service.get_or_create_company("New Company Inc")

        assert company is not None
        assert company.name == "New Company Inc"
        assert company.id is not None
        assert company.research_status == ResearchStatus.PENDING.value

    def test_get_or_create_company_existing(self, service, test_company):
        """Test getting existing company (case-insensitive)."""
        company = service.get_or_create_company("techcorp inc")

        assert company is not None
        assert company.id == test_company.id
        assert company.name == "TechCorp Inc"

    def test_get_company_by_id(self, service, test_company):
        """Test getting company by ID."""
        company = service.get_company_by_id(test_company.id)

        assert company is not None
        assert company.id == test_company.id

    def test_get_company_by_id_not_found(self, service):
        """Test getting non-existent company by ID."""
        company = service.get_company_by_id(99999)

        assert company is None

    def test_list_companies(self, service, test_company):
        """Test listing companies."""
        companies = service.list_companies()

        assert len(companies) >= 1
        assert any(c.id == test_company.id for c in companies)

    def test_list_companies_with_search(self, service, test_company):
        """Test listing companies with search filter."""
        companies = service.list_companies(search="TechCorp")

        assert len(companies) >= 1
        assert any(c.id == test_company.id for c in companies)

        companies = service.list_companies(search="NonExistent")
        assert len(companies) == 0

    def test_list_companies_pagination(self, service, test_company):
        """Test listing companies with pagination."""
        companies = service.list_companies(limit=1, offset=0)
        assert len(companies) <= 1

    def test_update_company(self, service, test_company):
        """Test updating company profile."""
        updated = service.update_company(
            test_company.id,
            industry="Updated Industry",
            company_size=CompanySize.SIZE_1001_5000.value,
            description="Updated description",
        )

        assert updated is not None
        assert updated.industry == "Updated Industry"
        assert updated.company_size == CompanySize.SIZE_1001_5000.value
        assert updated.description == "Updated description"

    def test_update_company_not_found(self, service):
        """Test updating non-existent company."""
        updated = service.update_company(99999, industry="Test")
        assert updated is None


# =============================================================================
# Research Job Lifecycle Tests
# =============================================================================

class TestResearchJobLifecycle:
    """Test ContactResearchJob lifecycle."""

    def test_start_research_new_company(self, service, test_user):
        """Test starting research for a new company."""
        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai, \
             patch('app.services.company_intelligence.research_agent.run_browser') as mock_browser:
            # Mock browser to return success
            mock_browser.return_value = {"status": "FILLED_READY_FOR_HUMAN", "html": "<html></html>"}
            mock_ai.return_value = Result(value="https://newcompany.com", source="deterministic")

            research_job = service.start_research(
                user_id=test_user.id,
                company_name="Research Target Corp",
                force_refresh=True,
            )

            assert research_job is not None
            assert research_job.user_id == test_user.id
            assert research_job.company_name == "Research Target Corp"
            assert research_job.status == ResearchStatus.COMPLETED.value
            assert research_job.company_profile_id is not None
            assert research_job.completed_at is not None

    def test_start_research_existing_completed(self, service, test_user, test_company):
        """Test starting research when company already researched."""
        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai, \
             patch('app.services.company_intelligence.research_agent.run_browser') as mock_browser:
            mock_browser.return_value = {"status": "FILLED_READY_FOR_HUMAN", "html": "<html></html>"}
            mock_ai.return_value = Result(value="https://newcompany.com", source="deterministic")

            # First research
            job1 = service.start_research(
                user_id=test_user.id,
                company_name=test_company.name,
                force_refresh=True,
            )
            assert job1.status == ResearchStatus.COMPLETED.value

            # Second research without force_refresh should return cached
            job2 = service.start_research(
                user_id=test_user.id,
                company_name=test_company.name,
                force_refresh=False,
            )

            # Should return the same completed job
            assert job2.id == job1.id

    def test_start_research_with_job_id(self, service, test_user, test_job):
        """Test starting research linked to a job."""
        research_job = service.start_research(
            user_id=test_user.id,
            company_name="Job Linked Corp",
            job_id=test_job.id,
        )

        assert research_job.job_id == test_job.id

    def test_get_research_job(self, service, test_user):
        """Test getting research job by ID."""
        research_job = service.start_research(
            user_id=test_user.id,
            company_name="Get Job Corp",
        )

        retrieved = service.get_research_job(research_job.id)

        assert retrieved is not None
        assert retrieved.id == research_job.id

    def test_list_research_jobs(self, service, test_user):
        """Test listing research jobs for a user."""
        service.start_research(user_id=test_user.id, company_name="List Corp 1")
        service.start_research(user_id=test_user.id, company_name="List Corp 2")

        jobs = service.list_research_jobs(test_user.id)

        assert len(jobs) >= 2


# =============================================================================
# Contact Discovery Tests
# =============================================================================

class TestContactDiscovery:
    """Test HRContactDiscoveryAgent and adapters."""

    @pytest.mark.asyncio
    async def test_careers_page_adapter(self, db_session, test_company):
        """Test CareersPageAdapter."""
        adapter = CareersPageAdapter(db_session)

        with patch.object(adapter, '_run_ai') as mock_ai:
            mock_ai.return_value = Result(value='[{"full_name": "Recruiter One", "job_title": "Technical Recruiter", "department": "Talent", "email": "recruiter@techcorp.com", "linkedin_url": "https://linkedin.com/in/recruiter1", "confidence": 85}]', source="deterministic")

            contacts = adapter.discover(test_company)

            assert len(contacts) == 1
            assert contacts[0]["full_name"] == "Recruiter One"
            assert contacts[0]["job_title"] == "Technical Recruiter"
            assert contacts[0]["source_url"] == test_company.careers_page_url

    @pytest.mark.asyncio
    async def test_company_website_adapter(self, db_session, test_company):
        """Test CompanyWebsiteAdapter."""
        adapter = CompanyWebsiteAdapter(db_session)

        with patch.object(adapter, '_run_ai') as mock_ai:
            mock_ai.return_value = Result(value='[{"full_name": "HR Manager", "job_title": "HR Business Partner", "department": "People Operations", "email": "hr@techcorp.com", "confidence": 80}]', source="deterministic")

            contacts = adapter.discover(test_company)

            assert len(contacts) >= 1

    @pytest.mark.asyncio
    async def test_linkedin_adapter(self, db_session, test_company):
        """Test LinkedInAdapter returns instructions."""
        adapter = LinkedInAdapter(db_session)

        with patch.object(adapter, '_run_ai') as mock_ai:
            mock_ai.return_value = Result(value='{"instructions": "Search LinkedIn", "search_url": "https://linkedin.com/...", "tips": ["tip1"]}', source="deterministic")

            result = adapter.discover(test_company)

            assert len(result) == 1
            assert "instructions" in result[0]
            assert "search_url" in result[0]

    @pytest.mark.asyncio
    async def test_public_directory_adapter(self, db_session, test_company):
        """Test PublicDirectoryAdapter."""
        adapter = PublicDirectoryAdapter(db_session)

        with patch.object(adapter, '_run_ai') as mock_ai:
            mock_ai.return_value = Result(value='{"strategies": [{"name": "Google", "url": "https://google.com", "description": "Search"}]}', source="deterministic")

            result = adapter.discover(test_company)

            assert len(result) >= 1

    def test_adapter_registry(self, db_session):
        """Test AdapterRegistry."""
        registry = AdapterRegistry(db_session)

        assert "careers_page" in registry.names()
        assert "company_website" in registry.names()
        assert "linkedin" in registry.names()
        assert "public_directory" in registry.names()

        careers_adapter = registry.get("careers_page")
        assert careers_adapter is not None
        assert careers_adapter.name == "careers_page"

    def test_hr_discovery_agent_discover(self, service, test_company):
        """Test HRContactDiscoveryAgent.discover()."""
        with patch.object(service.contact_discovery.registry, 'all') as mock_all:
            mock_adapter = MagicMock()
            mock_adapter.discover.return_value = [
                {
                    "full_name": "Discovered Recruiter",
                    "job_title": "Senior Recruiter",
                    "department": "Engineering Recruiting",
                    "email": "discovered@techcorp.com",
                    "linkedin_url": "https://linkedin.com/in/discovered",
                    "confidence": 90,
                    "source_url": "https://techcorp.com/careers",
                }
            ]
            mock_adapter.source_type = ContactSourceType.CAREERS_PAGE
            mock_all.return_value = [mock_adapter]

            contacts = service.discover_contacts(test_company.id)

            assert len(contacts) == 1
            assert contacts[0].full_name == "Discovered Recruiter"
            assert contacts[0].professional_email == "discovered@techcorp.com"

    def test_get_contacts(self, service, test_company, test_contact):
        """Test getting contacts for a company."""
        contacts = service.get_contacts(test_company.id)

        assert len(contacts) == 1
        assert contacts[0].id == test_contact.id

    def test_get_contacts_verified_only(self, service, test_company, test_contact):
        """Test getting only verified contacts."""
        # Create unverified contact
        unverified = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Unverified Person",
            job_title="Recruiter",
            professional_email="unverified@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
            confidence_score=50,
            email_verification_status=VerificationLevel.UNVERIFIED.value,
            is_verified=False,
        )
        service.db.add(unverified)
        service.db.commit()

        verified_contacts = service.get_contacts(test_company.id, verified_only=True)
        all_contacts = service.get_contacts(test_company.id, verified_only=False)

        assert len(verified_contacts) == 1
        assert verified_contacts[0].id == test_contact.id
        assert len(all_contacts) == 2

    def test_get_contact(self, service, test_contact):
        """Test getting single contact."""
        contact = service.get_contact(test_contact.id)

        assert contact is not None
        assert contact.id == test_contact.id

    def test_get_contact_not_found(self, service):
        """Test getting non-existent contact."""
        contact = service.get_contact(99999)
        assert contact is None


# =============================================================================
# Email Verification Tests
# =============================================================================

class TestEmailVerification:
    """Test EmailVerificationAgent with 7-level hierarchy."""

    def test_verify_no_email(self, service, test_company):
        """Test verification with no email."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="No Email Person",
            job_title="Recruiter",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
            professional_email=None,
        )
        service.db.add(contact)
        service.db.commit()

        verified = service.verify_contact_email(contact.id)

        assert verified.email_verification_status == VerificationLevel.UNVERIFIED.value

    def test_verify_invalid_syntax(self, service, test_company):
        """Test verification with invalid email syntax."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Invalid Email",
            job_title="Recruiter",
            professional_email="not-an-email",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        service.db.add(contact)
        service.db.commit()

        verified = service.verify_contact_email(contact.id)

        assert verified.email_verification_status == VerificationLevel.INVALID.value

    def test_verify_source_verified_preserved(self, service, test_contact):
        """Test that SOURCE_VERIFIED status is preserved."""
        verified = service.verify_contact_email(test_contact.id)

        assert verified.email_verification_status == VerificationLevel.SOURCE_VERIFIED.value
        assert verified.is_verified is True

    def test_verify_pattern_inferred(self, service, test_company):
        """Test marking email as pattern-inferred."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Pattern User",
            job_title="Recruiter",
            professional_email="first.last@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
            verification_details={"pattern_inferred": True, "pattern": "first.last"},
        )
        service.db.add(contact)
        service.db.commit()

        agent = EmailVerificationAgent(service.db)
        verified = agent.verify_pattern_inferred(contact, "first.last")

        assert verified.email_verification_status == VerificationLevel.MAILBOX_UNCONFIRMED.value
        assert verified.verification_details["pattern"] == "first.last"

    def test_verify_delivery_confirmed(self, service, test_company):
        """Test marking email as delivery confirmed."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Delivery Confirmed",
            job_title="Recruiter",
            professional_email="confirmed@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        service.db.add(contact)
        service.db.commit()

        agent = EmailVerificationAgent(service.db)
        verified = agent.mark_delivery_confirmed(contact, "user_confirmed")

        assert verified.email_verification_status == VerificationLevel.DELIVERY_CONFIRMED.value
        assert verified.is_verified is True

    def test_verify_mark_invalid(self, service, test_company):
        """Test marking email as invalid."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Invalid Mark",
            job_title="Recruiter",
            professional_email="invalid@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        service.db.add(contact)
        service.db.commit()

        agent = EmailVerificationAgent(service.db)
        verified = agent.mark_invalid(contact, "bounced")

        assert verified.email_verification_status == VerificationLevel.INVALID.value
        assert verified.is_verified is False

    def test_bulk_verify_contacts(self, service, test_company):
        """Test bulk verification."""
        contacts = []
        for i in range(3):
            c = CompanyContact(
                company_profile_id=test_company.id,
                full_name=f"Bulk Contact {i}",
                job_title="Recruiter",
                professional_email=f"bulk{i}@techcorp.com",
                source_url="https://techcorp.com",
                source_type=ContactSourceType.COMPANY_WEBSITE.value,
            )
            service.db.add(c)
            contacts.append(c)
        service.db.commit()

        result = service.bulk_verify_contacts([c.id for c in contacts])

        assert "results" in result
        assert "summary" in result
        assert len(result["results"]) == 3


# =============================================================================
# Relevance Scoring Tests
# =============================================================================

class TestRelevanceScoring:
    """Test ContactRelevanceScorer."""

    def test_score_contacts_for_job(self, service, test_job, test_company, test_contact):
        """Test scoring contacts for a job."""
        # Link job to company
        service.link_job_to_company(test_job.id, test_company.id)

        scored = service.score_contacts_for_job(test_job.id)

        assert len(scored) == 1
        assert scored[0].job_id == test_job.id
        assert scored[0].company_contact_id == test_contact.id
        assert scored[0].relevance_score > 0
        assert scored[0].is_primary_contact is True

    def test_score_contacts_seniority_match(self, service, test_job, test_company):
        """Test scoring with seniority match."""
        # Create senior contact for senior job
        senior_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Senior Recruiter",
            job_title="Senior Technical Recruiter",
            department="Engineering",
            seniority_level=SeniorityLevel.SENIOR.value,
            professional_email="senior@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            confidence_score=80,
        )
        service.db.add(senior_contact)

        # Create junior contact
        junior_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Junior Recruiter",
            job_title="Junior Recruiter",
            department="Engineering",
            seniority_level=SeniorityLevel.JUNIOR.value,
            professional_email="junior@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            confidence_score=80,
        )
        service.db.add(junior_contact)
        service.db.commit()

        service.link_job_to_company(test_job.id, test_company.id)
        scored = service.score_contacts_for_job(test_job.id)

        # Senior contact should score higher for senior job
        senior_score = next(s for s in scored if s.company_contact_id == senior_contact.id)
        junior_score = next(s for s in scored if s.company_contact_id == junior_contact.id)

        assert senior_score.relevance_score > junior_score.relevance_score

    def test_score_contacts_department_relevance(self, service, test_job, test_company):
        """Test scoring with department relevance."""
        # HR/Recruiting contact (should score high)
        hr_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="HR Recruiter",
            job_title="Technical Recruiter",
            department="Talent Acquisition",
            seniority_level=SeniorityLevel.MID.value,
            professional_email="hr@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            confidence_score=80,
        )
        service.db.add(hr_contact)

        # Engineering contact (lower relevance for recruiting role)
        eng_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Engineering Lead",
            job_title="Engineering Manager",
            department="Engineering",
            seniority_level=SeniorityLevel.DIRECTOR.value,
            professional_email="eng@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
            confidence_score=80,
        )
        service.db.add(eng_contact)
        service.db.commit()

        service.link_job_to_company(test_job.id, test_company.id)
        scored = service.score_contacts_for_job(test_job.id)

        hr_score = next(s for s in scored if s.company_contact_id == hr_contact.id)
        eng_score = next(s for s in scored if s.company_contact_id == eng_contact.id)

        # HR contact should score higher for recruiting relevance
        assert hr_score.relevance_score > eng_score.relevance_score

    def test_score_contacts_verification_bonus(self, service, test_job, test_company):
        """Test scoring with verification bonus."""
        verified_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Verified Recruiter",
            job_title="Technical Recruiter",
            department="Talent Acquisition",
            seniority_level=SeniorityLevel.MID.value,
            professional_email="verified@techcorp.com",
            email_verification_status=VerificationLevel.SOURCE_VERIFIED.value,
            is_verified=True,
            source_url="https://techcorp.com",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            confidence_score=80,
        )
        service.db.add(verified_contact)

        unverified_contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Unverified Recruiter",
            job_title="Technical Recruiter",
            department="Talent Acquisition",
            seniority_level=SeniorityLevel.MID.value,
            professional_email="unverified@techcorp.com",
            email_verification_status=VerificationLevel.UNVERIFIED.value,
            is_verified=False,
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
            confidence_score=80,
        )
        service.db.add(unverified_contact)
        service.db.commit()

        service.link_job_to_company(test_job.id, test_company.id)
        scored = service.score_contacts_for_job(test_job.id)

        verified_score = next(s for s in scored if s.company_contact_id == verified_contact.id)
        unverified_score = next(s for s in scored if s.company_contact_id == unverified_contact.id)

        assert verified_score.relevance_score > unverified_score.relevance_score

    def test_get_scored_contacts(self, service, test_job, test_company, test_contact):
        """Test getting already scored contacts."""
        service.link_job_to_company(test_job.id, test_company.id)
        service.score_contacts_for_job(test_job.id)

        scored = service.get_scored_contacts(test_job.id)

        assert len(scored) == 1
        assert scored[0].job_id == test_job.id


# =============================================================================
# Job-Company Linking Tests
# =============================================================================

class TestJobCompanyLinking:
    """Test job-company linking operations."""

    def test_link_job_to_company(self, service, test_job, test_company):
        """Test manual job-company linking."""
        rel = service.link_job_to_company(
            job_id=test_job.id,
            company_profile_id=test_company.id,
            matched_by="manual",
            confidence=95.0,
        )

        assert rel is not None
        assert rel.job_id == test_job.id
        assert rel.company_profile_id == test_company.id
        assert rel.matched_by == "manual"
        assert rel.confidence == 95.0

    def test_link_job_to_company_update_existing(self, service, test_job, test_company):
        """Test updating existing job-company link."""
        # Create initial link
        rel1 = service.link_job_to_company(test_job.id, test_company.id, "auto", 80.0)

        # Update with manual link
        rel2 = service.link_job_to_company(test_job.id, test_company.id, "manual", 95.0)

        assert rel2.id == rel1.id
        assert rel2.matched_by == "manual"
        assert rel2.confidence == 95.0

    def test_auto_link_job(self, service, test_job):
        """Test auto-linking job to company by name."""
        rel = service.auto_link_job(test_job.id)

        assert rel is not None
        assert rel.job_id == test_job.id
        assert rel.matched_by == "auto"
        assert rel.confidence == 90.0
        assert rel.company_profile.name == "TechCorp Inc"

    def test_auto_link_job_no_company(self, service, db_session):
        """Test auto-linking job with no company name."""
        job = Job(
            title="Test Job",
            company="",  # No company
            location="Remote",
            description="Test",
            external_id="no_company_job",
            source="test",
        )
        db_session.add(job)
        db_session.commit()

        rel = service.auto_link_job(job.id)

        assert rel is None


# =============================================================================
# Outreach Generation Tests
# =============================================================================

class TestOutreachGeneration:
    """Test OutreachEmailGenerator with templates."""

    def test_get_templates(self, service):
        """Test getting available templates."""
        templates = service.get_templates()

        assert len(templates) == 7  # All template types
        template_types = [t["template_type"] for t in templates]
        assert "application_intro" in template_types
        assert "resume_share" in template_types
        assert "follow_up" in template_types
        assert "connection_request" in template_types
        assert "interview_followup" in template_types
        assert "referral_request" in template_types
        assert "hiring_manager_intro" in template_types

        # Check template structure
        for t in templates:
            assert "name" in t
            assert "description" in t
            assert "use_case" in t
            assert "required_fields" in t
            assert "optional_fields" in t

    def test_generate_application_intro_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating application intro email (deterministic)."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,  # Force deterministic
        )

        assert result["source"] == "deterministic"
        assert result["template_type"] == OutreachTemplateType.APPLICATION_INTRO.value
        assert "subject" in result
        assert "body" in result
        assert "John Doe" in result["body"]
        assert "Senior Python Engineer" in result["body"]
        assert "TechCorp Inc" in result["body"]

    def test_generate_resume_share_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating resume share email."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.RESUME_SHARE.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "subject" in result
        assert "body" in result
        assert "John Doe" in result["body"]

    def test_generate_follow_up_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating follow-up email."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.FOLLOW_UP.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "subject" in result
        assert "body" in result

    def test_generate_connection_request_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating LinkedIn connection request."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.CONNECTION_REQUEST.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert len(result["body"]) <= 300  # LinkedIn character limit

    def test_generate_interview_followup_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating interview follow-up email."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.INTERVIEW_FOLLOWUP.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "subject" in result
        assert "body" in result

    def test_generate_referral_request_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating referral request email."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.REFERRAL_REQUEST.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "subject" in result
        assert "body" in result

    def test_generate_hiring_manager_intro_deterministic(self, service, test_job, test_candidate_profile, test_resume, test_contact):
        """Test generating hiring manager intro email."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.HIRING_MANAGER_INTRO.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=test_contact.id,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "subject" in result
        assert "body" in result

    def test_generate_without_contact(self, service, test_job, test_candidate_profile, test_resume):
        """Test generating email without specific contact."""
        result = service.generate_outreach(
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            job_id=test_job.id,
            resume_id=test_resume.id,
            contact_id=None,
            use_llm=False,
        )

        assert result["source"] == "deterministic"
        assert "Hiring Team" in result["body"] or "Dear" in result["body"]

    def test_generate_invalid_template(self, service, test_job):
        """Test generating with invalid template type."""
        with pytest.raises(ValueError, match="Unknown template type"):
            service.generate_outreach(
                template_type="invalid_template",
                job_id=test_job.id,
                use_llm=False,
            )


# =============================================================================
# Draft Management Tests
# =============================================================================

class TestDraftManagement:
    """Test outreach draft CRUD operations."""

    def test_save_draft(self, service, test_user, test_job, test_contact, test_resume):
        """Test saving a draft."""
        draft = service.save_draft(
            user_id=test_user.id,
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            subject="Test Subject",
            body="Test body content",
            job_id=test_job.id,
            contact_id=test_contact.id,
            resume_id=test_resume.id,
            context_snapshot={"test": "data"},
        )

        assert draft is not None
        assert draft.user_id == test_user.id
        assert draft.template_type == OutreachTemplateType.APPLICATION_INTRO.value
        assert draft.subject == "Test Subject"
        assert draft.body == "Test body content"
        assert draft.status == DraftStatus.DRAFT.value
        assert draft.context_snapshot == {"test": "data"}

    def test_list_drafts(self, service, test_user, test_job, test_contact, test_resume):
        """Test listing drafts."""
        service.save_draft(test_user.id, "application_intro", "Subject 1", "Body 1", test_job.id, test_contact.id, test_resume.id)
        service.save_draft(test_user.id, "follow_up", "Subject 2", "Body 2", test_job.id, test_contact.id, test_resume.id)

        drafts = service.list_drafts(test_user.id)

        assert len(drafts) == 2

    def test_list_drafts_filter_by_job(self, service, test_user, test_job, test_contact, test_resume, db_session):
        """Test listing drafts filtered by job."""
        # Create another job
        job2 = Job(
            title="Another Job",
            company="Other Corp",
            location="Remote",
            description="Test",
            external_id="job2",
            source="test",
        )
        db_session.add(job2)
        db_session.commit()

        service.save_draft(test_user.id, "application_intro", "Subject 1", "Body 1", test_job.id, test_contact.id, test_resume.id)
        service.save_draft(test_user.id, "follow_up", "Subject 2", "Body 2", job2.id, test_contact.id, test_resume.id)

        drafts_job1 = service.list_drafts(test_user.id, job_id=test_job.id)
        drafts_job2 = service.list_drafts(test_user.id, job_id=job2.id)

        assert len(drafts_job1) == 1
        assert len(drafts_job2) == 1
        assert drafts_job1[0].job_id == test_job.id

    def test_list_drafts_filter_by_contact(self, service, test_user, test_job, test_contact, test_resume, db_session):
        """Test listing drafts filtered by contact."""
        # Create another contact
        contact2 = CompanyContact(
            company_profile_id=test_contact.company_profile_id,
            full_name="Another Contact",
            job_title="Recruiter",
            professional_email="other@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        db_session.add(contact2)
        db_session.commit()

        service.save_draft(test_user.id, "application_intro", "Subject 1", "Body 1", test_job.id, test_contact.id, test_resume.id)
        service.save_draft(test_user.id, "follow_up", "Subject 2", "Body 2", test_job.id, contact2.id, test_resume.id)

        drafts_contact1 = service.list_drafts(test_user.id, contact_id=test_contact.id)
        drafts_contact2 = service.list_drafts(test_user.id, contact_id=contact2.id)

        assert len(drafts_contact1) == 1
        assert len(drafts_contact2) == 1

    def test_update_draft(self, service, test_user, test_job, test_contact, test_resume):
        """Test updating a draft."""
        draft = service.save_draft(test_user.id, "application_intro", "Original Subject", "Original Body", test_job.id, test_contact.id, test_resume.id)

        updated = service.update_draft(draft.id, test_user.id, subject="Updated Subject", body="Updated Body")

        assert updated is not None
        assert updated.subject == "Updated Subject"
        assert updated.body == "Updated Body"

    def test_update_draft_not_found(self, service, test_user):
        """Test updating non-existent draft."""
        updated = service.update_draft(99999, test_user.id, subject="New Subject")
        assert updated is None

    def test_update_draft_wrong_user(self, service, test_user, test_job, test_contact, test_resume, db_session):
        """Test updating another user's draft fails."""
        draft = service.save_draft(test_user.id, "application_intro", "Subject", "Body", test_job.id, test_contact.id, test_resume.id)

        # Create another user
        user2 = User(email="user2@test.dev", hashed_password="testpass123")
        db_session.add(user2)
        db_session.commit()

        updated = service.update_draft(draft.id, user2.id, subject="Hacked")
        assert updated is None

    def test_delete_draft(self, service, test_user, test_job, test_contact, test_resume):
        """Test deleting a draft."""
        draft = service.save_draft(test_user.id, "application_intro", "Subject", "Body", test_job.id, test_contact.id, test_resume.id)

        success = service.delete_draft(draft.id, test_user.id)

        assert success is True

        # Verify deleted
        drafts = service.list_drafts(test_user.id)
        assert len(drafts) == 0

    def test_delete_draft_not_found(self, service, test_user):
        """Test deleting non-existent draft."""
        success = service.delete_draft(99999, test_user.id)
        assert success is False


# =============================================================================
# Integration Tests for Full CompanyIntelligenceService
# =============================================================================

class TestCompanyIntelligenceServiceIntegration:
    """Integration tests for the full CompanyIntelligenceService."""

    def test_full_workflow_research_to_outreach(self, service, test_user, test_job, test_candidate_profile, test_resume, db_session):
        """Test complete workflow: research -> discover -> score -> generate outreach -> save draft."""
        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai, \
             patch('app.services.company_intelligence.research_agent.run_browser') as mock_browser:
            # Mock browser to return success
            mock_browser.return_value = {"status": "FILLED_READY_FOR_HUMAN", "html": "<html></html>"}
            mock_ai.return_value = Result(value="https://integrationtest.com", source="deterministic")

            # 1. Research company
            research_job = service.start_research(
                user_id=test_user.id,
                company_name="Integration Test Corp",
                job_id=test_job.id,
                force_refresh=True,
            )
            assert research_job.status == ResearchStatus.COMPLETED.value
            assert research_job.company_profile_id is not None

            company = service.get_company_by_id(research_job.company_profile_id)
            assert company is not None

            # 2. Discover contacts (mocked)
            with patch.object(service.contact_discovery.registry, 'all') as mock_all:
                mock_adapter = MagicMock()
                mock_adapter.discover.return_value = [
                    {
                        "full_name": "Integration Recruiter",
                        "job_title": "Senior Technical Recruiter",
                        "department": "Engineering Recruiting",
                        "email": "integration@integrationtest.com",
                        "linkedin_url": "https://linkedin.com/in/integration",
                        "confidence": 95,
                        "source_url": "https://integrationtest.com/careers",
                    }
                ]
                mock_adapter.source_type = ContactSourceType.CAREERS_PAGE
                mock_all.return_value = [mock_adapter]

                contacts = service.discover_contacts(company.id)
                assert len(contacts) == 1
                contact = contacts[0]

            # 3. Verify contact email
            verified = service.verify_contact_email(contact.id)
            assert verified.email_verification_status in [
                VerificationLevel.SOURCE_VERIFIED.value,
                VerificationLevel.DOMAIN_CHECKED.value,
                VerificationLevel.MAILBOX_UNCONFIRMED.value,
            ]

            # 4. Link job to company
            service.link_job_to_company(test_job.id, company.id, "auto", 90.0)

            # 5. Score contacts for job
            scored = service.score_contacts_for_job(test_job.id)
            assert len(scored) == 1
            assert scored[0].is_primary_contact is True

            # 6. Generate outreach
            outreach = service.generate_outreach(
                template_type=OutreachTemplateType.APPLICATION_INTRO.value,
                job_id=test_job.id,
                resume_id=test_resume.id,
                contact_id=contact.id,
                use_llm=False,
            )
            assert outreach["source"] == "deterministic"
            assert "subject" in outreach
            assert "body" in outreach

            # 7. Save draft
            draft = service.save_draft(
                user_id=test_user.id,
                template_type=OutreachTemplateType.APPLICATION_INTRO.value,
                subject=outreach["subject"],
                body=outreach["body"],
                job_id=test_job.id,
                contact_id=contact.id,
                resume_id=test_resume.id,
                context_snapshot={"company_name": company.name},
            )
            assert draft is not None
            assert draft.user_id == test_user.id

            # 8. List drafts
            drafts = service.list_drafts(test_user.id)
            assert len(drafts) == 1
            assert drafts[0].id == draft.id

    def test_research_with_existing_company(self, service, test_user, test_company):
        """Test research reuses existing company profile."""
        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai, \
             patch('app.services.company_intelligence.research_agent.run_browser') as mock_browser:
            mock_browser.return_value = {"status": "FILLED_READY_FOR_HUMAN", "html": "<html></html>"}
            mock_ai.return_value = Result(value="https://newwebsite.com", source="deterministic")

            job1 = service.start_research(
                user_id=test_user.id,
                company_name=test_company.name,
                force_refresh=True,
            )
            assert job1.company_profile_id == test_company.id

            job2 = service.start_research(
                user_id=test_user.id,
                company_name=test_company.name,
                force_refresh=False,
            )
            assert job2.id == job1.id  # Returns cached

    def test_multiple_contacts_deduplication(self, service, test_company):
        """Test contact deduplication across adapters."""
        with patch.object(service.contact_discovery.registry, 'all') as mock_all:
            mock_adapter1 = MagicMock()
            mock_adapter1.discover.return_value = [
                {
                    "full_name": "Same Person",
                    "job_title": "Technical Recruiter",
                    "email": "same@techcorp.com",
                    "linkedin_url": "https://linkedin.com/in/same",
                    "confidence": 80,
                    "source_url": "https://techcorp.com/careers",
                }
            ]
            mock_adapter1.source_type = ContactSourceType.CAREERS_PAGE

            mock_adapter2 = MagicMock()
            mock_adapter2.discover.return_value = [
                {
                    "full_name": "Same Person",
                    "job_title": "Senior Technical Recruiter",  # Slightly different title
                    "email": "same@techcorp.com",  # Same email
                    "linkedin_url": "https://linkedin.com/in/same",  # Same LinkedIn
                    "confidence": 90,
                    "source_url": "https://techcorp.com/team",
                }
            ]
            mock_adapter2.source_type = ContactSourceType.COMPANY_WEBSITE

            mock_all.return_value = [mock_adapter1, mock_adapter2]

            contacts = service.discover_contacts(test_company.id)

            # Should be deduplicated to 1 contact
            assert len(contacts) == 1
            assert contacts[0].professional_email == "same@techcorp.com"
            # Should keep higher confidence (or at least have a valid score)
            assert contacts[0].confidence_score >= 80.0

    def test_scoring_updates_existing_relationship(self, service, test_job, test_company, test_contact):
        """Test that scoring updates existing job-contact relationship."""
        service.link_job_to_company(test_job.id, test_company.id)

        # First scoring
        scored1 = service.score_contacts_for_job(test_job.id)
        assert len(scored1) == 1
        original_score = scored1[0].relevance_score

        # Second scoring (should update)
        scored2 = service.score_contacts_for_job(test_job.id)
        assert len(scored2) == 1
        assert scored2[0].id == scored1[0].id  # Same relationship

    def test_auto_link_job_creates_company(self, service, test_job):
        """Test auto_link creates company if not exists."""
        # Job with new company name
        new_job = Job(
            title="New Job",
            company="Brand New Company LLC",
            location="Remote",
            description="Test",
            external_id="new_job",
            source="test",
        )
        service.db.add(new_job)
        service.db.commit()

        rel = service.auto_link_job(new_job.id)

        assert rel is not None
        assert rel.company_profile.name == "Brand New Company LLC"
        assert rel.matched_by == "auto"

    def test_end_to_end_with_multiple_jobs(self, service, test_user, test_company, test_candidate_profile, test_resume, db_session):
        """Test service handles multiple jobs for same company."""
        # Create multiple jobs for same company
        job1 = Job(title="Job 1", company="TechCorp Inc", location="SF", description="Desc 1", external_id="j1", source="test")
        job2 = Job(title="Job 2", company="TechCorp Inc", location="NYC", description="Desc 2", external_id="j2", source="test")
        db_session.add_all([job1, job2])
        db_session.commit()

        # Auto-link both (creates companies)
        rel1 = service.auto_link_job(job1.id)
        rel2 = service.auto_link_job(job2.id)

        assert rel1.company_profile_id == test_company.id
        assert rel2.company_profile_id == test_company.id

        # Score contacts for both (returns empty list since no contacts exist)
        scored1 = service.score_contacts_for_job(job1.id)
        scored2 = service.score_contacts_for_job(job2.id)

        # No contacts to score
        assert len(scored1) == 0
        assert len(scored2) == 0

    def test_get_job_company_intelligence_data(self, service, test_job, test_company, test_contact, test_candidate_profile, test_resume):
        """Test getting all intelligence data for a job (simulating JobDetail endpoint)."""
        service.link_job_to_company(test_job.id, test_company.id)
        service.score_contacts_for_job(test_job.id)

        # This mimics the /company-intelligence/jobs/{job_id}/company-intelligence endpoint
        from app.models.company_intelligence import JobCompanyRelationship, JobContactRelationship

        job = service.db.get(Job, test_job.id)
        company_rel = service.db.query(JobCompanyRelationship).filter(
            JobCompanyRelationship.job_id == test_job.id
        ).first()

        company_profile = None
        contacts = []
        scored_contacts = []

        if company_rel:
            company_profile = service.get_company_by_id(company_rel.company_profile_id)
            if company_profile:
                contacts = service.get_contacts(company_profile.id)
                scored_contacts = service.get_scored_contacts(test_job.id)

        assert company_profile is not None
        assert company_profile.id == test_company.id
        assert len(contacts) == 1
        assert len(scored_contacts) == 1
        assert scored_contacts[0].is_primary_contact is True


# =============================================================================
# API Endpoint Tests
# =============================================================================

class TestCompanyIntelligenceEndpoints:
    """Test Company Intelligence API endpoints."""

    def test_list_companies_endpoint(self, client, auth_headers, test_company):
        """Test GET /company-intelligence/companies."""
        res = client.get("/api/v1/company-intelligence/companies", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) >= 1

    def test_create_company_endpoint(self, client, auth_headers):
        """Test POST /company-intelligence/companies."""
        payload = {"name": "API Test Company", "industry": "Tech"}
        res = client.post("/api/v1/company-intelligence/companies", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert data["name"] == "API Test Company"
        assert data["industry"] == "Tech"

    def test_get_company_endpoint(self, client, auth_headers, test_company):
        """Test GET /company-intelligence/companies/{id}."""
        res = client.get(f"/api/v1/company-intelligence/companies/{test_company.id}", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["id"] == test_company.id
        assert "contacts" in data

    def test_update_company_endpoint(self, client, auth_headers, test_company):
        """Test PATCH /company-intelligence/companies/{id}."""
        payload = {"industry": "Updated Industry", "company_size": "501-1000"}
        res = client.patch(f"/api/v1/company-intelligence/companies/{test_company.id}", json=payload, headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["industry"] == "Updated Industry"

    def test_research_company_endpoint(self, client, auth_headers):
        """Test POST /company-intelligence/research."""
        payload = {"company_name": "Research API Corp", "force_refresh": True}
        res = client.post("/api/v1/company-intelligence/research", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert "research_job_id" in data
        assert data["contacts_found"] >= 0

    def test_list_research_jobs_endpoint(self, client, auth_headers, test_user):
        """Test GET /company-intelligence/research/jobs."""
        res = client.get("/api/v1/company-intelligence/research/jobs", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert isinstance(data, list)

    def test_list_contacts_endpoint(self, client, auth_headers, test_company, test_contact):
        """Test GET /company-intelligence/companies/{id}/contacts."""
        res = client.get(f"/api/v1/company-intelligence/companies/{test_company.id}/contacts", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) >= 1

    def test_get_contact_endpoint(self, client, auth_headers, test_contact):
        """Test GET /company-intelligence/contacts/{id}."""
        res = client.get(f"/api/v1/company-intelligence/contacts/{test_contact.id}", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["id"] == test_contact.id

    def test_verify_contact_email_endpoint(self, client, auth_headers, test_contact):
        """Test POST /company-intelligence/contacts/{id}/verify."""
        res = client.post(f"/api/v1/company-intelligence/contacts/{test_contact.id}/verify", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["id"] == test_contact.id

    def test_bulk_verify_contacts_endpoint(self, db_session, client, auth_headers, test_company):
        """Test POST /company-intelligence/contacts/bulk-verify."""
        # Create contacts
        contacts = []
        for i in range(2):
            c = CompanyContact(
                company_profile_id=test_company.id,
                full_name=f"Bulk {i}",
                job_title="Recruiter",
                professional_email=f"bulk{i}@techcorp.com",
                source_url="https://techcorp.com",
                source_type=ContactSourceType.COMPANY_WEBSITE.value,
            )
            db_session.add(c)
        db_session.commit()

        # Reload contacts to get IDs
        contacts = db_session.query(CompanyContact).filter(CompanyContact.company_profile_id == test_company.id).all()

        payload = {"contact_ids": [c.id for c in contacts]}
        res = client.post("/api/v1/company-intelligence/contacts/bulk-verify", json=payload, headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert "results" in data
        assert "summary" in data

    def test_discover_contacts_endpoint(self, client, auth_headers, test_company):
        """Test POST /company-intelligence/companies/{id}/discover-contacts."""
        from app.services.company_intelligence.contact_discovery import HRContactDiscoveryAgent

        with patch.object(HRContactDiscoveryAgent, 'discover') as mock_discover:
            # Create a proper saved contact
            contact = CompanyContact(
                company_profile_id=test_company.id,
                full_name="API Discovered",
                job_title="Recruiter",
                professional_email="api@techcorp.com",
                source_url="https://techcorp.com/careers",
                source_type=ContactSourceType.CAREERS_PAGE.value,
                confidence_score=90.0,
                email_verification_status=VerificationLevel.SOURCE_VERIFIED.value,
                is_verified=True,
            )
            # Add a mock id and created_at
            contact.id = 999
            contact.created_at = datetime.now(timezone.utc)
            contact.updated_at = None
            mock_discover.return_value = [contact]

            res = client.post(f"/api/v1/company-intelligence/companies/{test_company.id}/discover-contacts", headers=auth_headers)
            assert_response_ok(res)
            data = res.json()
            assert len(data) >= 1

    def test_score_contacts_endpoint(self, db_session, client, auth_headers, test_job, test_company, test_contact):
        """Test POST /company-intelligence/jobs/{job_id}/score-contacts."""
        # Link job to company
        db_session.query(JobCompanyRelationship).filter(JobCompanyRelationship.job_id == test_job.id).delete()
        db_session.add(JobCompanyRelationship(job_id=test_job.id, company_profile_id=test_company.id, matched_by="auto", confidence=90.0))
        db_session.commit()

        res = client.post(f"/api/v1/company-intelligence/jobs/{test_job.id}/score-contacts", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) >= 1

    def test_get_scored_contacts_endpoint(self, db_session, client, auth_headers, test_job, test_company, test_contact):
        """Test GET /company-intelligence/jobs/{job_id}/scored-contacts."""
        db_session.query(JobCompanyRelationship).filter(JobCompanyRelationship.job_id == test_job.id).delete()
        db_session.add(JobCompanyRelationship(job_id=test_job.id, company_profile_id=test_company.id, matched_by="auto", confidence=90.0))
        db_session.commit()

        # First score
        client.post(f"/api/v1/company-intelligence/jobs/{test_job.id}/score-contacts", headers=auth_headers)

        res = client.get(f"/api/v1/company-intelligence/jobs/{test_job.id}/scored-contacts", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) >= 1

    def test_link_job_to_company_endpoint(self, client, auth_headers, test_job, test_company):
        """Test POST /company-intelligence/jobs/{job_id}/link-company."""
        payload = {"job_id": test_job.id, "company_profile_id": test_company.id, "matched_by": "manual", "confidence": 95.0}
        res = client.post(f"/api/v1/company-intelligence/jobs/{test_job.id}/link-company", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert data["job_id"] == test_job.id
        assert data["company_profile_id"] == test_company.id
        assert data["matched_by"] == "manual"

    def test_auto_link_job_endpoint(self, client, auth_headers, test_job):
        """Test POST /company-intelligence/jobs/{job_id}/auto-link-company."""
        res = client.post(f"/api/v1/company-intelligence/jobs/{test_job.id}/auto-link-company", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["job_id"] == test_job.id
        assert data["matched_by"] == "auto"

    def test_get_templates_endpoint(self, client, auth_headers):
        """Test GET /company-intelligence/outreach/templates."""
        res = client.get("/api/v1/company-intelligence/outreach/templates", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) == 7

    def test_generate_outreach_endpoint(self, client, auth_headers, test_job, test_candidate_profile, test_resume, test_contact):
        """Test POST /company-intelligence/outreach/generate."""
        payload = {
            "template_type": "application_intro",
            "job_id": test_job.id,
            "resume_id": test_resume.id,
            "company_contact_id": test_contact.id,
            "use_llm": False,
        }
        res = client.post("/api/v1/company-intelligence/outreach/generate", json=payload, headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert "subject" in data
        assert "body" in data
        assert data["source"] == "deterministic"

    def test_save_draft_endpoint(self, client, auth_headers, test_job, test_candidate_profile, test_resume, test_contact):
        """Test POST /company-intelligence/outreach/drafts."""
        payload = {
            "template_type": "application_intro",
            "subject": "Test Subject",
            "body": "Test body",
            "job_id": test_job.id,
            "company_contact_id": test_contact.id,
            "resume_id": test_resume.id,
        }
        res = client.post("/api/v1/company-intelligence/outreach/drafts", json=payload, headers=auth_headers)
        assert_response_ok(res, 201)
        data = res.json()
        assert data["subject"] == "Test Subject"
        assert data["status"] == "draft"

    def test_list_drafts_endpoint(self, client, auth_headers, test_job, test_candidate_profile, test_resume, test_contact):
        """Test GET /company-intelligence/outreach/drafts."""
        # Save a draft first
        payload = {
            "template_type": "application_intro",
            "subject": "Test Subject",
            "body": "Test body",
            "job_id": test_job.id,
            "company_contact_id": test_contact.id,
            "resume_id": test_resume.id,
        }
        client.post("/api/v1/company-intelligence/outreach/drafts", json=payload, headers=auth_headers)

        res = client.get("/api/v1/company-intelligence/outreach/drafts", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert len(data) >= 1

    def test_update_draft_endpoint(self, client, auth_headers, test_job, test_candidate_profile, test_resume, test_contact):
        """Test PATCH /company-intelligence/outreach/drafts/{id}."""
        # Create draft
        payload = {
            "template_type": "application_intro",
            "subject": "Original Subject",
            "body": "Original body",
            "job_id": test_job.id,
            "company_contact_id": test_contact.id,
            "resume_id": test_resume.id,
        }
        create_res = client.post("/api/v1/company-intelligence/outreach/drafts", json=payload, headers=auth_headers)
        draft_id = create_res.json()["id"]

        # Update
        update_payload = {"subject": "Updated Subject"}
        res = client.patch(f"/api/v1/company-intelligence/outreach/drafts/{draft_id}", json=update_payload, headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert data["subject"] == "Updated Subject"

    def test_delete_draft_endpoint(self, client, auth_headers, test_job, test_candidate_profile, test_resume, test_contact):
        """Test DELETE /company-intelligence/outreach/drafts/{id}."""
        payload = {
            "template_type": "application_intro",
            "subject": "To Delete",
            "body": "Delete me",
            "job_id": test_job.id,
            "company_contact_id": test_contact.id,
            "resume_id": test_resume.id,
        }
        create_res = client.post("/api/v1/company-intelligence/outreach/drafts", json=payload, headers=auth_headers)
        draft_id = create_res.json()["id"]

        res = client.delete(f"/api/v1/company-intelligence/outreach/drafts/{draft_id}", headers=auth_headers)
        assert res.status_code == 204

        # Verify deleted
        get_res = client.get(f"/api/v1/company-intelligence/outreach/drafts/{draft_id}", headers=auth_headers)
        assert get_res.status_code == 404

    def test_get_job_company_intelligence_endpoint(self, db_session, client, auth_headers, test_job, test_company, test_contact, test_candidate_profile, test_resume):
        """Test GET /company-intelligence/jobs/{job_id}/company-intelligence."""
        # Link and score
        db_session.query(JobCompanyRelationship).filter(JobCompanyRelationship.job_id == test_job.id).delete()
        db_session.add(JobCompanyRelationship(job_id=test_job.id, company_profile_id=test_company.id, matched_by="auto", confidence=90.0))
        db_session.commit()

        res = client.get(f"/api/v1/company-intelligence/jobs/{test_job.id}/company-intelligence", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert "job" in data
        assert "company_profile" in data
        assert "contacts" in data
        assert "scored_contacts" in data
        assert "templates" in data
        assert data["job"]["id"] == test_job.id


# =============================================================================
# Research Agent Tests
# =============================================================================

class TestCompanyResearchAgent:
    """Test CompanyResearchAgent."""

    def test_research_creates_company(self, db_session):
        """Test research creates new company profile."""
        agent = CompanyResearchAgent(db_session)

        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai:
            mock_ai.return_value = Result(value="https://newcompany.com", source="deterministic")

            company = agent.research_company("New Company Inc")

            assert company is not None
            assert company.name == "New Company Inc"
            assert company.official_website == "https://newcompany.com"
            assert company.research_status == ResearchStatus.COMPLETED.value

    def test_research_updates_existing_company(self, db_session, test_company):
        """Test research updates existing company."""
        agent = CompanyResearchAgent(db_session)

        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai:
            mock_ai.return_value = Result(value="https://updated-techcorp.com", source="deterministic")

            company = agent.research_company("TechCorp Inc")

            assert company.id == test_company.id
            assert company.official_website == "https://updated-techcorp.com"

    def test_research_handles_failure(self, db_session):
        """Test research handles failure gracefully."""
        agent = CompanyResearchAgent(db_session)

        with patch('app.services.company_intelligence.research_agent.ai_service.run') as mock_ai:
            mock_ai.side_effect = Exception("AI service unavailable")

            company = agent.research_company("Failure Corp")

            assert company is not None
            assert company.research_status == ResearchStatus.FAILED.value
            assert company.research_error is not None

    def test_is_hr_role(self, db_session):
        """Test HR role detection."""
        agent = CompanyResearchAgent(db_session)

        assert agent._is_hr_role("Senior Technical Recruiter") is True
        assert agent._is_hr_role("Talent Acquisition Manager") is True
        assert agent._is_hr_role("HR Business Partner") is True
        assert agent._is_hr_role("Hiring Manager") is True
        assert agent._is_hr_role("Software Engineer") is False
        assert agent._is_hr_role("Product Manager") is False

    def test_infer_seniority(self, db_session):
        """Test seniority inference from title."""
        agent = CompanyResearchAgent(db_session)

        assert agent._infer_seniority("Junior Recruiter") == SeniorityLevel.JUNIOR
        assert agent._infer_seniority("Senior Technical Recruiter") == SeniorityLevel.SENIOR
        assert agent._infer_seniority("Lead Recruiter") == SeniorityLevel.LEAD
        assert agent._infer_seniority("Director of Talent") == SeniorityLevel.DIRECTOR
        assert agent._infer_seniority("VP Talent Acquisition") == SeniorityLevel.VP
        assert agent._infer_seniority("Chief People Officer") == SeniorityLevel.CXO
        assert agent._infer_seniority("Recruiter") is None  # No keyword match


# =============================================================================
# Verification History Tests
# =============================================================================

class TestVerificationHistory:
    """Test ContactVerificationHistory tracking."""

    def test_verification_history_recorded(self, service, test_company):
        """Test that verification history is recorded."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="History Test",
            job_title="Recruiter",
            professional_email="history@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        service.db.add(contact)
        service.db.commit()

        # Verify
        service.verify_contact_email(contact.id)

        # Check history
        history = service.db.query(ContactVerificationHistory).filter(
            ContactVerificationHistory.company_contact_id == contact.id
        ).all()

        assert len(history) >= 1
        assert history[0].verification_level in [l.value for l in VerificationLevel]
        assert history[0].verification_method in [m.value for m in VerificationMethod]

    def test_multiple_verification_attempts(self, service, test_company):
        """Test multiple verification attempts create history."""
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Multi Verify",
            job_title="Recruiter",
            professional_email="multi@techcorp.com",
            source_url="https://techcorp.com",
            source_type=ContactSourceType.COMPANY_WEBSITE.value,
        )
        service.db.add(contact)
        service.db.commit()

        agent = EmailVerificationAgent(service.db)

        # First verification
        agent.verify(contact)
        # Second verification
        agent.verify(contact)
        # Mark delivery confirmed
        agent.mark_delivery_confirmed(contact, "user_confirmed")

        history = service.db.query(ContactVerificationHistory).filter(
            ContactVerificationHistory.company_contact_id == contact.id
        ).order_by(ContactVerificationHistory.verified_at).all()

        assert len(history) >= 3
        # Last should be DELIVERY_CONFIRMED
        assert history[-1].verification_level == VerificationLevel.DELIVERY_CONFIRMED.value


# =============================================================================
# Contact Source Audit Trail Tests
# =============================================================================

class TestContactSourceAuditTrail:
    """Test ContactSource audit trail."""

    def test_source_recorded_on_discovery(self, service, test_company):
        """Test source is recorded when contact discovered."""
        with patch.object(service.contact_discovery.registry, 'all') as mock_all:
            mock_adapter = MagicMock()
            mock_adapter.discover.return_value = [
                {
                    "full_name": "Source Test",
                    "job_title": "Recruiter",
                    "email": "source@techcorp.com",
                    "confidence": 85,
                    "source_url": "https://techcorp.com/careers",
                }
            ]
            mock_adapter.source_type = ContactSourceType.CAREERS_PAGE
            mock_all.return_value = [mock_adapter]

            contacts = service.discover_contacts(test_company.id)
            contact = contacts[0]

            # Check source record
            sources = service.db.query(ContactSource).filter(
                ContactSource.company_contact_id == contact.id
            ).all()

            assert len(sources) >= 1
            assert sources[0].source_url == "https://techcorp.com/careers"
            assert sources[0].source_type == ContactSourceType.CAREERS_PAGE.value

    def test_multiple_sources_for_same_contact(self, service, test_company):
        """Test multiple sources accumulate for same contact."""
        # Create contact with source record
        contact = CompanyContact(
            company_profile_id=test_company.id,
            full_name="Multi Source",
            job_title="Recruiter",
            professional_email="multi@techcorp.com",
            source_url="https://techcorp.com/careers",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            confidence_score=80,
        )
        service.db.add(contact)
        service.db.commit()

        # Create source record for the initial contact (simulating it was discovered from careers page)
        source1 = ContactSource(
            company_contact_id=contact.id,
            source_url="https://techcorp.com/careers",
            source_type=ContactSourceType.CAREERS_PAGE.value,
            extracted_data={"full_name": "Multi Source", "job_title": "Recruiter"},
            extraction_method="adapter",
        )
        service.db.add(source1)
        service.db.commit()

        # Discover again from different source
        with patch.object(service.contact_discovery.registry, 'all') as mock_all:
            mock_adapter = MagicMock()
            mock_adapter.discover.return_value = [
                {
                    "full_name": "Multi Source",
                    "job_title": "Senior Recruiter",  # Updated title
                    "email": "multi@techcorp.com",  # Same email
                    "confidence": 90,
                    "source_url": "https://techcorp.com/team",
                }
            ]
            mock_adapter.source_type = ContactSourceType.COMPANY_WEBSITE
            mock_all.return_value = [mock_adapter]

            contacts = service.discover_contacts(test_company.id)

            # Should update existing contact
            assert len(contacts) == 1
            assert contacts[0].id == contact.id
            assert contacts[0].confidence_score == 90.0

            # Check sources
            sources = service.db.query(ContactSource).filter(
                ContactSource.company_contact_id == contact.id
            ).all()

            assert len(sources) >= 2
            source_urls = [s.source_url for s in sources]
            assert "https://techcorp.com/careers" in source_urls
            assert "https://techcorp.com/team" in source_urls


# =============================================================================
# Recruiter Profile Tests
# =============================================================================

class TestRecruiterProfile:
    """Test RecruiterProfile model."""

    def test_create_recruiter_profile(self, db_session, test_contact):
        """Test creating recruiter profile."""
        profile = RecruiterProfile(
            company_contact_id=test_contact.id,
            specialization="technical",
            years_experience=5,
            notable_companies=["Company A", "Company B"],
            recruitment_focus=["Python", "AWS", "Kubernetes"],
            response_rate_estimate="high",
            preferred_contact_method="email",
        )
        db_session.add(profile)
        db_session.commit()

        assert profile.id is not None
        assert profile.specialization == "technical"
        assert profile.years_experience == 5
        assert "Company A" in profile.notable_companies
        assert "Python" in profile.recruitment_focus

    def test_recruiter_profile_relationship(self, db_session, test_contact):
        """Test recruiter profile relationship with contact."""
        profile = RecruiterProfile(
            company_contact_id=test_contact.id,
            specialization="executive",
        )
        db_session.add(profile)
        db_session.commit()

        # Reload contact
        db_session.refresh(test_contact)
        assert test_contact.recruiter_profile is not None
        assert test_contact.recruiter_profile.specialization == "executive"


# =============================================================================
# Job Contact Relationship Tests
# =============================================================================

class TestJobContactRelationship:
    """Test JobContactRelationship model."""

    def test_create_relationship(self, db_session, test_job, test_company, test_contact):
        """Test creating job-contact relationship."""
        # Link job to company
        rel = JobCompanyRelationship(job_id=test_job.id, company_profile_id=test_company.id)
        db_session.add(rel)
        db_session.commit()

        # Create job-contact relationship
        jc_rel = JobContactRelationship(
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            relevance_score=85.0,
            relevance_reason="Seniority match; Department match; Verified contact",
            is_primary_contact=True,
        )
        db_session.add(jc_rel)
        db_session.commit()

        assert jc_rel.id is not None
        assert jc_rel.relevance_score == 85.0
        assert jc_rel.is_primary_contact is True

    def test_unique_constraint(self, db_session, test_job, test_company, test_contact):
        """Test unique constraint on job_id + contact_id."""
        rel = JobCompanyRelationship(job_id=test_job.id, company_profile_id=test_company.id)
        db_session.add(rel)
        db_session.commit()

        jc_rel1 = JobContactRelationship(
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            relevance_score=80.0,
        )
        db_session.add(jc_rel1)
        db_session.commit()

        # Try to create duplicate
        jc_rel2 = JobContactRelationship(
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            relevance_score=90.0,
        )
        db_session.add(jc_rel2)

        with pytest.raises(Exception):  # IntegrityError
            db_session.commit()


# =============================================================================
# Contact Research Job Tests
# =============================================================================

class TestContactResearchJob:
    """Test ContactResearchJob model."""

    def test_create_research_job(self, db_session, test_user):
        """Test creating research job."""
        job = ContactResearchJob(
            user_id=test_user.id,
            company_name="Research Job Corp",
            status=ResearchStatus.PENDING.value,
        )
        db_session.add(job)
        db_session.commit()

        assert job.id is not None
        assert job.status == ResearchStatus.PENDING.value
        assert job.started_at is None
        assert job.completed_at is None

    def test_research_job_completion(self, db_session, test_user):
        """Test research job completion flow."""
        job = ContactResearchJob(
            user_id=test_user.id,
            company_name="Completion Corp",
            status=ResearchStatus.RUNNING.value,
            started_at=datetime.now(timezone.utc),
        )
        db_session.add(job)
        db_session.commit()

        # Complete
        job.status = ResearchStatus.COMPLETED.value
        job.completed_at = datetime.now(timezone.utc)
        job.result_summary = {"company_id": 1, "contacts_found": 5}
        db_session.commit()

        assert job.status == ResearchStatus.COMPLETED.value
        assert job.completed_at is not None
        assert job.result_summary["contacts_found"] == 5

    def test_research_job_failure(self, db_session, test_user):
        """Test research job failure."""
        job = ContactResearchJob(
            user_id=test_user.id,
            company_name="Failure Corp",
            status=ResearchStatus.RUNNING.value,
        )
        db_session.add(job)
        db_session.commit()

        job.status = ResearchStatus.FAILED.value
        job.error_message = "API timeout"
        job.completed_at = datetime.now(timezone.utc)
        db_session.commit()

        assert job.status == ResearchStatus.FAILED.value
        assert job.error_message == "API timeout"


# =============================================================================
# Outreach Email Draft Tests
# =============================================================================

class TestOutreachEmailDraft:
    """Test OutreachEmailDraft model."""

    def test_create_draft(self, db_session, test_user, test_job, test_contact, test_resume):
        """Test creating outreach draft."""
        draft = OutreachEmailDraft(
            user_id=test_user.id,
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            resume_id=test_resume.id,
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            subject="Test Subject",
            body="Test body content",
            status=DraftStatus.DRAFT.value,
            context_snapshot={"company": "TechCorp"},
        )
        db_session.add(draft)
        db_session.commit()

        assert draft.id is not None
        assert draft.template_type == OutreachTemplateType.APPLICATION_INTRO.value
        assert draft.status == DraftStatus.DRAFT.value
        assert draft.context_snapshot["company"] == "TechCorp"

    def test_draft_sent_status(self, db_session, test_user, test_job, test_contact):
        """Test draft sent status."""
        draft = OutreachEmailDraft(
            user_id=test_user.id,
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            subject="Sent Subject",
            body="Sent body",
            status=DraftStatus.SENT.value,
            sent_at=datetime.now(timezone.utc),
        )
        db_session.add(draft)
        db_session.commit()

        assert draft.status == DraftStatus.SENT.value
        assert draft.sent_at is not None

    def test_draft_relationships(self, db_session, test_user, test_job, test_contact, test_resume):
        """Test draft relationships."""
        draft = OutreachEmailDraft(
            user_id=test_user.id,
            job_id=test_job.id,
            company_contact_id=test_contact.id,
            resume_id=test_resume.id,
            template_type=OutreachTemplateType.APPLICATION_INTRO.value,
            subject="Test",
            body="Test",
        )
        db_session.add(draft)
        db_session.commit()

        # Check relationships
        db_session.refresh(test_contact)
        assert draft in test_contact.outreach_drafts

        db_session.refresh(test_job)
        # Job doesn't have direct backref but we can query


# =============================================================================
# Deterministic Template Tests
# =============================================================================

class TestDeterministicTemplates:
    """Test deterministic template fallbacks."""

    def test_all_templates_have_deterministic_fallbacks(self):
        """Verify all template types have deterministic fallbacks."""
        from app.services.company_intelligence.outreach_generator import DETERMINISTIC_TEMPLATES

        for template_type in OutreachTemplateType:
            assert template_type in DETERMINISTIC_TEMPLATES
            template = DETERMINISTIC_TEMPLATES[template_type]
            # Templates have Subject: for most, but CONNECTION_REQUEST doesn't have one
            assert len(template) > 50  # Non-trivial template

    def test_deterministic_template_placeholders(self):
        """Test deterministic template placeholders work."""
        from app.services.company_intelligence.outreach_generator import DETERMINISTIC_TEMPLATES

        # Test with minimal context - test that templates can be formatted
        context = {
            "candidate_name": "Test User",
            "candidate_email": "test@example.com",
            "candidate_experience_years": 5,
            "top_skills": "Python, AWS, Docker",
            "job_title": "Senior Engineer",
            "company_name": "Test Corp",
            "contact_name": "Recruiter Name",
            "linkedin_url": "https://linkedin.com/in/test",
            "application_date": "2024-01-15",
            "current_role": "Engineer",
            "candidate_summary": "Experienced engineer",
            "candidate_skills": ["Python", "AWS", "Docker"],
            "resume_experience_highlights": ["- Built microservices", "- Led team"],
            "resume_title": "Resume",
            "application_notes": "",
            "new_information": "I remain very interested in this opportunity.",
            "interviewer_name": "Interviewer",
            "specific_topic": "architecture",
            "challenge_goal": "scaling",
            "relevant_skill": "Python",
            "specific_example": "built microservices",
            "referrer_name": "Referrer",
            "hiring_manager_name": "Hiring Manager",
            "industry_focus": "tech",
            "job_requirements": ["Python", "AWS"],
            "company_hook": "",
            "highlights": "- Highlight 1\n- Highlight 2",
            "matched_skills": "- Python: Built microservices\n- AWS: Led team",
            "reasons": "- Opportunity to work on challenging problems\n- Alignment with Test Corp's mission\n- Growth opportunity in Python",
            "experience_years": 5,
            "resume_experience_highlights": ["- Built microservices", "- Led team"],
        }

        for template_type, template in DETERMINISTIC_TEMPLATES.items():
            # Fill in defaults for any missing keys
            fill_context = {k: v if v else "" for k, v in context.items()}
            formatted = template.format(**fill_context)
            # CONNECTION_REQUEST doesn't have Subject:
            if template_type != OutreachTemplateType.CONNECTION_REQUEST:
                assert "Subject:" in formatted