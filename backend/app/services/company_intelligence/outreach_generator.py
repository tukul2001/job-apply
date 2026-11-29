"""Outreach Email Generator - AI-assisted email drafting with deterministic fallbacks."""
from __future__ import annotations

from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.company_intelligence import (
    CompanyContact,
    OutreachTemplateType,
    DraftStatus,
)
from app.models.models import Job, User, CandidateProfile
from app.models.resume import Resume, ResumeStatus
from app.services.ai.service import ai_service
from app.services.ai.llm import LLMTask, Result


# =============================================================================
# Template Definitions
# =============================================================================

TEMPLATES = {
    OutreachTemplateType.APPLICATION_INTRO: {
        "name": "Application Introduction",
        "description": "First contact with recruiter after applying to a job",
        "use_case": "Sent immediately after applying to introduce yourself to the recruiter/hiring team",
        "required_fields": ["candidate_name", "job_title", "company_name", "candidate_experience_years", "top_skills"],
        "optional_fields": ["contact_name", "company_hook", "highlights", "linkedin_url"],
    },
    OutreachTemplateType.RESUME_SHARE: {
        "name": "Resume Share",
        "description": "Send tailored resume to recruiter or hiring manager",
        "use_case": "Follow up after a conversation or when sharing a targeted resume version",
        "required_fields": ["candidate_name", "job_title", "contact_name"],
        "optional_fields": ["matched_skills", "relevant_experience", "resume_title"],
    },
    OutreachTemplateType.FOLLOW_UP: {
        "name": "Follow-Up",
        "description": "Follow up on application with no response",
        "use_case": "Sent 1-2 weeks after applying when no response received",
        "required_fields": ["candidate_name", "job_title", "company_name", "application_date"],
        "optional_fields": ["contact_name", "new_information"],
    },
    OutreachTemplateType.CONNECTION_REQUEST: {
        "name": "LinkedIn Connection Request",
        "description": "Short note for LinkedIn connection (300 char limit)",
        "use_case": "Connecting with recruiters/hiring managers on LinkedIn",
        "required_fields": ["candidate_name", "current_role", "experience_years", "top_skills", "job_title", "company_name"],
        "optional_fields": [],
    },
    OutreachTemplateType.INTERVIEW_FOLLOWUP: {
        "name": "Interview Follow-Up",
        "description": "Thank you note after interview",
        "use_case": "Sent within 24 hours after interview",
        "required_fields": ["candidate_name", "job_title", "interviewer_name", "specific_topic", "relevant_skill", "specific_example"],
        "optional_fields": ["challenge_goal"],
    },
    OutreachTemplateType.REFERRAL_REQUEST: {
        "name": "Referral Request",
        "description": "Ask a contact for a referral",
        "use_case": "When you know someone at the company who could refer you",
        "required_fields": ["candidate_name", "referrer_name", "job_title", "company_name", "top_skills"],
        "optional_fields": [],
    },
    OutreachTemplateType.HIRING_MANAGER_INTRO: {
        "name": "Hiring Manager Introduction",
        "description": "Direct outreach to hiring manager",
        "use_case": "When you've identified the hiring manager and want to reach out directly",
        "required_fields": ["candidate_name", "job_title", "company_name", "candidate_experience_years", "top_skills", "reasons"],
        "optional_fields": ["hiring_manager_name", "linkedin_url"],
    },
}

# Deterministic template fallbacks
DETERMINISTIC_TEMPLATES = {
    OutreachTemplateType.APPLICATION_INTRO: """Subject: Application for {job_title} at {company_name} - {candidate_name}

Dear {contact_name},

I recently applied for the {job_title} position at {company_name} and wanted to introduce myself directly. With {candidate_experience_years} years of experience in {top_skills}, I'm excited about the opportunity to contribute to {company_name}'s mission.

{company_hook}

My background includes:
{highlights}

I've attached my resume for your review and would welcome the opportunity to discuss how my experience aligns with your team's needs.

Best regards,
{candidate_name}
{candidate_email}
{linkedin_url}""",

    OutreachTemplateType.RESUME_SHARE: """Subject: Resume for {job_title} role - {candidate_name}

Hi {contact_name},

Following up on our conversation / my application for the {job_title} position, I'm sharing my tailored resume highlighting the most relevant experience for this role.

Key highlights for this position:
{matched_skills}

The full resume is attached. I'm happy to walk through any section in more detail.

Thanks,
{candidate_name}""",

    OutreachTemplateType.FOLLOW_UP: """Subject: Following up: {job_title} application - {candidate_name}

Hi {contact_name},

I applied for the {job_title} position on {application_date} and wanted to follow up on my application. I remain very interested in this opportunity at {company_name}.

{new_information}

Please let me know if you need any additional information from my side.

Best,
{candidate_name}
{candidate_email}""",

    OutreachTemplateType.CONNECTION_REQUEST: """Hi {contact_name}, I'm {candidate_name}, a {current_role} with {experience_years} years in {top_skills}. I'm interested in the {job_title} role at {company_name} and would value connecting to stay updated on your team's work. Thanks!""",

    OutreachTemplateType.INTERVIEW_FOLLOWUP: """Subject: Thank you - {job_title} interview - {candidate_name}

Dear {interviewer_name},

Thank you for the conversation today about the {job_title} role. I enjoyed learning more about {specific_topic} and the team's approach to {challenge_goal}.

Our discussion reinforced my interest in the position. My experience with {relevant_skill} aligns well with what you described, particularly {specific_example}.

Please don't hesitate to reach out if you need any additional information.

Best regards,
{candidate_name}
{candidate_email}""",

    OutreachTemplateType.REFERRAL_REQUEST: """Subject: Referral request: {job_title} at {company_name} - {candidate_name}

Hi {referrer_name},

I hope you're doing well. I'm applying for the {job_title} position at {company_name} and noticed you're connected to the team there.

Would you be comfortable referring me? I believe my background in {top_skills} would be a strong fit, and I've attached my resume for context.

No pressure at all - just thought I'd ask!

Thanks,
{candidate_name}
{candidate_email}""",

    OutreachTemplateType.HIRING_MANAGER_INTRO: """Subject: Introduction: {candidate_name} for {job_title} role

Dear {hiring_manager_name},

I'm writing to express my strong interest in the {job_title} position on your team. With {candidate_experience_years} years of experience in {top_skills}, I've followed {company_name}'s work in {industry_focus} and would welcome the opportunity to contribute.

What excites me about this role:
{reasons}

I've attached my resume and would appreciate the chance to discuss how I can add value to your team.

Best regards,
{candidate_name}
{candidate_email}
{linkedin_url}""",
}


class OutreachEmailGenerator:
    """Generates outreach emails with AI + deterministic fallbacks."""

    def __init__(self, db: Session):
        self.db = db

    def get_templates(self) -> List[Dict[str, Any]]:
        """Get list of available templates with metadata."""
        return [
            {
                "template_type": t.value,
                "name": info["name"],
                "description": info["description"],
                "use_case": info["use_case"],
                "required_fields": info["required_fields"],
                "optional_fields": info["optional_fields"],
            }
            for t, info in TEMPLATES.items()
        ]

    def generate(
        self,
        template_type: str,
        job_id: int,
        resume_id: Optional[int] = None,
        contact_id: Optional[int] = None,
        custom_context: Optional[Dict[str, Any]] = None,
        use_llm: bool = True
    ) -> Dict[str, Any]:
        """Generate an outreach email draft."""
        # Validate template
        try:
            ttype = OutreachTemplateType(template_type)
        except ValueError:
            raise ValueError(f"Unknown template type: {template_type}")

        # Load context
        context = self._build_context(job_id, resume_id, contact_id, custom_context)

        # Try AI generation first
        if use_llm and ai_service.is_available():
            result = self._generate_with_ai(ttype, context)
            if result:
                return {
                    "subject": result["subject"],
                    "body": result["body"],
                    "template_type": template_type,
                    "source": f"llm:{result.get('provider', 'unknown')}",
                    "detail": result.get("detail", ""),
                }

        # Fallback to deterministic template
        deterministic = self._generate_deterministic(ttype, context)
        return {
            "subject": deterministic["subject"],
            "body": deterministic["body"],
            "template_type": template_type,
            "source": "deterministic",
            "detail": "Used deterministic fallback template",
        }

    def _build_context(
        self,
        job_id: int,
        resume_id: Optional[int],
        contact_id: Optional[int],
        custom_context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Build complete context for email generation."""
        job = self.db.get(Job, job_id)
        if not job:
            raise ValueError("Job not found")

        # Get user (candidate) - assumes single user for now
        user = self.db.query(User).first()
        if not user:
            raise ValueError("No user found")

        profile = self.db.query(CandidateProfile).filter(
            CandidateProfile.user_id == user.id
        ).first()

        resume = None
        if resume_id:
            resume = self.db.get(Resume, resume_id)
        elif profile:
            # Get latest published resume
            resume = self.db.query(Resume).filter(
                Resume.user_id == user.id,
                Resume.status == ResumeStatus.PUBLISHED.value
            ).order_by(Resume.updated_at.desc()).first()

        contact = None
        if contact_id:
            contact = self.db.get(CompanyContact, contact_id)

        # Extract skills from profile/resume
        skills = list(profile.skills) if profile and profile.skills else []
        if resume and resume.parsed_skills:
            skills = list(dict.fromkeys(skills + list(resume.parsed_skills)))

        # Extract candidate name from resume if available
        candidate_name = user.full_name or user.email.split("@")[0]
        if resume and resume.title:
            # Extract name from resume title (e.g., "John Doe - Senior Backend Engineer" -> "John Doe")
            title_parts = resume.title.split(" - ")
            if title_parts:
                candidate_name = title_parts[0].strip()

        # Extract experience highlights from resume text (best effort)
        highlights = []
        if resume and resume.parsed_text:
            # Use first few non-trivial lines as plain-text highlights
            for line in resume.parsed_text.splitlines():
                line = line.strip()
                if len(line) > 20:
                    highlights.append(line)
                if len(highlights) >= 3:
                    break

        # Build context
        context = {
            # Candidate
            "candidate_name": candidate_name,
            "candidate_email": user.email,
            "candidate_summary": profile.summary if profile else "",
            "candidate_skills": skills[:10],
            "candidate_experience_years": profile.experience_years if profile else 0,
            "candidate_location": profile.location_preference if profile else "",
            "linkedin_url": getattr(profile, 'linkedin_url', '') if profile else "",

            # Resume
            "resume_id": resume.id if resume else None,
            "resume_title": resume.title if resume else "Resume",
            "resume_skills": list(resume.parsed_skills)[:10] if resume and resume.parsed_skills else skills[:10],
            "resume_experience_highlights": highlights[:5],

            # Job
            "job_id": job.id,
            "job_title": job.title,
            "job_company": job.company or "",
            "job_location": job.location or "",
            "job_description": job.description or "",
            "job_requirements": self._extract_requirements(job.description),
            "job_salary_range": job.salary_range,

            # Company
            "company_name": job.company or "",
            "company_size": None,
            "company_industry": None,
            "company_description": None,
            "company_recent_news": None,

            # Contact
            "contact_id": contact.id if contact else None,
            "contact_name": contact.full_name if contact else None,
            "contact_title": contact.job_title if contact else None,
            "contact_department": contact.department if contact else None,
            "contact_email": contact.professional_email if contact else None,

            # Application
            "application_status": "APPLIED",
            "application_date": datetime.now().strftime("%Y-%m-%d"),
            "application_notes": "",
        }

        # Override with custom context
        if custom_context:
            context.update(custom_context)

        return context

    def _extract_requirements(self, description: Optional[str]) -> List[str]:
        """Extract key requirements from job description."""
        if not description:
            return []

        # Simple extraction - look for bullet points or requirements section
        reqs = []
        lines = description.split("\n")
        in_requirements = False
        for line in lines:
            line = line.strip()
            if any(kw in line.lower() for kw in ["requirements", "qualifications", "must have", "required"]):
                in_requirements = True
                continue
            if in_requirements and line.startswith(("-", "•", "*", "1.", "2.")):
                reqs.append(line.lstrip("-•*1234567890. "))
            elif in_requirements and not line:
                break
        return reqs[:10]

    def _generate_with_ai(
        self,
        template_type: OutreachTemplateType,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, str]]:
        """Generate email using AI."""
        template_info = TEMPLATES[template_type]

        system_prompt = """You are an expert career coach writing professional outreach emails for job seekers.
Write concise, personalized, and professional emails. Never fabricate experience or skills.
Use the provided context only. If information is missing, use placeholders like [DETAIL].
Keep emails under 200 words unless specified otherwise.
Output format:
SUBJECT: [subject line]
BODY: [email body]"""

        # Build user prompt with context
        user_prompt = f"""Write a {template_type.value.replace('_', ' ')} email.

CONTEXT:
Candidate: {context['candidate_name']} ({context['candidate_email']})
Experience: {context['candidate_experience_years']} years
Skills: {', '.join(context['candidate_skills'][:8])}
Summary: {context['candidate_summary'][:200] if context['candidate_summary'] else 'N/A'}

Job: {context['job_title']} at {context['company_name']}
Location: {context['job_location']}
Key Requirements: {', '.join(context['job_requirements'][:5])}

Contact: {context['contact_name'] or 'Hiring Team'} ({context['contact_title'] or 'Recruiter'})
Department: {context['contact_department'] or 'Unknown'}

Application Date: {context['application_date']}

TEMPLATE GUIDELINES:
{self._get_template_guidelines(template_type)}

Output format:
SUBJECT: [subject line]
BODY: [email body]"""

        result: Result = ai_service.run(
            LLMTask.COVER_LETTER,  # Reuse cover letter task type
            prompt=user_prompt,
            system=system_prompt,
            fallback=None,  # We handle fallback in generate()
            untrusted_content=[context.get('job_description', '')],
        )

        # Parse AI response
        try:
            text = result.value
            subject = ""
            body = ""

            for line in text.split("\n"):
                if line.startswith("SUBJECT:"):
                    subject = line[8:].strip()
                elif line.startswith("BODY:"):
                    body = line[5:].strip()

            # If BODY spans multiple lines, collect them
            if "BODY:" in text:
                parts = text.split("BODY:", 1)
                if len(parts) > 1:
                    body = parts[1].strip()

            if subject and body:
                return {
                    "subject": subject,
                    "body": body,
                    "provider": result.source.replace("llm:", "") if result.source.startswith("llm:") else "unknown",
                    "detail": result.detail,
                }
        except Exception:
            pass

        return None

    def _generate_deterministic(
        self,
        template_type: OutreachTemplateType,
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """Generate email using deterministic template."""
        template = DETERMINISTIC_TEMPLATES.get(template_type, "")

        # Prepare fill values - provide meaningful defaults for all placeholders
        candidate_skills = context.get("candidate_skills", []) or []
        resume_highlights = context.get("resume_experience_highlights", []) or []

        fills = {
            "candidate_name": context.get("candidate_name", "[Your Name]"),
            "candidate_email": context.get("candidate_email", "[your@email.com]"),
            "candidate_experience_years": str(context.get("candidate_experience_years", "[X]")),
            "top_skills": ", ".join(candidate_skills[:3]) if candidate_skills else "[Skill 1], [Skill 2], [Skill 3]",
            "job_title": context.get("job_title", "[Job Title]"),
            "company_name": context.get("company_name", "[Company]"),
            "contact_name": context.get("contact_name", "Hiring Team"),
            "linkedin_url": context.get("linkedin_url", ""),
            "application_date": context.get("application_date", "[Date]"),
            "current_role": context.get("candidate_summary", "").split(".")[0] if context.get("candidate_summary") else "[Current Role]",
            "experience_years": str(context.get("candidate_experience_years", "[X]")),
            "matched_skills": self._format_matched_skills(context),
            "relevant_experience": resume_highlights[0] if resume_highlights else "[Relevant experience]",
            "resume_title": context.get("resume_title", "Resume"),
            "new_information": context.get("application_notes", "I remain very interested in this opportunity."),
            "interviewer_name": context.get("contact_name", "[Interviewer Name]"),
            "specific_topic": "[specific topic discussed]",
            "challenge_goal": "[challenge/goal discussed]",
            "relevant_skill": candidate_skills[0] if candidate_skills else "[Skill]",
            "specific_example": "[specific example from your experience]",
            "referrer_name": context.get("contact_name", "[Referrer Name]"),
            "hiring_manager_name": context.get("contact_name", "[Hiring Manager]"),
            "industry_focus": context.get("company_industry", "your industry"),
            "reasons": self._format_reasons(context),
            "company_hook": context.get("company_hook", ""),
            "highlights": self._format_highlights(context),
        }

        # Format the template
        formatted = template.format(**fills)

        # Extract subject and body
        lines = formatted.split("\n")
        subject = ""
        body_lines = []
        in_body = False

        for line in lines:
            if line.startswith("Subject:"):
                subject = line[8:].strip()
                in_body = True
            elif in_body:
                body_lines.append(line)

        body = "\n".join(body_lines).strip()

        # Clean up empty lines at start
        body = body.lstrip("\n")

        return {"subject": subject, "body": body}

    def _get_template_guidelines(self, template_type: OutreachTemplateType) -> str:
        """Get template-specific guidelines for AI."""
        guidelines = {
            OutreachTemplateType.APPLICATION_INTRO: "Professional introduction after applying. Mention specific interest in company. 150-200 words.",
            OutreachTemplateType.RESUME_SHARE: "Reference prior conversation or application. Highlight 2-3 most relevant skills with brief examples. 150 words.",
            OutreachTemplateType.FOLLOW_UP: "Polite follow-up after 1-2 weeks. Reiterate interest. Optional: add new info. 100-150 words.",
            OutreachTemplateType.CONNECTION_REQUEST: "LinkedIn character limit: 300 chars. Friendly, concise. Mention role and company.",
            OutreachTemplateType.INTERVIEW_FOLLOWUP: "Send within 24 hours. Reference specific discussion points. Reaffirm fit. 150-200 words.",
            OutreachTemplateType.REFERRAL_REQUEST: "Low pressure. Acknowledge they may not know hiring team. 100-150 words.",
            OutreachTemplateType.HIRING_MANAGER_INTRO: "Direct, confident. Show research on company. 3 specific reasons for interest. 150-200 words.",
        }
        return guidelines.get(template_type, "Professional, concise email.")

    def _format_matched_skills(self, context: Dict[str, Any]) -> str:
        """Format matched skills for resume share template."""
        skills = context.get("candidate_skills", [])
        reqs = context.get("job_requirements", [])

        matched = []
        for skill in skills[:5]:
            for req in reqs:
                if skill.lower() in req.lower():
                    matched.append(f"- {skill}: {context.get('resume_experience_highlights', ['Relevant experience'])[0] if context.get('resume_experience_highlights') else 'Relevant experience'}")
                    break

        if not matched and skills:
            matched = [f"- {s}: Relevant experience" for s in skills[:3]]

        return "\n".join(matched) if matched else "- " + ", ".join(skills[:3])

    def _format_reasons(self, context: Dict[str, Any]) -> str:
        """Format reasons for hiring manager intro."""
        reasons = [
            f"Opportunity to work on {context.get('job_requirements', ['challenging problems'])[0] if context.get('job_requirements') else 'challenging problems'}",
            f"Alignment with {context.get('company_name', 'your team')}'s mission",
            f"Growth opportunity in {context.get('candidate_skills', ['this field'])[0] if context.get('candidate_skills') else 'this field'}",
        ]
        return "\n".join(f"- {r}" for r in reasons)

    def _format_highlights(self, context: Dict[str, Any]) -> str:
        """Format highlights for application intro."""
        highlights = context.get("resume_experience_highlights", [])
        if highlights:
            return "\n".join(f"- {h}" for h in highlights[:3])
        skills = context.get("candidate_skills", [])
        return "\n".join(f"- {s}" for s in skills[:3])