"""Pydantic schemas for Company Intelligence module."""
import enum
from datetime import datetime
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from pydantic import BaseModel, Field, ConfigDict, EmailStr

if TYPE_CHECKING:
    from app.schemas.jobs import JobOut
    from app.schemas.resume import ResumeOut


# --- Enums ---

class VerificationLevel(str, enum.Enum):
    SOURCE_VERIFIED = "source_verified"
    FORMAT_VALID = "format_valid"
    DOMAIN_CHECKED = "domain_checked"
    MAILBOX_UNCONFIRMED = "mailbox_unconfirmed"
    DELIVERY_CONFIRMED = "delivery_confirmed"
    UNVERIFIED = "unverified"
    INVALID = "invalid"


class VerificationMethod(str, enum.Enum):
    DNS_MX = "dns_mx"
    PUBLISHED_SOURCE = "published_source"
    PATTERN_INFERRED = "pattern_inferred"
    USER_CONFIRMED = "user_confirmed"
    BOUNCE_TRACKING = "bounce_tracking"


class ContactSourceType(str, enum.Enum):
    CAREERS_PAGE = "careers_page"
    COMPANY_WEBSITE = "company_website"
    PUBLIC_DIRECTORY = "public_directory"
    LINKEDIN = "linkedin"
    OTHER = "other"


class ResearchStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SeniorityLevel(str, enum.Enum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    DIRECTOR = "director"
    VP = "vp"
    CXO = "cxo"


class CompanySize(str, enum.Enum):
    SIZE_1_10 = "1-10"
    SIZE_11_50 = "11-50"
    SIZE_51_200 = "51-200"
    SIZE_201_500 = "201-500"
    SIZE_501_1000 = "501-1000"
    SIZE_1001_5000 = "1001-5000"
    SIZE_5000_PLUS = "5000+"


class OutreachTemplateType(str, enum.Enum):
    APPLICATION_INTRO = "application_intro"
    RESUME_SHARE = "resume_share"
    FOLLOW_UP = "follow_up"
    CONNECTION_REQUEST = "connection_request"
    INTERVIEW_FOLLOWUP = "interview_followup"
    REFERRAL_REQUEST = "referral_request"
    HIRING_MANAGER_INTRO = "hiring_manager_intro"


class DraftStatus(str, enum.Enum):
    DRAFT = "draft"
    SENT = "sent"
    ARCHIVED = "archived"


# --- Company Profile Schemas ---

class CompanyProfileBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    official_website: Optional[str] = None
    careers_page_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    company_size: Optional[CompanySize] = None
    industry: Optional[str] = None
    description: Optional[str] = None
    headquarters_location: Optional[str] = None
    founded_year: Optional[int] = None


class CompanyProfileCreate(CompanyProfileBase):
    pass


class CompanyProfileUpdate(BaseModel):
    official_website: Optional[str] = None
    careers_page_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    company_size: Optional[CompanySize] = None
    industry: Optional[str] = None
    description: Optional[str] = None
    headquarters_location: Optional[str] = None
    founded_year: Optional[int] = None
    careers_email: Optional[str] = None
    recruitment_emails: Optional[List[str]] = None
    contact_form_url: Optional[str] = None


class CompanyProfileOut(CompanyProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    research_status: ResearchStatus
    last_researched_at: Optional[datetime]
    research_error: Optional[str]
    careers_email: Optional[str]
    recruitment_emails: Optional[List[str]]
    contact_form_url: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]


class CompanyProfileWithContacts(CompanyProfileOut):
    contacts: List['CompanyContactOut'] = []


# --- Company Contact Schemas ---

class CompanyContactBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    job_title: str = Field(min_length=1, max_length=255)
    department: Optional[str] = None
    seniority_level: Optional[SeniorityLevel] = None
    professional_email: Optional[EmailStr] = None
    linkedin_url: Optional[str] = None
    source_url: str
    source_type: ContactSourceType
    confidence_score: float = Field(default=0.0, ge=0, le=100)
    raw_extracted_data: Optional[Dict[str, Any]] = None


class CompanyContactCreate(CompanyContactBase):
    company_profile_id: int


class CompanyContactUpdate(BaseModel):
    full_name: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    seniority_level: Optional[SeniorityLevel] = None
    professional_email: Optional[EmailStr] = None
    linkedin_url: Optional[str] = None
    email_verification_status: Optional[VerificationLevel] = None
    verification_details: Optional[Dict[str, Any]] = None
    is_verified: Optional[bool] = None
    confidence_score: Optional[float] = Field(default=None, ge=0, le=100)


class CompanyContactOut(CompanyContactBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_profile_id: int
    email_verification_status: VerificationLevel
    verification_details: Optional[Dict[str, Any]]
    last_verified_at: Optional[datetime]
    is_verified: bool
    created_at: datetime
    updated_at: Optional[datetime]

    # Optional nested
    recruiter_profile: Optional['RecruiterProfileOut'] = None
    sources: List['ContactSourceOut'] = []
    verification_history: List['ContactVerificationHistoryOut'] = []


# --- Recruiter Profile Schemas ---

class RecruiterProfileBase(BaseModel):
    specialization: Optional[str] = None
    years_experience: Optional[int] = Field(default=None, ge=0)
    notable_companies: Optional[List[str]] = None
    recruitment_focus: Optional[List[str]] = None
    response_rate_estimate: Optional[str] = None
    preferred_contact_method: Optional[str] = None


class RecruiterProfileCreate(RecruiterProfileBase):
    company_contact_id: int


class RecruiterProfileUpdate(RecruiterProfileBase):
    pass


class RecruiterProfileOut(RecruiterProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_contact_id: int
    created_at: datetime
    updated_at: Optional[datetime]


# --- Job Company Relationship Schemas ---

class JobCompanyRelationshipCreate(BaseModel):
    job_id: int
    company_profile_id: int
    matched_by: str = "auto"
    confidence: float = Field(default=0.0, ge=0, le=100)


class JobCompanyRelationshipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    company_profile_id: int
    matched_by: str
    confidence: float
    created_at: datetime
    company: Optional[CompanyProfileOut] = None


# --- Job Contact Relationship Schemas ---

class JobContactRelationshipCreate(BaseModel):
    job_id: int
    company_contact_id: int
    relevance_score: float = Field(default=0.0, ge=0, le=100)
    relevance_reason: Optional[str] = None
    is_primary_contact: bool = False


class JobContactRelationshipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    company_contact_id: int
    relevance_score: float
    relevance_reason: Optional[str]
    is_primary_contact: bool
    created_at: datetime
    contact: Optional[CompanyContactOut] = None


# --- Contact Source Schemas ---

class ContactSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_contact_id: int
    source_url: str
    source_type: ContactSourceType
    extracted_data: Optional[Dict[str, Any]]
    extraction_method: Optional[str]
    extracted_at: datetime


# --- Contact Verification History Schemas ---

class ContactVerificationHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_contact_id: int
    verification_level: VerificationLevel
    verification_method: VerificationMethod
    details: Optional[Dict[str, Any]]
    verified_at: datetime
    verified_by: str


# --- Outreach Email Draft Schemas ---

class OutreachEmailDraftBase(BaseModel):
    template_type: OutreachTemplateType
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1)
    context_snapshot: Optional[Dict[str, Any]] = None


class OutreachEmailDraftCreate(OutreachEmailDraftBase):
    job_id: Optional[int] = None
    company_contact_id: Optional[int] = None
    resume_id: Optional[int] = None


class OutreachEmailDraftUpdate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    status: Optional[DraftStatus] = None


class OutreachEmailDraftOut(OutreachEmailDraftBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    job_id: Optional[int] = None
    company_contact_id: Optional[int] = None
    resume_id: Optional[int] = None
    status: DraftStatus
    sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime]

    # Optional nested contact
    contact: Optional[CompanyContactOut] = None


# --- Contact Research Job Schemas ---

class ContactResearchJobCreate(BaseModel):
    company_name: str = Field(min_length=1)
    job_id: Optional[int] = None


class ContactResearchJobUpdate(BaseModel):
    status: Optional[ResearchStatus] = None
    result_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ContactResearchJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    company_profile_id: Optional[int]
    company_name: str
    job_id: Optional[int]
    status: ResearchStatus
    result_summary: Optional[Dict[str, Any]]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


# --- Email Verification Schemas ---

class EmailVerificationRequest(BaseModel):
    email: EmailStr
    source_url: Optional[str] = None
    company_domain: Optional[str] = None


class EmailVerificationResult(BaseModel):
    email: str
    verification_level: VerificationLevel
    verification_method: VerificationMethod
    details: Dict[str, Any]
    is_deliverable: bool


# --- Outreach Generation Schemas ---

class OutreachGenerationRequest(BaseModel):
    template_type: OutreachTemplateType
    job_id: int
    resume_id: Optional[int] = None
    company_contact_id: Optional[int] = None
    custom_context: Optional[Dict[str, Any]] = None
    use_llm: bool = True


class OutreachGenerationResponse(BaseModel):
    subject: str
    body: str
    template_type: OutreachTemplateType
    source: str  # "llm:provider" or "deterministic"
    detail: str


class OutreachTemplateInfo(BaseModel):
    template_type: OutreachTemplateType
    name: str
    description: str
    use_case: str
    required_fields: List[str]
    optional_fields: List[str]


# --- Research Request Schemas ---

class CompanyResearchRequest(BaseModel):
    company_name: str = Field(min_length=1)
    job_id: Optional[int] = None
    job_url: Optional[str] = None
    force_refresh: bool = False


class CompanyResearchResponse(BaseModel):
    company_profile: CompanyProfileOut
    contacts_found: int
    research_job_id: int


# --- Bulk Operations ---

class BulkContactVerifyRequest(BaseModel):
    contact_ids: List[int] = Field(min_length=1, max_length=50)


class BulkContactVerifyResponse(BaseModel):
    results: List[EmailVerificationResult]
    summary: Dict[str, int]


# Forward references resolution
CompanyProfileWithContacts.model_rebuild()
CompanyContactOut.model_rebuild()
JobContactRelationshipOut.model_rebuild()
# OutreachEmailDraftOut.model_rebuild()  # Uses TYPE_CHECKING for forward refs JobOut, ResumeOut