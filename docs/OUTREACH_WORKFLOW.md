# Outreach Email Workflow Design

**Version:** 1.0
**Date:** 2026-11-28
**Module:** Company Intelligence → Outreach Email Studio

---

## 1. Overview

AI-assisted outreach email generation with templates for common recruitment scenarios. User reviews and approves every email before sending.

---

## 2. Template Types

| Template | Use Case | Key Inputs |
|----------|----------|------------|
| `application_intro` | First contact with recruiter after applying | Job, company, recruiter, candidate profile |
| `resume_share` | Send tailored resume to recruiter | Job, resume (tailored), recruiter |
| `follow_up` | No response after application | Job, application date, recruiter |
| `connection_request` | LinkedIn connection note | Recruiter, company, candidate profile |
| `interview_followup` | Post-interview thank you | Job, interviewer, interview notes |
| `referral_request` | Ask contact for referral | Job, referrer, candidate profile |
| `hiring_manager_intro` | Direct to hiring manager | Job, hiring manager, candidate profile |

---

## 3. Input Context Structure

```python
@dataclass
class OutreachContext:
    # Candidate
    candidate_name: str
    candidate_email: str
    candidate_summary: str
    candidate_skills: list[str]
    candidate_experience_years: float
    candidate_location: str
    
    # Resume (selected)
    resume_id: int
    resume_title: str
    resume_skills: list[str]
    resume_experience_highlights: list[str]
    
    # Job
    job_id: int
    job_title: str
    job_company: str
    job_location: str
    job_description: str
    job_requirements: list[str]
    job_salary_range: str | None
    
    # Company
    company_name: str
    company_size: str | None
    company_industry: str | None
    company_description: str | None
    company_recent_news: list[str] | None
    
    # Recruiter/Contact
    contact_id: int | None
    contact_name: str | None
    contact_title: str | None
    contact_department: str | None
    contact_email: str | None
    
    # Application
    application_status: str  # INTERESTED, APPLIED, INTERVIEWING, etc.
    application_date: datetime | None
    application_notes: str | None
```

---

## 4. Generation Pipeline

```
User selects template + context
       │
       ▼
Build prompt with context + template instructions
       │
       ▼
AIService.run(OUTREACH_EMAIL, prompt=..., fallback=deterministic_template)
       │
       ▼
Result (source="llm:provider" or "deterministic")
       │
       ▼
Return draft to user for editing
       │
       ▼
User edits → Save draft → User explicitly sends
```

---

## 5. Template Prompts (Deterministic Fallbacks)

### 5.1 Application Introduction
```
Subject: Application for {job_title} at {company_name} - {candidate_name}

Dear {contact_name or "Hiring Team"},

I recently applied for the {job_title} position at {company_name} and wanted to introduce myself directly. With {candidate_experience_years} years of experience in {top_skills}, I'm excited about the opportunity to contribute to {company_name}'s mission.

{company_specific_hook}

My background includes:
- {highlight_1}
- {highlight_2}
- {highlight_3}

I've attached my resume for your review and would welcome the opportunity to discuss how my experience aligns with your team's needs.

Best regards,
{candidate_name}
{candidate_email}
{linkedin_url if available}
```

### 5.2 Resume Sharing
```
Subject: Resume for {job_title} role - {candidate_name}

Hi {contact_name or "there"},

Following up on our conversation / my application for the {job_title} position, I'm sharing my tailored resume highlighting the most relevant experience for this role.

Key highlights for this position:
- {matched_skill_1}: {relevant_experience}
- {matched_skill_2}: {relevant_experience}
- {matched_skill_3}: {relevant_experience}

The full resume is attached. I'm happy to walk through any section in more detail.

Thanks,
{candidate_name}
```

### 5.3 Follow-Up
```
Subject: Following up: {job_title} application - {candidate_name}

Hi {contact_name or "Hiring Team"},

I applied for the {job_title} position on {application_date} and wanted to follow up on my application. I remain very interested in this opportunity at {company_name}.

{optional_new_information}

Please let me know if you need any additional information from my side.

Best,
{candidate_name}
{candidate_email}
```

### 5.4 Connection Request (LinkedIn)
```
Hi {contact_name}, I'm {candidate_name}, a {current_role} with {experience_years} years in {top_skills}. I'm interested in the {job_title} role at {company_name} and would value connecting to stay updated on your team's work. Thanks!
```
(Character limit: 300)

### 5.5 Interview Follow-Up
```
Subject: Thank you - {job_title} interview - {candidate_name}

Dear {interviewer_name},

Thank you for the conversation today about the {job_title} role. I enjoyed learning more about {specific_topic_discussed} and the team's approach to {challenge/goal}.

Our discussion reinforced my interest in the position. My experience with {relevant_skill} aligns well with what you described, particularly {specific_example}.

Please don't hesitate to reach out if you need any additional information.

Best regards,
{candidate_name}
{candidate_email}
```

### 5.6 Referral Request
```
Subject: Referral request: {job_title} at {company_name} - {candidate_name}

Hi {referrer_name},

I hope you're doing well. I'm applying for the {job_title} position at {company_name} and noticed you're connected to the team there.

Would you be comfortable referring me? I believe my background in {top_skills} would be a strong fit, and I've attached my resume for context.

No pressure at all - just thought I'd ask!

Thanks,
{candidate_name}
{candidate_email}
```

### 5.7 Hiring Manager Introduction
```
Subject: Introduction: {candidate_name} for {job_title} role

Dear {hiring_manager_name},

I'm writing to express my strong interest in the {job_title} position on your team. With {candidate_experience_years} years of experience in {top_skills}, I've followed {company_name}'s work in {industry/focus_area} and would welcome the opportunity to contribute.

What excites me about this role:
- {reason_1}
- {reason_2}
- {reason_3}

I've attached my resume and would appreciate the chance to discuss how I can add value to your team.

Best regards,
{candidate_name}
{candidate_email}
{linkedin_url}
```

---

## 6. AI Prompt Structure

```python
SYSTEM_PROMPT = """You are an expert career coach writing professional outreach emails for job seekers.
Write concise, personalized, and professional emails. Never fabricate experience or skills.
Use the provided context only. If information is missing, use placeholders like [DETAIL].
Keep emails under 200 words unless specified otherwise."""

USER_PROMPT_TEMPLATE = """Write a {template_type} email.

CONTEXT:
{candidate_context}
{job_context}
{company_context}
{contact_context}
{application_context}

TEMPLATE GUIDELINES:
{template_specific_instructions}

Output format:
SUBJECT: [subject line]
BODY: [email body]"""
```

---

## 7. API Endpoints

```
POST /api/v1/company-intelligence/outreach/generate
    Body: {template_type, job_id, resume_id, contact_id, custom_context?}
    Returns: {subject, body, source, template_type}

GET /api/v1/company-intelligence/outreach/templates
    Returns: list of available templates with descriptions

POST /api/v1/company-intelligence/outreach/drafts
    Body: {subject, body, template_type, job_id, contact_id, resume_id}
    Returns: saved draft

GET /api/v1/company-intelligence/outreach/drafts
    Query: job_id?, contact_id?
    Returns: list of drafts

PATCH /api/v1/company-intelligence/outreach/drafts/{draft_id}
    Body: {subject?, body?, status?}
    Returns: updated draft

DELETE /api/v1/company-intelligence/outreach/drafts/{draft_id}
    Returns: success
```

---

## 8. Safety Rules

1. **Never auto-send** - User must explicitly click "Send" in their email client
2. **No external email API** - We generate text only; user copies to their email
3. **Audit trail** - All drafts saved with timestamp, template, context snapshot
4. **PII protection** - Never log full email bodies in production logs
5. **Template validation** - Sanitize user edits before saving