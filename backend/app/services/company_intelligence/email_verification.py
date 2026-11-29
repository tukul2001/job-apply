"""Email Verification Agent - multi-level verification without aggressive probing."""
from __future__ import annotations

import re
import dns.resolver
import dns.exception
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyContact,
    ContactVerificationHistory,
    VerificationLevel,
    VerificationMethod,
)
from app.services.ai.service import ai_service
from app.services.ai.llm import LLMTask, Result

# Email regex for format validation
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)

# Cache for DNS MX lookups (in-memory, would use Redis in production)
_mx_cache: Dict[str, Tuple[bool, float]] = {}
_MX_CACHE_TTL = 86400  # 24 hours


class EmailVerificationAgent:
    """Performs honest, multi-level email verification."""

    def __init__(self, db: Session):
        self.db = db

    def verify(self, contact: CompanyContact) -> CompanyContact:
        """Run full verification pipeline on a contact's email."""
        email = contact.professional_email
        if not email:
            contact.email_verification_status = VerificationLevel.UNVERIFIED.value
            self._record_verification(contact, VerificationLevel.UNVERIFIED, VerificationMethod.DNS_MX, {"error": "no email"})
            self.db.commit()
            return contact

        # Step 1: Syntax check
        if not self._check_syntax(email):
            contact.email_verification_status = VerificationLevel.INVALID.value
            contact.is_verified = False
            self._record_verification(contact, VerificationLevel.INVALID, VerificationMethod.DNS_MX, {"error": "invalid syntax"})
            self.db.commit()
            return contact

        # Step 2: Check if already source verified (from discovery)
        if contact.email_verification_status == VerificationLevel.SOURCE_VERIFIED.value:
            # Already at highest level
            self.db.commit()
            return contact

        # Step 3: Domain/MX check
        domain = email.split("@")[1]
        has_mx = self._check_mx_records(domain)

        if not has_mx:
            contact.email_verification_status = VerificationLevel.INVALID.value
            contact.is_verified = False
            self._record_verification(contact, VerificationLevel.INVALID, VerificationMethod.DNS_MX, {"domain": domain, "mx_found": False})
            self.db.commit()
            return contact

        # Step 4: Determine verification level
        # If we found the email on a company source, it's SOURCE_VERIFIED
        if contact.email_verification_status == VerificationLevel.SOURCE_VERIFIED.value:
            self.db.commit()
            return contact

        # If email was pattern-inferred, mark as MAILBOX_UNCONFIRMED
        if contact.verification_details and contact.verification_details.get("pattern_inferred"):
            contact.email_verification_status = VerificationLevel.MAILBOX_UNCONFIRMED.value
            self._record_verification(contact, VerificationLevel.MAILBOX_UNCONFIRMED, VerificationMethod.PATTERN_INFERRED, {
                "domain": domain,
                "mx_found": True,
                "pattern": contact.verification_details.get("pattern"),
            })
            self.db.commit()
            return contact

        # Otherwise, domain checked but mailbox unconfirmed
        contact.email_verification_status = VerificationLevel.DOMAIN_CHECKED.value
        contact.verification_details = {
            "domain": domain,
            "mx_found": True,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
        self._record_verification(contact, VerificationLevel.DOMAIN_CHECKED, VerificationMethod.DNS_MX, {
            "domain": domain,
            "mx_found": True,
        })

        contact.last_verified_at = datetime.now(timezone.utc)
        contact.is_verified = False  # Not fully verified without source or delivery confirmation
        self.db.commit()
        return contact

    def _check_syntax(self, email: str) -> bool:
        """Check email syntax (FORMAT_VALID level)."""
        return bool(EMAIL_REGEX.match(email))

    def _check_mx_records(self, domain: str) -> bool:
        """Check if domain has valid MX records (DOMAIN_CHECKED level)."""
        # Check cache
        import time
        if domain in _mx_cache:
            result, cached_at = _mx_cache[domain]
            if time.time() - cached_at < _MX_CACHE_TTL:
                return result

        try:
            answers = dns.resolver.resolve(domain, 'MX', lifetime=5.0)
            result = len(answers) > 0
            _mx_cache[domain] = (result, time.time())
            return result
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.exception.Timeout, dns.exception.DNSException):
            _mx_cache[domain] = (False, time.time())
            return False

    def verify_pattern_inferred(self, contact: CompanyContact, pattern: str) -> CompanyContact:
        """Mark an email as pattern-inferred (MAILBOX_UNCONFIRMED)."""
        if not contact.professional_email:
            return contact

        if not self._check_syntax(contact.professional_email):
            contact.email_verification_status = VerificationLevel.INVALID.value
            self.db.commit()
            return contact

        domain = contact.professional_email.split("@")[1]
        has_mx = self._check_mx_records(domain)

        if not has_mx:
            contact.email_verification_status = VerificationLevel.INVALID.value
            self.db.commit()
            return contact

        contact.email_verification_status = VerificationLevel.MAILBOX_UNCONFIRMED.value
        contact.verification_details = {
            "domain": domain,
            "mx_found": True,
            "pattern": pattern,
            "inferred_at": datetime.now(timezone.utc).isoformat(),
        }
        self._record_verification(contact, VerificationLevel.MAILBOX_UNCONFIRMED, VerificationMethod.PATTERN_INFERRED, {
            "domain": domain,
            "mx_found": True,
            "pattern": pattern,
        })
        contact.last_verified_at = datetime.now(timezone.utc)
        self.db.commit()
        return contact

    def mark_delivery_confirmed(self, contact: CompanyContact, method: str = "user_confirmed") -> CompanyContact:
        """Mark email as delivery confirmed (DELIVERY_CONFIRMED level)."""
        if method == "user_confirmed":
            verify_method = VerificationMethod.USER_CONFIRMED
        elif method == "bounce_tracking":
            verify_method = VerificationMethod.BOUNCE_TRACKING
        else:
            verify_method = VerificationMethod.USER_CONFIRMED

        contact.email_verification_status = VerificationLevel.DELIVERY_CONFIRMED.value
        contact.is_verified = True
        contact.last_verified_at = datetime.now(timezone.utc)
        self._record_verification(contact, VerificationLevel.DELIVERY_CONFIRMED, verify_method, {
            "confirmed_by": "user",
            "method": method,
        })
        self.db.commit()
        return contact

    def mark_invalid(self, contact: CompanyContact, reason: str) -> CompanyContact:
        """Mark email as invalid."""
        contact.email_verification_status = VerificationLevel.INVALID.value
        contact.is_verified = False
        self._record_verification(contact, VerificationLevel.INVALID, VerificationMethod.DNS_MX, {"reason": reason})
        self.db.commit()
        return contact

    def _record_verification(
        self,
        contact: CompanyContact,
        level: VerificationLevel,
        method: VerificationMethod,
        details: Dict[str, Any]
    ) -> None:
        """Record verification attempt in history."""
        history = ContactVerificationHistory(
            company_contact_id=contact.id,
            verification_level=level.value if hasattr(level, 'value') else level,
            verification_method=method.value if hasattr(method, 'value') else method,
            details=details,
            verified_by="system",
        )
        self.db.add(history)

    def get_verification_history(self, contact_id: int) -> list:
        """Get verification history for a contact."""
        return self.db.query(ContactVerificationHistory).filter(
            ContactVerificationHistory.company_contact_id == contact_id
        ).order_by(ContactVerificationHistory.verified_at.desc()).all()

    def bulk_verify(self, contact_ids: list[int]) -> Dict[str, Any]:
        """Verify multiple contacts."""
        results = []
        summary = {"source_verified": 0, "domain_checked": 0, "mailbox_unconfirmed": 0, "invalid": 0, "errors": 0}

        for contact_id in contact_ids:
            try:
                contact = self.db.get(CompanyContact, contact_id)
                if not contact:
                    results.append({"contact_id": contact_id, "error": "not found"})
                    summary["errors"] += 1
                    continue

                contact = self.verify(contact)

                results.append({
                    "contact_id": contact.id,
                    "email": contact.professional_email,
                    "status": contact.email_verification_status,
                })

                status = contact.email_verification_status
                if status == VerificationLevel.SOURCE_VERIFIED.value:
                    summary["source_verified"] += 1
                elif status == VerificationLevel.DOMAIN_CHECKED.value:
                    summary["domain_checked"] += 1
                elif status == VerificationLevel.MAILBOX_UNCONFIRMED.value:
                    summary["mailbox_unconfirmed"] += 1
                elif status == VerificationLevel.INVALID.value:
                    summary["invalid"] += 1

            except Exception as e:
                results.append({"contact_id": contact_id, "error": str(e)})
                summary["errors"] += 1

        return {"results": results, "summary": summary}

    def reverify_domain_checked(self) -> Dict[str, int]:
        """Background job: re-verify all DOMAIN_CHECKED contacts."""
        contacts = self.db.query(CompanyContact).filter(
            CompanyContact.email_verification_status == VerificationLevel.DOMAIN_CHECKED.value
        ).all()

        stats = {"rechecked": 0, "downgraded": 0, "unchanged": 0}

        for contact in contacts:
            if contact.professional_email:
                contact = self.verify(contact)
                stats["rechecked"] += 1
                if contact.email_verification_status == VerificationLevel.INVALID.value:
                    stats["downgraded"] += 1
                else:
                    stats["unchanged"] += 1

        return stats