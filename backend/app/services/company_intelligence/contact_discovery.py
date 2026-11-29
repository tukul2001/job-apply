"""HR Contact Discovery Agent with pluggable source adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Protocol
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyProfile,
    CompanyContact,
    ContactSource,
    ContactSourceType,
    SeniorityLevel,
    VerificationLevel,
    VerificationMethod,
)
from app.services.ai.service import ai_service
from app.services.ai.llm import LLMTask, Result

# =============================================================================
# Adapter Interface
# =============================================================================

class ContactSourceAdapter(Protocol):
    """Protocol for contact discovery adapters."""

    name: str
    source_type: ContactSourceType

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        """Discover contacts for a company. Returns list of contact dicts."""
        ...


class BaseContactAdapter:
    """Base adapter with common functionality."""

    name: str = "base"
    source_type: ContactSourceType = ContactSourceType.OTHER
    rate_limit_per_minute: int = 30
    requires_auth: bool = False

    def __init__(self, db: Session):
        self.db = db
        self._last_request = 0.0

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        """Default implementation - override in subclasses."""
        return []

    def _rate_limit(self) -> None:
        """Enforce rate limiting."""
        import time
        elapsed = time.time() - self._last_request
        min_interval = 60.0 / self.rate_limit_per_minute
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self._last_request = time.time()

    def _run_ai(self, prompt: str, untrusted: str) -> Result:
        """Run AI extraction on provided content."""
        return ai_service.run(
            LLMTask.DOCUMENT_EXTRACTION,
            prompt=prompt,
            fallback=lambda: "[]",
            untrusted_content=[untrusted] if untrusted else [],
        )


# =============================================================================
# Concrete Adapters
# =============================================================================

class CareersPageAdapter(BaseContactAdapter):
    """Extract contacts from company careers page."""

    name = "careers_page"
    source_type = ContactSourceType.CAREERS_PAGE
    rate_limit_per_minute = 20

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        if not company.careers_page_url:
            return []

        self._rate_limit()

        prompt = f"""Extract HR/recruiter contact information from {company.name}'s careers page: {company.careers_page_url}

Look for:
- Recruiter names and titles
- Talent acquisition team members
- Hiring manager contacts
- HR department emails
- Any "contact us" or "recruiting team" emails
- LinkedIn profiles for recruiters

Return as JSON array of objects with: full_name, job_title, department, email, linkedin_url, confidence (0-100)
Only include people in recruiting, talent acquisition, or hiring roles.
If no contacts found, return empty array []."""

        result: Result = self._run_ai(prompt, company.careers_page_url)

        contacts = []
        try:
            import json
            extracted = json.loads(result.value)
            if isinstance(extracted, list):
                for item in extracted:
                    item["source_url"] = company.careers_page_url
                    contacts.append(item)
        except Exception:
            pass

        return contacts


class CompanyWebsiteAdapter(BaseContactAdapter):
    """Extract contacts from company website (team, about, leadership pages)."""

    name = "company_website"
    source_type = ContactSourceType.COMPANY_WEBSITE
    rate_limit_per_minute = 20

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        if not company.official_website:
            return []

        contacts = []
        team_paths = ["/team", "/about", "/leadership", "/people", "/about-us", "/our-team"]

        for path in team_paths:
            url = f"{company.official_website.rstrip('/')}{path}"
            self._rate_limit()

            prompt = f"""Extract HR/recruiter contact information from {company.name}'s page: {url}

Look for team members with roles in:
- Recruiting / Talent Acquisition
- Human Resources / People Operations
- Hiring Managers
- Department Heads who hire

Return as JSON array of objects with: full_name, job_title, department, email, linkedin_url, confidence (0-100)
Only include people in recruiting, HR, or hiring roles.
If no relevant contacts found, return empty array []."""

            result: Result = self._run_ai(prompt, url)

            try:
                import json
                extracted = json.loads(result.value)
                if isinstance(extracted, list):
                    for item in extracted:
                        item["source_url"] = url
                        contacts.append(item)
            except Exception:
                continue

        return contacts


class LinkedInAdapter(BaseContactAdapter):
    """LinkedIn contact discovery (requires human-in-the-loop)."""

    name = "linkedin"
    source_type = ContactSourceType.LINKEDIN
    rate_limit_per_minute = 10
    requires_auth = True

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        # LinkedIn scraping requires explicit user action
        # This adapter provides the framework for when user provides LinkedIn data
        search_query = kwargs.get("search_query", f"{company.name} recruiter")

        prompt = f"""The user wants to find HR/recruiter contacts at {company.name} via LinkedIn.
Search query: {search_query}

Provide instructions for the user to manually find contacts on LinkedIn.
Return as JSON with: instructions (string), search_url (string), tips (array of strings)"""

        result: Result = self._run_ai(prompt, "")

        try:
            import json
            return [json.loads(result.value)]
        except Exception:
            return [{
                "instructions": f"Search LinkedIn for '{company.name} recruiter' or '{company.name} talent acquisition'",
                "search_url": f"https://www.linkedin.com/search/results/people/?keywords={company.name}%20recruiter",
                "tips": [
                    "Filter by current company",
                    "Look for 'Talent Acquisition', 'Recruiter', 'Hiring Manager' titles",
                    "Connect and request email if appropriate",
                    "Save profiles for later reference"
                ]
            }]


class PublicDirectoryAdapter(BaseContactAdapter):
    """Search public directories and professional networks."""

    name = "public_directory"
    source_type = ContactSourceType.PUBLIC_DIRECTORY
    rate_limit_per_minute = 30

    def discover(self, company: CompanyProfile, **kwargs) -> List[Dict[str, Any]]:
        # This would integrate with services like Hunter.io, Apollo, etc.
        # For now, return guidance for manual search

        prompt = f"""Provide search strategies to find recruiter contacts for {company.name} using public sources.
Return as JSON with: strategies (array of objects with name, url, description)"""

        result: Result = self._run_ai(prompt, "")

        try:
            import json
            data = json.loads(result.value)
            return data.get("strategies", [])
        except Exception:
            return [
                {
                    "name": "Google Search",
                    "url": f"https://www.google.com/search?q={company.name}+recruiter+email",
                    "description": "Search for recruiter emails posted publicly"
                },
                {
                    "name": "Company Press Releases",
                    "url": f"https://www.google.com/search?q=site:{company.official_website}+press+release+recruiter" if company.official_website else "",
                    "description": "Check press releases for HR contact info"
                }
            ]


# =============================================================================
# Adapter Registry
# =============================================================================

class AdapterRegistry:
    """Registry of contact discovery adapters."""

    def __init__(self, db: Session):
        self.db = db
        self._adapters: Dict[str, BaseContactAdapter] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        self.register(CareersPageAdapter(self.db))
        self.register(CompanyWebsiteAdapter(self.db))
        self.register(LinkedInAdapter(self.db))
        self.register(PublicDirectoryAdapter(self.db))

    def register(self, adapter: BaseContactAdapter) -> None:
        self._adapters[adapter.name] = adapter

    def get(self, name: str) -> Optional[BaseContactAdapter]:
        return self._adapters.get(name)

    def all(self) -> List[BaseContactAdapter]:
        return list(self._adapters.values())

    def names(self) -> List[str]:
        return list(self._adapters.keys())


# =============================================================================
# HR Contact Discovery Agent
# =============================================================================

class HRContactDiscoveryAgent:
    """Orchestrates contact discovery across all adapters."""

    def __init__(self, db: Session):
        self.db = db
        self.registry = AdapterRegistry(db)

    def discover(
        self,
        company: CompanyProfile,
        source_urls: Optional[List[str]] = None,
        adapter_names: Optional[List[str]] = None
    ) -> List[CompanyContact]:
        """Discover contacts using all or specified adapters."""
        adapters = self._get_adapters(adapter_names)
        all_contacts = []

        for adapter in adapters:
            try:
                raw_contacts = adapter.discover(company)
                for raw in raw_contacts:
                    contact = self._create_or_update_contact(company, raw, adapter.source_type)
                    if contact:
                        all_contacts.append(contact)
            except Exception as e:
                # Log error but continue with other adapters
                pass

        # Deduplicate across all sources
        return self._deduplicate_contacts(all_contacts)

    def discover_with_adapter(
        self,
        company: CompanyProfile,
        adapter_name: str,
        **kwargs
    ) -> List[CompanyContact]:
        """Run discovery with a specific adapter."""
        adapter = self.registry.get(adapter_name)
        if not adapter:
            raise ValueError(f"Unknown adapter: {adapter_name}")

        raw_contacts = adapter.discover(company, **kwargs)
        contacts = []
        for raw in raw_contacts:
            contact = self._create_or_update_contact(company, raw, adapter.source_type)
            if contact:
                contacts.append(contact)

        return self._deduplicate_contacts(contacts)

    def _get_adapters(self, adapter_names: Optional[List[str]]) -> List[BaseContactAdapter]:
        if adapter_names:
            return [self.registry.get(name) for name in adapter_names if self.registry.get(name)]
        return self.registry.all()

    def _create_or_update_contact(
        self,
        company: CompanyProfile,
        raw: Dict[str, Any],
        source_type: ContactSourceType
    ) -> Optional[CompanyContact]:
        """Create or update contact from raw adapter data."""
        full_name = raw.get("full_name", "").strip()
        job_title = raw.get("job_title", "").strip()
        email = raw.get("email", "").strip().lower() if raw.get("email") else None
        linkedin_url = raw.get("linkedin_url", "").strip() if raw.get("linkedin_url") else None
        department = raw.get("department", "").strip() if raw.get("department") else None
        source_url = raw.get("source_url", "")
        confidence = raw.get("confidence", 50.0)

        if not full_name or not job_title:
            return None

        # Check if HR role
        if not self._is_hr_role(job_title):
            return None

        # Infer seniority
        seniority = self._infer_seniority(job_title)

        # Deduplication: match by email first, then by name + company
        existing = None
        if email:
            # Match by email (most reliable identifier)
            existing = self.db.query(CompanyContact).filter(
                CompanyContact.company_profile_id == company.id,
                CompanyContact.professional_email == email
            ).first()

        if not existing and full_name:
            # Fallback: match by name + company
            existing = self.db.query(CompanyContact).filter(
                CompanyContact.company_profile_id == company.id,
                CompanyContact.full_name.ilike(full_name)
            ).first()

        if existing:
            # Update with new info
            updated = False
            if email and not existing.professional_email:
                existing.professional_email = email
                updated = True
            if linkedin_url and not existing.linkedin_url:
                existing.linkedin_url = linkedin_url
                updated = True
            if confidence > existing.confidence_score:
                existing.confidence_score = confidence
                updated = True
            if job_title != existing.job_title:
                existing.job_title = job_title
                updated = True

            # Add source record
            self._add_source(existing, source_url, source_type, raw)

            self.db.commit()
            self.db.refresh(existing)

            return existing

        # Create new contact
        contact = CompanyContact(
            company_profile_id=company.id,
            full_name=full_name,
            job_title=job_title,
            department=department,
            seniority_level=seniority.value if seniority else None,
            professional_email=email,
            linkedin_url=linkedin_url,
            source_url=source_url,
            source_type=source_type.value,
            confidence_score=confidence,
            raw_extracted_data=raw,
        )

        self.db.add(contact)
        self.db.flush()

        # Add source record
        self._add_source(contact, source_url, source_type, raw)

        # Auto-verify if email on company domain
        if email and company.official_website:
            from urllib.parse import urlparse
            company_domain = urlparse(company.official_website).netloc.replace("www.", "")
            if email.endswith(f"@{company_domain}"):
                contact.email_verification_status = VerificationLevel.SOURCE_VERIFIED.value
                contact.verification_details = {
                    "source_url": source_url,
                    "method": VerificationMethod.PUBLISHED_SOURCE.value,
                    "company_domain": company_domain,
                }
                contact.is_verified = True
                contact.last_verified_at = datetime.now(timezone.utc)
                self._add_verification_history(contact, VerificationLevel.SOURCE_VERIFIED, VerificationMethod.PUBLISHED_SOURCE)

        self.db.commit()
        self.db.refresh(contact)
        return contact

    def _deduplicate_contacts(self, contacts: List[CompanyContact]) -> List[CompanyContact]:
        """Deduplicate contacts by email or LinkedIn."""
        seen_emails = set()
        seen_linkedin = set()
        unique = []

        for contact in contacts:
            email_key = contact.professional_email.lower() if contact.professional_email else None
            linkedin_key = contact.linkedin_url.lower() if contact.linkedin_url else None

            is_dup = False
            if email_key and email_key in seen_emails:
                is_dup = True
            if linkedin_key and linkedin_key in seen_linkedin:
                is_dup = True

            if not is_dup:
                if email_key:
                    seen_emails.add(email_key)
                if linkedin_key:
                    seen_linkedin.add(linkedin_key)
                unique.append(contact)

        return unique

    def _is_hr_role(self, job_title: str) -> bool:
        hr_keywords = [
            "recruiter", "talent acquisition", "talent partner", "hr business partner",
            "hiring manager", "head of talent", "director of talent", "vp talent",
            "chief talent", "people operations", "people partner", "recruiting",
            "sourcer", "technical recruiter", "campus recruiter", "executive recruiter",
            "hr manager", "human resources", "people team", "talent team",
        ]
        title_lower = job_title.lower()
        return any(keyword in title_lower for keyword in hr_keywords)

    def _infer_seniority(self, job_title: str) -> Optional[SeniorityLevel]:
        mapping = {
            "intern": SeniorityLevel.JUNIOR,
            "junior": SeniorityLevel.JUNIOR,
            "associate": SeniorityLevel.JUNIOR,
            "senior": SeniorityLevel.SENIOR,
            "lead": SeniorityLevel.LEAD,
            "principal": SeniorityLevel.LEAD,
            "manager": SeniorityLevel.MID,
            "director": SeniorityLevel.DIRECTOR,
            "vp": SeniorityLevel.VP,
            "vice president": SeniorityLevel.VP,
            "head": SeniorityLevel.DIRECTOR,
            "chief": SeniorityLevel.CXO,
        }
        title_lower = job_title.lower()
        for keyword, level in mapping.items():
            if keyword in title_lower:
                return level
        return None

    def _add_source(
        self,
        contact: CompanyContact,
        source_url: str,
        source_type: ContactSourceType,
        extracted_data: Dict[str, Any]
    ) -> None:
        if not source_url:
            return
        source = ContactSource(
            company_contact_id=contact.id,
            source_url=source_url,
            source_type=source_type.value,
            extracted_data=extracted_data,
            extraction_method="adapter",
        )
        self.db.add(source)

    def _add_verification_history(
        self,
        contact: CompanyContact,
        level,
        method
    ) -> None:
        from app.models.company_intelligence import ContactVerificationHistory

        history = ContactVerificationHistory(
            company_contact_id=contact.id,
            verification_level=level.value if hasattr(level, 'value') else level,
            verification_method=method.value if hasattr(method, 'value') else method,
            details={"source": "auto_discovery"},
            verified_by="system",
        )
        self.db.add(history)

    def _run_ai(self, prompt: str, untrusted: str) -> Result:
        return ai_service.run(
            LLMTask.DOCUMENT_EXTRACTION,
            prompt=prompt,
            fallback=lambda: "[]",
            untrusted_content=[untrusted] if untrusted else [],
        )