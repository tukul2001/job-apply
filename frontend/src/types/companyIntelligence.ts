/** Company Intelligence TypeScript types matching backend schemas */

// --- Enums ---

export enum VerificationLevel {
  SOURCE_VERIFIED = 'source_verified',
  FORMAT_VALID = 'format_valid',
  DOMAIN_CHECKED = 'domain_checked',
  MAILBOX_UNCONFIRMED = 'mailbox_unconfirmed',
  DELIVERY_CONFIRMED = 'delivery_confirmed',
  UNVERIFIED = 'unverified',
  INVALID = 'invalid',
}

export enum VerificationMethod {
  DNS_MX = 'dns_mx',
  PUBLISHED_SOURCE = 'published_source',
  PATTERN_INFERRED = 'pattern_inferred',
  USER_CONFIRMED = 'user_confirmed',
  BOUNCE_TRACKING = 'bounce_tracking',
}

export enum ContactSourceType {
  CAREERS_PAGE = 'careers_page',
  COMPANY_WEBSITE = 'company_website',
  PUBLIC_DIRECTORY = 'public_directory',
  LINKEDIN = 'linkedin',
  OTHER = 'other',
}

export enum ResearchStatus {
  PENDING = 'pending',
  RUNNING = 'running',
  COMPLETED = 'completed',
  FAILED = 'failed',
}

export enum SeniorityLevel {
  JUNIOR = 'junior',
  MID = 'mid',
  SENIOR = 'senior',
  LEAD = 'lead',
  DIRECTOR = 'director',
  VP = 'vp',
  CXO = 'cxo',
}

export enum CompanySize {
  SIZE_1_10 = '1-10',
  SIZE_11_50 = '11-50',
  SIZE_51_200 = '51-200',
  SIZE_201_500 = '201-500',
  SIZE_501_1000 = '501-1000',
  SIZE_1001_5000 = '1001-5000',
  SIZE_5000_PLUS = '5000+',
}

export enum OutreachTemplateType {
  APPLICATION_INTRO = 'application_intro',
  RESUME_SHARE = 'resume_share',
  FOLLOW_UP = 'follow_up',
  CONNECTION_REQUEST = 'connection_request',
  INTERVIEW_FOLLOWUP = 'interview_followup',
  REFERRAL_REQUEST = 'referral_request',
  HIRING_MANAGER_INTRO = 'hiring_manager_intro',
}

export enum DraftStatus {
  DRAFT = 'draft',
  SENT = 'sent',
  ARCHIVED = 'archived',
}

// --- Company Profile ---

export interface CompanyProfileBase {
  name: string
  official_website?: string
  careers_page_url?: string
  linkedin_url?: string
  company_size?: CompanySize
  industry?: string
  description?: string
  headquarters_location?: string
  founded_year?: number
}

export interface CompanyProfileCreate extends CompanyProfileBase {}

export interface CompanyProfileUpdate {
  official_website?: string
  careers_page_url?: string
  linkedin_url?: string
  company_size?: CompanySize
  industry?: string
  description?: string
  headquarters_location?: string
  founded_year?: number
  careers_email?: string
  recruitment_emails?: string[]
  contact_form_url?: string
}

export interface CompanyProfileOut extends CompanyProfileBase {
  id: number
  research_status: ResearchStatus
  last_researched_at?: string
  research_error?: string
  careers_email?: string
  recruitment_emails?: string[]
  contact_form_url?: string
  created_at: string
  updated_at?: string
}

export interface CompanyProfileWithContacts extends CompanyProfileOut {
  contacts: CompanyContactOut[]
}

// --- Company Contact ---

export interface CompanyContactBase {
  full_name: string
  job_title: string
  department?: string
  seniority_level?: SeniorityLevel
  professional_email?: string
  linkedin_url?: string
  source_url: string
  source_type: ContactSourceType
  confidence_score: number
  raw_extracted_data?: Record<string, any>
}

export interface CompanyContactCreate extends CompanyContactBase {
  company_profile_id: number
}

export interface CompanyContactUpdate {
  full_name?: string
  job_title?: string
  department?: string
  seniority_level?: SeniorityLevel
  professional_email?: string
  linkedin_url?: string
  email_verification_status?: VerificationLevel
  verification_details?: Record<string, any>
  is_verified?: boolean
  confidence_score?: number
}

export interface CompanyContactOut extends CompanyContactBase {
  id: number
  company_profile_id: number
  email_verification_status: VerificationLevel
  verification_details?: Record<string, any>
  last_verified_at?: string
  is_verified: boolean
  created_at: string
  updated_at?: string
  recruiter_profile?: RecruiterProfileOut
  sources: ContactSourceOut[]
  verification_history: ContactVerificationHistoryOut[]
}

// --- Recruiter Profile ---

export interface RecruiterProfileBase {
  specialization?: string
  years_experience?: number
  notable_companies?: string[]
  recruitment_focus?: string[]
  response_rate_estimate?: string
  preferred_contact_method?: string
}

export interface RecruiterProfileCreate extends RecruiterProfileBase {
  company_contact_id: number
}

export interface RecruiterProfileUpdate extends RecruiterProfileBase {}

export interface RecruiterProfileOut extends RecruiterProfileBase {
  id: number
  company_contact_id: number
  created_at: string
  updated_at?: string
}

// --- Job Company Relationship ---

export interface JobCompanyRelationshipCreate {
  job_id: number
  company_profile_id: number
  matched_by?: string
  confidence?: number
}

export interface JobCompanyRelationshipOut {
  id: number
  job_id: number
  company_profile_id: number
  matched_by: string
  confidence: number
  created_at: string
  company?: CompanyProfileOut
}

// --- Job Contact Relationship ---

export interface JobContactRelationshipCreate {
  job_id: number
  company_contact_id: number
  relevance_score?: number
  relevance_reason?: string
  is_primary_contact?: boolean
}

export interface JobContactRelationshipOut {
  id: number
  job_id: number
  company_contact_id: number
  relevance_score: number
  relevance_reason?: string
  is_primary_contact: boolean
  created_at: string
  contact?: CompanyContactOut
}

// --- Contact Source ---

export interface ContactSourceOut {
  id: number
  company_contact_id: number
  source_url: string
  source_type: ContactSourceType
  extracted_data?: Record<string, any>
  extraction_method?: string
  extracted_at: string
}

// --- Contact Verification History ---

export interface ContactVerificationHistoryOut {
  id: number
  company_contact_id: number
  verification_level: VerificationLevel
  verification_method: VerificationMethod
  details?: Record<string, any>
  verified_at: string
  verified_by: string
}

// --- Outreach Email Draft ---

export interface OutreachEmailDraftBase {
  template_type: OutreachTemplateType
  subject: string
  body: string
  context_snapshot?: Record<string, any>
}

export interface OutreachEmailDraftCreate extends OutreachEmailDraftBase {
  job_id?: number
  company_contact_id?: number
  resume_id?: number
}

export interface OutreachEmailDraftUpdate {
  subject?: string
  body?: string
  status?: DraftStatus
}

export interface OutreachEmailDraftOut extends OutreachEmailDraftBase {
  id: number
  user_id: number
  job_id?: number
  company_contact_id?: number
  resume_id?: number
  status: DraftStatus
  sent_at?: string
  created_at: string
  updated_at?: string
  job?: JobOut
  contact?: CompanyContactOut
  resume?: ResumeOut
}

// --- Contact Research Job ---

export interface ContactResearchJobCreate {
  company_name: string
  job_id?: number
}

export interface ContactResearchJobOut {
  id: number
  user_id: number
  company_profile_id?: number
  company_name: string
  job_id?: number
  status: ResearchStatus
  result_summary?: Record<string, any>
  error_message?: string
  started_at?: string
  completed_at?: string
  created_at: string
}

// --- Email Verification ---

export interface EmailVerificationRequest {
  email: string
  source_url?: string
  company_domain?: string
}

export interface EmailVerificationResult {
  email: string
  verification_level: VerificationLevel
  verification_method: VerificationMethod
  details: Record<string, any>
  is_deliverable: boolean
}

// --- Outreach Generation ---

export interface OutreachGenerationRequest {
  template_type: OutreachTemplateType
  job_id: number
  resume_id?: number
  company_contact_id?: number
  custom_context?: Record<string, any>
  use_llm?: boolean
}

export interface OutreachGenerationResponse {
  subject: string
  body: string
  template_type: OutreachTemplateType
  source: string
  detail: string
}

export interface OutreachTemplateInfo {
  template_type: OutreachTemplateType
  name: string
  description: string
  use_case: string
  required_fields: string[]
  optional_fields: string[]
}

// --- Research Request ---

export interface CompanyResearchRequest {
  company_name: string
  job_url?: string
  force_refresh?: boolean
}

export interface CompanyResearchResponse {
  company_profile: CompanyProfileOut
  contacts_found: number
  research_job_id: number
}

// --- Bulk Operations ---

export interface BulkContactVerifyRequest {
  contact_ids: number[]
}

export interface BulkContactVerifyResponse {
  results: EmailVerificationResult[]
  summary: Record<string, number>
}

// --- JobDetail Integration ---

export interface JobOut {
  id: number
  title: string
  company: string
  location?: string
  remote: boolean
  description?: string
  url?: string
  source?: string
  salary_min?: number
  salary_max?: number
  currency?: string
  posted_at?: string
  created_at: string
  jd_analysis?: {
    job_skills: string[]
    required_skills: string[]
    preferred_skills: string[]
  }
}

export interface ResumeOut {
  id: number
  title: string
  filename: string
  status: string
  parsed_skills?: string[]
  parsed_text?: string
  created_at: string
  updated_at?: string
}

export interface JobCompanyIntelligence {
  job: {
    id: number
    title: string
    company: string
  }
  company_profile?: CompanyProfileOut
  contacts: CompanyContactOut[]
  scored_contacts: JobContactRelationshipOut[]
  templates: OutreachTemplateInfo[]
}