# Company Intelligence Architecture

**Version:** 1.0
**Date:** 2026-11-28
**Module:** Company Intelligence (AI Recruiter & HR Contact Intelligence)

---

## 1. Overview

This document describes the architecture for the Company Intelligence module that extends the AI Career Agent with:
- Company research and profiling
- HR/Recruiter contact discovery
- Email verification and validation
- Contact relevance scoring
- AI-powered outreach email generation
- Application-level integration

---

## 2. Goals & Non-Goals

### Goals
- **Company Research Agent**: Discover official websites, careers pages, LinkedIn, contact info
- **HR Contact Discovery**: Find publicly available recruitment professionals
- **Email Verification**: Multi-level verification (SOURCE_VERIFIED, FORMAT_VALID, DOMAIN_CHECKED, etc.)
- **Relevance Scoring**: Rank contacts by job relevance, role, seniority, source reliability
- **Outreach Email Studio**: Generate personalized emails using candidate profile + job + company + recruiter
- **Application Integration**: Auto-link company research to saved job applications

### Non-Goals
- ❌ Bypassing login pages, CAPTCHA, or access controls
- ❌ Using leaked/purchased personal data
- ❌ Aggressive SMTP probing
- ❌ Fabricating emails from guessed patterns
- ❌ Auto-sending emails without explicit user approval

---

## 3. Database Design

### 3.1 New Tables

```sql
-- Company profiles (one per company, shared across users)
company_profiles
  - id (PK)
  - name (unique, indexed)
  - official_website
  - careers_page_url
  - linkedin_url
  - company_size (1-10, 11-50, 51-200, 201-500, 501-1000, 1001-5000, 5000+)
  - industry
  - description
  - headquarters_location
  - founded_year
  - created_at, updated_at
  - last_researched_at
  - research_status (pending, completed, failed)

-- Company contacts (HR, recruiters, hiring managers)
company_contacts
  - id (PK)
  - company_profile_id (FK)
  - full_name
  - job_title
  - department
  - seniority_level (junior, mid, senior, lead, director, vp, cxo)
  - professional_email (nullable)
  - email_verification_status (enum)
  - linkedin_url (nullable)
  - source_url (where contact was found)
  - source_type (careers_page, company_website, linkedin, public_directory, other)
  - confidence_score (0-100)
  - is_verified (boolean)
  - last_verified_at (nullable)
  - created_at, updated_at

-- Recruiter profiles (enriched contact info for recruiters specifically)
recruiter_profiles
  - id (PK)
  - company_contact_id (FK, unique)
  - specialization (technical, executive, campus, general, healthcare, etc.)
  - years_experience
  - notable_companies (JSON array)
  - recruitment_focus (JSON array of tech stacks/roles)
  - response_rate_estimate (low, medium, high)
  - preferred_contact_method (email, linkedin, phone)
  - created_at, updated_at

-- Job-to-Company relationship (many jobs can map to one company)
job_company_relationships
  - id (PK)
  - job_id (FK, unique)
  - company_profile_id (FK)
  - matched_by (auto, manual)
  - confidence (0-100)
  - created_at

-- Job-to-Contact relationship (which contacts are relevant for which job)
job_contact_relationships
  - id (PK)
  - job_id (FK)
  - company_contact_id (FK)
  - relevance_score (0-100)
  - relevance_reason (text)
  - is_primary_contact (boolean)
  - created_at

-- Contact sources (audit trail)
contact_sources
  - id (PK)
  - company_contact_id (FK)
  - source_url
  - source_type (enum)
  - extracted_data (JSON)
  - extraction_method (scraper, api, manual)
  - extracted_at

-- Email verification history
contact_verification_history
  - id (PK)
  - company_contact_id (FK)
  - verification_level (enum: SOURCE_VERIFIED, FORMAT_VALID, DOMAIN_CHECKED, MAILBOX_UNCONFIRMED, DELIVERY_CONFIRMED, UNVERIFIED, INVALID)
  - verification_method (dns_mx, smtp_rcpt, published_source, pattern_inferred)
  - details (JSON)
  - verified_at
  - verified_by (system, user)

-- Outreach email drafts
outreach_email_drafts
  - id (PK)
  - user_id (FK)
  - job_id (FK, nullable)
  - company_contact_id (FK, nullable)
  - template_type (application_intro, resume_share, follow_up, connection_request, interview_followup, referral_request, hiring_manager_intro)
  - subject
  - body
  - status (draft, sent, archived)
  - sent_at (nullable)
  - created_at, updated_at

-- Contact research jobs (async background tasks)
contact_research_jobs
  - id (PK)
  - user_id (FK)
  - company_name
  - job_id (FK, nullable)
  - status (pending, running, completed, failed)
  - result_summary (JSON)
  - error_message (nullable)
  - started_at, completed_at
  - created_at
```

---

## 4. Service Architecture

### 4.1 Backend Services

```
app/services/company_intelligence/
├── __init__.py
├── models.py              # SQLAlchemy models (new tables)
├── schemas.py             # Pydantic schemas
├── service.py             # Main orchestration service
├── research_agent.py      # CompanyResearchAgent
├── contact_discovery.py   # HRContactDiscoveryAgent
├── email_verification.py  # EmailVerificationAgent
├── relevance_scoring.py   # ContactRelevanceScorer
├── outreach_generator.py  # OutreachEmailGenerator
└── adapters/              # Source adapters
    ├── __init__.py
    ├── base.py
    ├── careers_page.py
    ├── company_website.py
    ├── linkedin.py
    └── public_directory.py
```

### 4.2 Integration Points

| Existing Module | Integration |
|-----------------|-------------|
| **Jobs** | `job_company_relationships` links jobs to company profiles |
| **Applications** | Auto-trigger research when application created |
| **Resumes** | Use candidate profile + resume for outreach generation |
| **AI Service** | Use `AIService.run()` for LLM tasks with deterministic fallbacks |
| **Browser** | Reuse Playwright automation for permitted scraping |
| **Scrapling** | Reuse JobScraperAdapter patterns for web extraction |

---

## 5. Research Agents

### 5.1 CompanyResearchAgent

**Input**: Company name or job application URL

**Output**: CompanyProfile with:
- Official website (validated)
- Careers page URL
- LinkedIn company page
- Company metadata (size, industry, location, description)
- Public recruitment channels (email aliases, contact forms)
- Source URLs + timestamps

**Implementation**:
1. Search for company name → find official website
2. Crawl website for `/careers`, `/jobs`, `/about`, `/contact`
3. Extract structured data (JSON-LD, meta tags, visible content)
4. Find LinkedIn company page
5. Identify public email aliases: `careers@`, `jobs@`, `talent@`, `recruiting@`, `hr@`
6. Store all source URLs with timestamps

**Constraints**:
- Rate limited (1 req/sec per domain)
- Respect robots.txt
- No auth bypass
- Cache results 7 days

### 5.2 HRContactDiscoveryAgent

**Input**: CompanyProfile (or company name)

**Output**: List of CompanyContacts with:
- Name, title, department
- Professional email (if publicly listed)
- LinkedIn profile URL
- Source URL
- Contact relevance indicators

**Search Priority**:
1. Official careers page → team/recruiter listings
2. Company website → leadership/team/about pages
3. Public directories (company directory pages)
4. Public professional profiles (LinkedIn public view)

**Target Roles**:
- HR Manager, HR Director, VP HR
- Talent Acquisition Manager, Specialist, Lead
- Technical Recruiter, IT Recruiter, Recruiting Lead
- Hiring Manager, Engineering Manager
- Recruitment Coordinator, Sourcer

**Constraints**:
- Only publicly accessible pages
- No login-required content
- Store source attribution

---

## 6. Email Verification System

### 6.1 Verification Levels (Hierarchical)

| Level | Description | Method |
|-------|-------------|--------|
| **SOURCE_VERIFIED** | Published by official company source | Found on careers page, press release, official directory |
| **FORMAT_VALID** | Valid RFC 5322 syntax | Regex validation |
| **DOMAIN_CHECKED** | Domain has valid MX records | DNS MX lookup |
| **MAILBOX_UNCONFIRMED** | Syntax + domain valid, mailbox not confirmed | Default for pattern-matched emails |
| **DELIVERY_CONFIRMED** | Actual delivery confirmation exists | Bounce tracking, read receipt (rare) |
| **UNVERIFIED** | Insufficient evidence | Default for unverified |
| **INVALID** | Known invalid (bounced, domain dead) | Bounce, NXDOMAIN |

### 6.2 Implementation Rules
- ✅ Check DNS MX records (non-intrusive)
- ✅ Validate syntax
- ✅ Mark pattern-inferred emails as UNVERIFIED
- ❌ NO SMTP RCPT TO probing (aggressive)
- ❌ NO mailbox existence claims without proof
- ❌ NO fabricated emails from patterns

---

## 7. Contact Relevance Scoring

**Factors** (weighted sum = 0-100):

| Factor | Weight | Description |
|--------|--------|-------------|
| Role Match | 30% | Title matches target roles (TA, Recruiter, Hiring Manager) |
| Technical Focus | 20% | "Technical Recruiter", "Engineering Recruiter" for tech roles |
| Seniority | 15% | Senior/Lead/Director > Junior/Coordinator |
| Company Affiliation | 15% | Direct employee > agency recruiter |
| Source Reliability | 10% | Careers page > LinkedIn > directory |
| Freshness | 10% | Recent source (< 90 days) > older |

**Output**: Score + Reason + Evidence + Confidence

---

## 8. Outreach Email Generation

### 8.1 Templates

1. **Job Application Introduction** - First contact with recruiter
2. **Resume Sharing** - Send tailored resume
3. **Application Follow-up** - After applying, no response
4. **Recruiter Connection Request** - LinkedIn-style connection
5. **Interview Follow-up** - Post-interview thank you
6. **Referral Request** - Ask for internal referral
7. **Hiring Manager Introduction** - Direct to hiring manager

### 8.2 Input Context
- Candidate profile (skills, experience, summary)
- Selected resume (tailored or base)
- Job description (title, company, requirements)
- Company information (culture, size, recent news)
- Recruiter designation (name, title, department)
- Application status (interested, applied, interviewing)

### 8.3 Safety
- Never auto-send
- User must review/edit before sending
- Store drafts with full audit trail

---

## 9. Frontend Pages

### 9.1 Navigation Addition
Add "Company Intelligence" section to sidebar with icon (Building2 or Search)

### 9.2 Pages

| Page | Route | Description |
|------|-------|-------------|
| Company Research | `/company-intelligence/research` | Search companies, view profiles |
| HR Contacts | `/company-intelligence/contacts` | Browse discovered contacts |
| Recruiter Directory | `/company-intelligence/recruiters` | Filtered recruiter view |
| Contact Verification | `/company-intelligence/verification` | Email verification status |
| Outreach Email Studio | `/company-intelligence/outreach` | Compose/send emails |
| Contact Research History | `/company-intelligence/history` | Audit log |

### 9.3 Job Detail Integration
Add "Company Intelligence" tab/section to `/jobs/:id` showing:
- Company profile card
- HR contacts list
- Recruiter contacts list
- Careers email
- Source links
- Verification badges
- Last research date
- "Draft Outreach Email" button

---

## 10. API Endpoints

```
POST   /api/v1/company-intelligence/research           # Trigger company research
GET    /api/v1/company-intelligence/companies          # List company profiles
GET    /api/v1/company-intelligence/companies/{id}     # Get company profile
GET    /api/v1/company-intelligence/companies/{id}/contacts  # Get contacts
POST   /api/v1/company-intelligence/contacts/discover  # Discover contacts for company
GET    /api/v1/company-intelligence/contacts/{id}      # Get contact details
POST   /api/v1/company-intelligence/contacts/{id}/verify  # Verify email
GET    /api/v1/company-intelligence/jobs/{job_id}/contacts  # Get contacts for job
POST   /api/v1/company-intelligence/outreach/generate  # Generate outreach email
GET    /api/v1/company-intelligence/outreach/templates # List templates
POST   /api/v1/company-intelligence/outreach/drafts    # Save draft
GET    /api/v1/company-intelligence/outreach/drafts    # List drafts
GET    /api/v1/company-intelligence/history            # Research history
```

---

## 11. Implementation Sequence

### Phase 1: Database & Core Models
1. Create SQLAlchemy models
2. Create Alembic migration
3. Create Pydantic schemas

### Phase 2: Research Agents
1. CompanyResearchAgent (with Scrapling adapters)
2. HRContactDiscoveryAgent
3. Source adapter framework

### Phase 3: Verification & Scoring
1. EmailVerificationAgent
2. ContactRelevanceScorer

### Phase 4: Outreach Generation
1. OutreachEmailGenerator with templates
2. Integration with AI service

### Phase 5: API & Services
1. Service orchestration layer
2. API endpoints
3. Background job processing

### Phase 6: Frontend
1. Navigation + page routes
2. Company Intelligence pages
3. JobDetail integration
4. Outreach Email Studio

### Phase 7: Testing & Documentation
1. Unit tests
2. Integration tests
3. E2E tests
4. Update docs

---

## 12. Security & Privacy

- **Data Minimization**: Only collect professional contact info
- **Source Attribution**: Every contact traces to public source URL
- **No Private Data**: No personal emails, phones, addresses
- **Respect robots.txt**: Check before scraping
- **Rate Limiting**: Per-domain delays
- **User Consent**: Explicit approval before outreach
- **Data Retention**: Configurable TTL, user can delete
- **Audit Trail**: All research actions logged

---

## 13. Configuration

```python
# app/core/config.py additions
COMPANY_RESEARCH_CACHE_TTL_DAYS: int = 7
CONTACT_DISCOVERY_RATE_LIMIT: float = 1.0  # req/sec per domain
EMAIL_VERIFICATION_DNS_TIMEOUT: int = 5
MAX_CONTACTS_PER_COMPANY: int = 50
OUTREACH_DRAFT_RETENTION_DAYS: int = 90
```

---

## 14. Future Extensions

- Integration with LinkedIn Sales Navigator API (when authorized)
- CRM sync (HubSpot, Salesforce, Greenhouse)
- Automated follow-up sequences
- Response tracking and analytics
- Team collaboration on contacts
- Referral network mapping