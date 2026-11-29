# HR Contact Discovery Design

**Version:** 1.0
**Date:** 2026-11-28
**Module:** Company Intelligence → HR Contact Discovery

---

## 1. Overview

This document details the HR Contact Discovery Agent that finds publicly available recruitment professionals for a given company.

---

## 2. Discovery Strategy

### 2.1 Source Priority Order

1. **Official Careers Page** (`/careers`, `/jobs`, `/join-us`, `/work-with-us`)
   - Team pages listing recruiters
   - "Meet the Team" sections
   - Recruiter-specific landing pages

2. **Company Website** (root, `/about`, `/team`, `/leadership`, `/people`)
   - Leadership/team directories
   - HR department pages
   - Press releases announcing hires

3. **Public Company Directories**
   - Company-hosted employee directories
   - Alumni pages
   - Conference speaker listings

4. **Public Professional Profiles** (LinkedIn public view)
   - Company search results (public)
   - Employee listings on company page
   - **Note**: Only public, non-login content

### 2.2 Target Role Keywords

| Category | Keywords |
|----------|----------|
| HR Leadership | "HR Manager", "HR Director", "VP HR", "Head of HR", "Chief Human Resources" |
| Talent Acquisition | "Talent Acquisition", "TA Manager", "TA Specialist", "TA Lead", "Recruiting Manager" |
| Technical Recruiting | "Technical Recruiter", "Engineering Recruiter", "IT Recruiter", "Tech Recruiter" |
| General Recruiting | "Recruiter", "Recruitment Specialist", "Recruitment Coordinator", "Sourcer" |
| Hiring Managers | "Hiring Manager", "Engineering Manager", "Engineering Lead", "Technical Lead" |

### 2.3 Extraction Patterns

**From HTML**:
- Structured data (JSON-LD `Person`, `Organization`)
- Meta tags (`og:description`, `description`)
- Visible text content near role keywords
- Link hrefs to LinkedIn profiles
- Email addresses in `mailto:` links or visible text

**From JSON-LD**:
```json
{
  "@type": "Person",
  "name": "Jane Smith",
  "jobTitle": "Senior Technical Recruiter",
  "worksFor": {"@type": "Organization", "name": "Acme Corp"},
  "email": "jane.smith@acme.com",
  "url": "https://linkedin.com/in/janesmith"
}
```

---

## 3. Adapter Framework

### 3.1 Base Adapter Interface

```python
class ContactSourceAdapter(ABC):
    name: str
    priority: int  # Lower = higher priority
    
    @abstractmethod
    def discover(self, company_profile: CompanyProfile) -> list[ContactCandidate]:
        """Return discovered contact candidates."""
    
    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Check if this adapter can process the URL."""
```

### 3.2 ContactCandidate Dataclass

```python
@dataclass
class ContactCandidate:
    full_name: str
    job_title: str
    department: str | None
    company_name: str
    professional_email: str | None
    linkedin_url: str | None
    source_url: str
    source_type: ContactSourceType
    raw_data: dict
    confidence: float  # 0-1
```

### 3.3 Concrete Adapters

| Adapter | Source Type | Handles |
|---------|-------------|---------|
| `CareersPageAdapter` | `careers_page` | `/careers*`, `/jobs*`, `/join-us*` |
| `CompanyWebsiteAdapter` | `company_website` | Root, `/about`, `/team`, `/leadership` |
| `PublicDirectoryAdapter` | `public_directory` | Known directory patterns |
| `LinkedInPublicAdapter` | `linkedin` | Public LinkedIn company pages |

---

## 4. Deduplication Strategy

### 4.1 Identity Keys

Primary: `(normalized_name, company_name, job_title)`
Secondary: `(email, company_name)` if email present
Tertiary: `(linkedin_url,)`

### 4.2 Normalization

```python
def normalize_name(name: str) -> str:
    return re.sub(r'[^\w\s]', '', name.lower()).strip()

def normalize_email(email: str) -> str:
    return email.lower().strip()

def normalize_linkedin(url: str) -> str:
    # Extract username from various LinkedIn URL formats
    match = re.search(r'linkedin\.com/in/([^/?#]+)', url)
    return match.group(1) if match else url.lower()
```

### 4.3 Merge Logic

When duplicate detected:
- Keep highest confidence source
- Merge source URLs (array)
- Update `last_seen_at` to most recent
- Preserve all raw_data for audit

---

## 5. Rate Limiting & Politeness

- **Per-domain delay**: 1.5 seconds between requests
- **Concurrent domains**: Max 3 simultaneous
- **Respect robots.txt**: Check before each domain
- **User-Agent**: Identify as AI Career Agent research bot
- **Retry**: Exponential backoff (1s, 2s, 4s) max 3 retries
- **Timeout**: 30 seconds per request

---

## 6. Error Handling

| Error Type | Action |
|------------|--------|
| 404/410 | Mark source as unavailable, continue |
| 403/429 | Back off, retry with longer delay |
| 5xx | Retry with exponential backoff |
| Timeout | Retry once, then skip |
| Parse Error | Log, continue with other sources |
| CAPTCHA/Block | Mark domain as blocked, don't retry |

---

## 7. Output & Storage

Each discovered contact creates:
1. `CompanyContact` record (or updates existing)
2. `ContactSource` record (audit trail)
3. Link to `CompanyProfile`

Contact fields populated:
- `full_name`, `job_title`, `department`
- `professional_email` (may be null)
- `linkedin_url` (may be null)
- `source_url`, `source_type`
- `confidence_score` (from adapter + source priority)
- `is_verified = False` (initially)
- `verification_status = "UNVERIFIED"`

---

## 8. Integration with CompanyResearchAgent

Flow:
```
CompanyResearchAgent
    → Finds official website, careers page, LinkedIn
    → Stores CompanyProfile with URLs
    → Triggers HRContactDiscoveryAgent
        → Uses adapters for each discovered URL
        → Aggregates and deduplicates contacts
        → Stores CompanyContact records
    → Returns enriched CompanyProfile with contacts
```

---

## 9. Testing Strategy

### 9.1 Unit Tests
- Adapter `can_handle()` logic
- Name/email/LinkedIn normalization
- Deduplication merge logic
- Confidence scoring

### 9.2 Integration Tests
- Mock HTTP responses for each adapter
- Full discovery flow with test company
- Rate limiting behavior
- robots.txt compliance

### 9.3 Test Fixtures
- Sample careers pages (HTML)
- Sample JSON-LD structured data
- Sample LinkedIn public pages
- Edge cases: no contacts, many duplicates, blocked domains