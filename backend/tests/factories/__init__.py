"""Test factories for creating test data."""
import random
import string
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from faker import Faker

fake = Faker()


def random_email() -> str:
    """Generate a random email."""
    username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
    domain = random.choice(['gmail.com', 'yahoo.com', 'outlook.com', 'example.com'])
    return f"{username}@{domain}"


def random_string(length: int = 10) -> str:
    """Generate a random string."""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))


class UserFactory:
    """Factory for creating user test data."""

    @staticmethod
    def create(
        email: Optional[str] = None,
        password: str = "testpass123",
        is_active: bool = True,
    ) -> Dict[str, Any]:
        return {
            "email": email or random_email(),
            "password": password,
            "is_active": is_active,
        }

    @staticmethod
    def create_registered(client, email: Optional[str] = None) -> Dict[str, Any]:
        """Create and register a user via API, return user data + token."""
        user_data = UserFactory.create(email=email)
        client.post("/api/v1/auth/register", json={
            "email": user_data["email"],
            "password": user_data["password"],
        })
        r = client.post("/api/v1/auth/token", data={
            "username": user_data["email"],
            "password": user_data["password"],
        })
        token = r.json()["access_token"]
        return {**user_data, "token": token, "headers": {"Authorization": f"Bearer {token}"}}


class CandidateProfileFactory:
    """Factory for creating candidate profile test data."""

    @staticmethod
    def create(
        user_id: Optional[int] = None,
        full_name: Optional[str] = None,
        headline: Optional[str] = None,
        location: Optional[str] = None,
        years_experience: int = 5,
        skills: Optional[List[str]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "full_name": full_name or fake.name(),
            "headline": headline or fake.job(),
            "location": location or fake.city(),
            "years_experience": years_experience,
            "skills": skills or [fake.word() for _ in range(5)],
            "summary": fake.paragraph(nb_sentences=3),
            "phone": fake.phone_number(),
            "linkedin_url": f"https://linkedin.com/in/{fake.user_name()}",
            "github_url": f"https://github.com/{fake.user_name()}",
            "portfolio_url": f"https://{fake.user_name()}.dev",
            **kwargs,
        }


class ResumeFactory:
    """Factory for creating resume test data."""

    @staticmethod
    def create(
        user_id: Optional[int] = None,
        filename: Optional[str] = None,
        raw_text: Optional[str] = None,
        parsed_data: Optional[Dict] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "filename": filename or f"resume_{random_string(8)}.pdf",
            "raw_text": raw_text or fake.paragraph(nb_sentences=10),
            "parsed_data": parsed_data or ResumeFactory.sample_parsed(),
            "is_primary": True,
            **kwargs,
        }

    @staticmethod
    def sample_parsed() -> Dict[str, Any]:
        return {
            "contact_info": {
                "name": fake.name(),
                "email": fake.email(),
                "phone": fake.phone_number(),
                "location": fake.city(),
            },
            "summary": fake.paragraph(nb_sentences=2),
            "skills": [fake.word() for _ in range(10)],
            "experience": [
                {
                    "title": fake.job(),
                    "company": fake.company(),
                    "location": fake.city(),
                    "start_date": "2020-01",
                    "end_date": "2022-12",
                    "description": fake.paragraph(nb_sentences=3),
                    "technologies": [fake.word() for _ in range(5)],
                }
            ],
            "education": [
                {
                    "degree": "Bachelor of Science",
                    "field": "Computer Science",
                    "institution": fake.company() + " University",
                    "graduation_year": 2019,
                }
            ],
        }


class JobFactory:
    """Factory for creating job test data."""

    @staticmethod
    def create(
        user_id: Optional[int] = None,
        title: Optional[str] = None,
        company: Optional[str] = None,
        location: Optional[str] = None,
        description: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "title": title or fake.job(),
            "company": company or fake.company(),
            "location": location or fake.city(),
            "description": description or fake.paragraph(nb_sentences=5),
            "job_type": random.choice(["full_time", "part_time", "contract", "internship"]),
            "experience_level": random.choice(["entry", "mid", "senior", "lead", "executive"]),
            "salary_min": random.randint(50000, 150000),
            "salary_max": random.randint(150000, 300000),
            "is_remote": random.choice([True, False]),
            "source_url": f"https://jobs.{fake.domain_name()}/jobs/{random_string(8)}",
            **kwargs,
        }


class CompanyProfileFactory:
    """Factory for creating company profile test data."""

    @staticmethod
    def create(
        name: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "name": name or fake.company(),
            "official_website": f"https://{fake.domain_name()}",
            "careers_page_url": f"https://{fake.domain_name()}/careers",
            "linkedin_url": f"https://linkedin.com/company/{fake.company().lower().replace(' ', '-')}",
            "company_size": random.choice(["1-10", "11-50", "51-200", "201-500", "501-1000", "1001-5000", "5000+"]),
            "industry": fake.company_suffix(),
            "description": fake.paragraph(nb_sentences=3),
            "headquarters_location": fake.city(),
            "founded_year": random.randint(1990, 2020),
            **kwargs,
        }


class CoverLetterFactory:
    """Factory for creating cover letter test data."""

    @staticmethod
    def create(
        user_id: Optional[int] = None,
        job_id: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "job_id": job_id,
            "template_type": random.choice(["standard", "referral", "cold_outreach", "career_change"]),
            "tone": random.choice(["professional", "conversational", "enthusiastic", "formal"]),
            "subject": f"Application for {fake.job()}",
            "full_text": fake.paragraph(nb_sentences=5),
            "status": "draft",
            **kwargs,
        }


class ApplicationFactory:
    """Factory for creating application test data."""

    @staticmethod
    def create(
        user_id: Optional[int] = None,
        job_id: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "job_id": job_id,
            "status": "applied",
            "cover_letter_id": None,
            "resume_version_id": None,
            "notes": fake.paragraph(nb_sentences=2),
            **kwargs,
        }