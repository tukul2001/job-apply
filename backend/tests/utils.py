"""Test utilities and helpers."""
import pytest
from typing import Callable, Any, Optional
from contextlib import asynccontextmanager


def assert_response_ok(response, expected_status: int = 200):
    """Assert response has expected status and return JSON."""
    assert response.status_code == expected_status, f"Expected {expected_status}, got {response.status_code}: {response.text}"
    return response.json()


def assert_response_error(response, expected_status: int = 400):
    """Assert response has expected error status."""
    assert response.status_code == expected_status, f"Expected {expected_status}, got {response.status_code}: {response.text}"


def create_test_user(client, email: Optional[str] = None, password: str = "testpass123"):
    """Create a test user and return auth headers."""
    import random
    import string
    if email is None:
        username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        email = f"{username}@test.dev"

    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    r = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "email": email, "password": password}


def create_test_candidate_profile(client, auth_headers, **kwargs):
    """Create a test candidate profile."""
    from tests.factories import CandidateProfileFactory
    profile_data = CandidateProfileFactory.create(**kwargs)
    r = client.post("/api/v1/profile/", json=profile_data, headers=auth_headers)
    assert_response_ok(r, 201)
    return r.json()


def create_test_job(client, auth_headers, **kwargs):
    """Create a test job."""
    from tests.factories import JobFactory
    job_data = JobFactory.create(**kwargs)
    r = client.post("/api/v1/jobs/", json=job_data, headers=auth_headers)
    assert_response_ok(r, 201)
    return r.json()


def create_test_resume(client, auth_headers, **kwargs):
    """Create a test resume."""
    from tests.factories import ResumeFactory
    resume_data = ResumeFactory.create(**kwargs)
    r = client.post("/api/v1/resumes/", json=resume_data, headers=auth_headers)
    assert_response_ok(r, 201)
    return r.json()


class MockContextManager:
    """Helper for mocking async context managers in tests."""

    def __init__(self, return_value=None, side_effect=None):
        self.return_value = return_value
        self.side_effect = side_effect
        self.entered = False
        self.exited = False

    async def __aenter__(self):
        self.entered = True
        if self.side_effect:
            raise self.side_effect
        return self.return_value

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.exited = True
        return False


async def run_async_in_test(coro):
    """Run an async coroutine in a synchronous test context."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)