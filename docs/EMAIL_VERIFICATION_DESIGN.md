# Email Verification Design

**Version:** 1.0
**Date:** 2026-11-28
**Module:** Company Intelligence → Email Verification

---

## 1. Overview

Multi-level email verification system that provides transparent confidence levels without aggressive probing.

---

## 2. Verification Levels (Hierarchy)

```
SOURCE_VERIFIED (Highest Confidence)
    └── FORMAT_VALID
        └── DOMAIN_CHECKED
            └── MAILBOX_UNCONFIRMED
                └── DELIVERY_CONFIRMED (Rare)
                    └── UNVERIFIED (Default)
                        └── INVALID (Known Bad)
```

### Level Definitions

| Level | Code | Description | How Achieved |
|-------|------|-------------|--------------|
| **SOURCE_VERIFIED** | `source_verified` | Email published on official company source (careers page, press release, official directory) | Found during contact discovery on verified company page |
| **FORMAT_VALID** | `format_valid` | Passes RFC 5322 syntax validation | Regex check |
| **DOMAIN_CHECKED** | `domain_checked` | Domain exists and has valid MX records | DNS MX lookup |
| **MAILBOX_UNCONFIRMED** | `mailbox_unconfirmed` | Syntax + domain valid, but mailbox existence unknown | Default for pattern-matched or inferred emails |
| **DELIVERY_CONFIRMED** | `delivery_confirmed` | Actual email delivery confirmed | Bounce tracking, read receipt, user confirmation |
| **UNVERIFIED** | `unverified` | Insufficient evidence for any level | Default starting state |
| **INVALID** | `invalid` | Known invalid (bounced, domain dead, syntax invalid) | Hard bounce, NXDOMAIN, user report |

---

## 3. Verification Methods

### 3.1 Syntax Validation (FORMAT_VALID)
```python
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
```
- Fast, no network calls
- Runs on every email

### 3.2 DNS MX Lookup (DOMAIN_CHECKED)
```python
async def check_mx_records(domain: str) -> bool:
    try:
        answers = await dns.resolver.resolve(domain, 'MX')
        return len(answers) > 0
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.exception.Timeout):
        return False
```
- Non-intrusive (no SMTP connection)
- Caches results for 24 hours
- Timeout: 5 seconds

### 3.3 Source Verification (SOURCE_VERIFIED)
- Set during contact discovery when email found on:
  - Company careers page
  - Official company website contact page
  - Press release on company domain
  - Official company directory
- Requires `source_url` on company domain

### 3.4 Pattern Inference (MAILBOX_UNCONFIRMED)
- When email follows known company pattern (e.g., `first.last@company.com`)
- Marked as `UNVERIFIED` with `verification_method = "pattern_inferred"`
- **Never** auto-upgraded without evidence

### 3.5 Delivery Confirmation (DELIVERY_CONFIRMED)
- Only via explicit user action:
  - User sends email and gets no bounce
  - User receives reply
  - Read receipt (if available)
- Manual upgrade only

---

## 4. Verification Pipeline

```
Email Discovered
       │
       ▼
┌──────────────────┐
│ Syntax Check     │──FAIL──▶ INVALID
└────────┬─────────┘
         │ PASS
         ▼
┌──────────────────┐
│ Source Verified? │──YES──▶ SOURCE_VERIFIED
└────────┬─────────┘
         │ NO
         ▼
┌──────────────────┐
│ DNS MX Check     │──FAIL──▶ INVALID (if no MX)
└────────┬─────────┘
         │ PASS
         ▼
┌──────────────────┐
│ Pattern Inferred?│──YES──▶ MAILBOX_UNCONFIRMED
└────────┬─────────┘
         │ NO
         ▼
      DOMAIN_CHECKED
```

---

## 5. Storage Schema

```python
class ContactVerificationHistory(Base):
    __tablename__ = "contact_verification_history"
    id = Column(Integer, primary_key=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"))
    verification_level = Column(Enum(VerificationLevel))  # The 7 levels
    verification_method = Column(Enum(VerificationMethod))  # dns_mx, published_source, pattern_inferred, user_confirmed
    details = Column(JSON)  # {mx_records: [...], dnssec: true, pattern: "first.last", ...}
    verified_at = Column(DateTime(timezone=True), server_default=func.now())
    verified_by = Column(String)  # "system" or "user"
```

Contact model stores current state:
```python
class CompanyContact(Base):
    # ...
    email_verification_status = Column(Enum(VerificationLevel), default=VerificationLevel.UNVERIFIED)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    verification_details = Column(JSON, nullable=True)  # Current verification evidence
```

---

## 6. API

```
POST /api/v1/company-intelligence/contacts/{contact_id}/verify
    # Triggers full verification pipeline
    # Returns updated verification status

GET /api/v1/company-intelligence/contacts/{contact_id}/verification-history
    # Returns all verification attempts
```

---

## 7. Background Jobs

- **Daily**: Re-verify DOMAIN_CHECKED contacts (MX records can change)
- **Weekly**: Check SOURCE_VERIFIED sources still accessible
- **On-demand**: User-triggered verification

---

## 8. What We DON'T Do

| Prohibited | Reason |
|------------|--------|
| SMTP RCPT TO probing | Aggressive, often blocked, ToS violation |
| VRFY/EXPN commands | Deprecated, security risk |
| Mailbox existence claims | Unreliable without delivery proof |
| Bulk verification services | Third-party data, privacy concerns |
| Guessing emails from patterns | Creates false positives, privacy issue |

---

## 9. Display in UI

Verification badges:
- 🟢 **SOURCE_VERIFIED** - "Verified on company website"
- 🔵 **FORMAT_VALID** - "Valid format"
- 🟡 **DOMAIN_CHECKED** - "Domain accepts email"
- 🟠 **MAILBOX_UNCONFIRMED** - "Pattern-matched, unconfirmed"
- 🟣 **DELIVERY_CONFIRMED** - "Delivery confirmed"
- ⚪ **UNVERIFIED** - "Not verified"
- 🔴 **INVALID** - "Known invalid"

Show verification method and date on hover/click.