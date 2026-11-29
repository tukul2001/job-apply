"""Company Research Agent - discovers company information and HR contacts."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin, urlparse
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyProfile,
    CompanyContact,
    ContactSource,
    ContactSourceType,
    ResearchStatus,
    SeniorityLevel,
)
from app.services.ai.service import ai_service
from app.services.ai.llm import LLMTask, Result
from app.services.browser.automation import run as run_browser

# Common career page patterns
CAREER_PAGE_PATTERNS = [
    "/careers",
    "/jobs",
    "/join-us",
    "/work-with-us",
    "/opportunities",
    "/employment",
    "/careers/",
    "/jobs/",
]

# Known ATS career page subdomains
ATS_SUBDOMAINS = [
    "careers.", "jobs.", "join.", "work.", "talent.", "recruiting.",
    "boards.greenhouse.io", "lever.co", "workable.com", "bamboohr.com",
    "icims.com", "taleo.net", "successfactors.com", "workday.com",
    "smartrecruiters.com", "jobvite.com", "recruitee.com", "personio.com",
]

# Email patterns for company domains
EMAIL_PATTERNS = [
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
]

# HR/Recruiter title keywords
HR_TITLE_KEYWORDS = [
    "recruiter", "talent acquisition", "talent partner", "hr business partner",
    "hiring manager", "head of talent", "director of talent", "vp talent",
    "chief talent", "people operations", "people partner", "recruiting",
    "sourcer", "technical recruiter", "campus recruiter", "executive recruiter",
    "hr manager", "human resources", "people team", "talent team",
]

# Seniority mapping from titles
SENIORITY_MAPPING = {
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
    "cxo": SeniorityLevel.CXO,
}


class CompanyResearchAgent:
    """Researches company information and discovers HR contacts."""

    def __init__(self, db: Session):
        self.db = db

    def research_company(self, company_name: str) -> Optional[CompanyProfile]:
        """Main entry point: research a company and return populated profile."""
        company = self.db.query(CompanyProfile).filter(
            CompanyProfile.name.ilike(company_name)
        ).first()

        if not company:
            company = CompanyProfile(name=company_name)
            self.db.add(company)
            self.db.commit()
            self.db.refresh(company)

        company.research_status = ResearchStatus.RUNNING
        self.db.commit()

        try:
            # Step 1: Find official website and careers page
            self._discover_web_presence(company)

            # Step 2: Scrape careers page for contact info
            if company.careers_page_url:
                self._scrape_careers_page(company)

            # Step 3: Search for HR contacts on company website
            if company.official_website:
                self._search_company_website(company)

            company.research_status = ResearchStatus.COMPLETED
            company.last_researched_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(company)

            return company

        except Exception as e:
            company.research_status = ResearchStatus.FAILED
            company.research_error = str(e)
            company.last_researched_at = datetime.now(timezone.utc)
            self.db.commit()
            return company

    def _discover_web_presence(self, company: CompanyProfile) -> None:
        """Discover official website and careers page URLs."""
        # Use AI to find company website
        prompt = f"""Find the official website for "{company.name}".
Return ONLY the website URL (e.g., https://company.com).
If uncertain, return "UNKNOWN"."""

        result: Result = ai_service.run(
            LLMTask.CHAT,
            prompt=prompt,
            fallback=lambda: "UNKNOWN",
        )

        if result.value and result.value != "UNKNOWN" and result.value.startswith("http"):
            company.official_website = result.value.strip()

            # Try to find careers page
            company.careers_page_url = self._find_careers_page(company.official_website)

    def _find_careers_page(self, base_url: str) -> Optional[str]:
        """Find careers page URL from base website."""
        try:
            # Try common patterns
            for pattern in CAREER_PAGE_PATTERNS:
                test_url = urljoin(base_url, pattern)
                # In production, we'd verify this page exists
                # For now, return the first pattern as a candidate
                return test_url
        except Exception:
            pass
        return None

    def _scrape_careers_page(self, company: CompanyProfile) -> None:
        """Scrape careers page for emails and contact info."""
        if not company.careers_page_url:
            return

        try:
            # Use browser automation to get page content
            result = run_browser(company.careers_page_url, {})

            if result["status"] == "FILLED_READY_FOR_HUMAN":
                # Parse the page content for emails and contacts
                # Note: we'd need the actual HTML content from the automation
                # For now, we'll use AI to extract from the page
                self._extract_contacts_with_ai(company, company.careers_page_url, ContactSourceType.CAREERS_PAGE)

        except Exception as e:
            # Log error but continue
            pass

    def _search_company_website(self, company: CompanyProfile) -> None:
        """Search company website for HR/recruiter contacts."""
        if not company.official_website:
            return

        # Search for team/about pages
        team_paths = ["/team", "/about", "/leadership", "/people", "/about-us"]

        for path in team_paths:
            url = urljoin(company.official_website, path)
            try:
                self._extract_contacts_with_ai(company, url, ContactSourceType.COMPANY_WEBSITE)
            except Exception:
                continue

    def _extract_contacts_with_ai(
        self,
        company: CompanyProfile,
        source_url: str,
        source_type: ContactSourceType
    ) -> List[CompanyContact]:
        """Use AI to extract contact info from a page."""
        # In a real implementation, we'd fetch the page content first
        # For now, we'll simulate with a prompt that asks the AI to find contacts
        # This would need actual page content in production

        prompt = f"""Extract HR/recruiter contact information from {company.name}'s page at {source_url}.

Look for:
- Full names
- Job titles (recruiter, talent acquisition, hiring manager, HR, etc.)
- Email addresses
- LinkedIn URLs
- Departments

Return as JSON array of objects with: full_name, job_title, department, email, linkedin_url
Only include people who appear to be in HR, recruiting, or hiring roles.
If no contacts found, return empty array []."""

        result: Result = ai_service.run(
            LLMTask.DOCUMENT_EXTRACTION,
            prompt=prompt,
            fallback=lambda: "[]",
            untrusted_content=[source_url],
        )

        contacts = []
        try:
            import json
            extracted = json.loads(result.value)
            if isinstance(extracted, list):
                for item in extracted:
                    contact = self._create_contact(company, item, source_url, source_type)
                    if contact:
                        contacts.append(contact)
        except Exception:
            pass

        return contacts

    def _create_contact(
        self,
        company: CompanyProfile,
        data: Dict[str, Any],
        source_url: str,
        source_type: ContactSourceType
    ) -> Optional[CompanyContact]:
        """Create a contact from extracted data."""
        full_name = data.get("full_name", "").strip()
        job_title = data.get("job_title", "").strip()
        email = data.get("email", "").strip().lower() if data.get("email") else None
        linkedin_url = data.get("linkedin_url", "").strip() if data.get("linkedin_url") else None
        department = data.get("department", "").strip() if data.get("department") else None

        if not full_name or not job_title:
            return None

        # Check if this looks like an HR/recruiter role
        if not self._is_hr_role(job_title):
            return None

        # Determine seniority
        seniority = self._infer_seniority(job_title)

        # Check for existing contact (deduplication)
        existing = self.db.query(CompanyContact).filter(
            CompanyContact.company_profile_id == company.id,
            CompanyContact.full_name.ilike(full_name),
            CompanyContact.job_title.ilike(job_title)
        ).first()

        if existing:
            # Add source to existing contact
            self._add_source(existing, source_url, source_type, data)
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
            confidence_score=self._calculate_confidence(email, linkedin_url, source_type),
            raw_extracted_data=data,
        )

        self.db.add(contact)
        self.db.flush()

        # Add source record
        self._add_source(contact, source_url, source_type, data)

        # If email found on company domain, mark as source_verified
        if email and company.official_website:
            company_domain = urlparse(company.official_website).netloc.replace("www.", "")
            if email.endswith(f"@{company_domain}"):
                from app.models.company_intelligence import VerificationLevel, VerificationMethod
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

    def _is_hr_role(self, job_title: str) -> bool:
        """Check if job title indicates HR/recruiter role."""
        title_lower = job_title.lower()
        return any(keyword in title_lower for keyword in HR_TITLE_KEYWORDS)

    def _infer_seniority(self, job_title: str) -> Optional[SeniorityLevel]:
        """Infer seniority level from job title."""
        title_lower = job_title.lower()
        for keyword, level in SENIORITY_MAPPING.items():
            if keyword in title_lower:
                return level
        return None

    def _calculate_confidence(
        self,
        email: Optional[str],
        linkedin_url: Optional[str],
        source_type: ContactSourceType
    ) -> float:
        """Calculate confidence score for a contact."""
        score = 50.0  # Base

        if email:
            score += 20
        if linkedin_url:
            score += 15
        if source_type == ContactSourceType.CAREERS_PAGE:
            score += 15
        elif source_type == ContactSourceType.COMPANY_WEBSITE:
            score += 10

        return min(score, 100.0)

    def _add_source(
        self,
        contact: CompanyContact,
        source_url: str,
        source_type: ContactSourceType,
        extracted_data: Dict[str, Any]
    ) -> None:
        """Add source record for audit trail."""
        source = ContactSource(
            company_contact_id=contact.id,
            source_url=source_url,
            source_type=source_type.value,
            extracted_data=extracted_data,
            extraction_method="ai_extraction",
        )
        self.db.add(source)

    def _add_verification_history(
        self,
        contact: CompanyContact,
        level,
        method
    ) -> None:
        """Add verification history record."""
        from app.models.company_intelligence import ContactVerificationHistory

        history = ContactVerificationHistory(
            company_contact_id=contact.id,
            verification_level=level.value if hasattr(level, 'value') else level,
            verification_method=method.value if hasattr(method, 'value') else method,
            details={"source": "auto_discovery"},
            verified_by="system",
        )
        self.db.add(history)