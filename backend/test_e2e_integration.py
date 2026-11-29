"""
End-to-End Integration Tests
Tests the complete workflow: Register -> Login -> Profile -> Resume -> Jobs -> Match -> Application
"""
import sys
import os
import tempfile
import json
import uuid

sys.path.insert(0, '/home/ubuntu/ai-career-agent/backend')

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal, init_db, engine
from app.models.models import User, CandidateProfile, Job, Application
from app.models.resume import Resume
from app.models.jd import JDAnalysis, MatchScore
from app.core.security import create_access_token, hash_password

client = TestClient(app)

def clean_db():
    """Clean all test data from database"""
    db = SessionLocal()
    try:
        # Delete in reverse order of dependencies
        db.query(MatchScore).delete()
        db.query(JDAnalysis).delete()
        db.query(Application).delete()
        db.query(Resume).delete()
        db.query(Job).delete()
        db.query(CandidateProfile).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()

def test_full_workflow():
    """Test complete user workflow without any AI providers"""
    print("\n=== E2E Integration Test: Full Workflow ===")
    
    # Clean database first
    clean_db()
    
    # Unique email to avoid conflicts
    unique_email = f"e2e_test_{uuid.uuid4().hex[:8]}@example.com"
    
    # 1. Register a user
    print("1. Registering user...")
    register_data = {
        "email": unique_email,
        "password": "TestPassword123!",
        "full_name": "E2E Test User"
    }
    response = client.post("/api/v1/auth/register", json=register_data)
    assert response.status_code in [200, 201], f"Register failed: {response.text}"
    data = response.json()
    user_id = data["id"]
    print(f"   User registered: {user_id}")
    
    # 2. Login
    print("2. Logging in...")
    login_data = {
        "username": unique_email,
        "password": "TestPassword123!"
    }
    response = client.post("/api/v1/auth/token", data=login_data)
    assert response.status_code == 200, f"Login failed: {response.text}"
    tokens = response.json()
    access_token = tokens["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}
    print("   Login successful")
    
    # 3. Get current user
    print("3. Getting current user...")
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200, f"Get me failed: {response.text}"
    user = response.json()
    assert user["email"] == unique_email
    print("   Current user retrieved")
    
    # 4. Create/Update profile
    print("4. Creating profile...")
    profile_data = {
        "summary": "Senior software engineer with 8 years experience",
        "skills": ["Python", "FastAPI", "React", "PostgreSQL", "AWS", "Docker"],
        "experience_years": 8,
        "education_level": "master",
        "location_preference": "San Francisco",
        "remote_preference": True,
        "target_roles": ["Senior Engineer", "Tech Lead", "Engineering Manager"]
    }
    response = client.put("/api/v1/profiles", json=profile_data, headers=headers)
    assert response.status_code == 200, f"Create profile failed: {response.text}"
    profile = response.json()
    print(f"   Profile created: {profile['id']}")
    
    # 5. Get profile
    print("5. Retrieving profile...")
    response = client.get("/api/v1/profiles", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    assert response.json()["summary"] == profile_data["summary"]
    print("   Profile retrieved")
    
    # 6. Upload resume
    print("6. Uploading resume...")
    resume_content = b"""John Doe
Senior Software Engineer
john.doe@example.com | (555) 123-4567

SUMMARY
Senior software engineer with 8 years of experience building scalable web applications.

SKILLS
Python, FastAPI, React, TypeScript, PostgreSQL, AWS, Docker, Kubernetes, CI/CD

EXPERIENCE
TechCorp Inc. | Senior Software Engineer | 2020-Present
- Led migration from monolith to microservices architecture
- Built CI/CD pipelines reducing deployment time by 80%
- Mentored 5 junior engineers

StartupXYZ | Software Engineer | 2017-2020
- Developed REST APIs serving 1M+ requests/day
- Implemented automated testing achieving 90% coverage

EDUCATION
MS Computer Science, Stanford University, 2017
BS Computer Science, UC Berkeley, 2015"""
    
    files = {"file": ("resume.txt", resume_content, "text/plain")}
    response = client.post("/api/v1/resumes", files=files, headers=headers)
    assert response.status_code in [200, 201], f"Upload resume failed: {response.text}"
    resume_data = response.json()
    resume_id = resume_data["id"]
    print(f"   Resume uploaded: {resume_id}")
    
    # 7. List resumes
    print("7. Listing resumes...")
    response = client.get("/api/v1/resumes", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    resumes = response.json()
    assert len(resumes) >= 1
    print(f"   Found {len(resumes)} resume(s)")
    
    # 8. Create a job
    print("8. Creating job...")
    job_data = {
        "title": "Senior Python Engineer",
        "company": "TechCorp",
        "location": "San Francisco, CA",
        "description": """
We are looking for a Senior Python Engineer to join our team.
Required: Python, FastAPI, PostgreSQL, AWS, Docker
Preferred: React, TypeScript, Kubernetes
Experience: 5+ years
Education: Bachelor's in CS or equivalent
Salary: $150,000 - $200,000
Remote: Hybrid
""",
        "source": "manual",
        "external_id": f"e2e-test-job-{uuid.uuid4().hex[:8]}",
        "url": "https://example.com/jobs/123"
    }
    response = client.post("/api/v1/jobs", json=job_data, headers=headers)
    assert response.status_code in [200, 201], f"Create job failed: {response.text}"
    job = response.json()
    job_id = job["id"]
    print(f"   Job created: {job_id}")
    
    # 9. List jobs
    print("9. Listing jobs...")
    response = client.get("/api/v1/jobs", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    jobs = response.json()
    assert len(jobs) >= 1
    print(f"   Found {len(jobs)} job(s)")
    
    # 10. Analyze job description
    print("10. Analyzing job description...")
    response = client.get(f"/api/v1/jobs/{job_id}/jd-analysis", headers=headers)
    assert response.status_code == 200, f"JD analysis failed: {response.text}"
    jd_analysis = response.json()
    print(f"   JD analyzed: {jd_analysis['job_skills'][:5]}...")
    
    # 11. Match job with resume
    print("11. Matching job with resume...")
    response = client.post(f"/api/v1/jobs/{job_id}/match", json={"resume_id": resume_id}, headers=headers)
    assert response.status_code == 200, f"Match failed: {response.text}"
    match = response.json()
    print(f"   Match score: {match['score']}% - {match['verdict']}")
    assert "score" in match
    assert "breakdown" in match
    
    # 12. Create application
    print("12. Creating application...")
    app_data = {
        "job_id": job_id,
        "resume_id": resume_id,
        "status": "INTERESTED"
    }
    response = client.post(f"/api/v1/applications/{job_id}", json={"resume_id": resume_id, "status": "INTERESTED"}, headers=headers)
    assert response.status_code in [200, 201], f"Create application failed: {response.text}"
    application = response.json()
    app_id = application["id"]
    print(f"   Application created: {app_id}")
    
    # 13. List applications
    print("13. Listing applications...")
    response = client.get("/api/v1/applications", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    applications = response.json()
    assert len(applications) >= 1
    print(f"   Found {len(applications)} application(s)")
    
    # 14. Get Kanban board
    print("14. Getting Kanban board...")
    response = client.get("/api/v1/applications/board", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    board = response.json()
    assert "columns" in board and len(board["columns"]) == 13
    print(f"   Kanban board has {len(board)} columns")
    
    # 15. Update application status
    print("15. Updating application status...")
    response = client.patch(f"/api/v1/applications/{app_id}", json={"status": "APPLIED"}, headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    updated_app = response.json()
    assert updated_app["status"] == "APPLIED"
    print("   Application status updated to 'applied'")
    
    # 16. Test analytics
    print("16. Testing analytics...")
    response = client.get("/api/v1/analytics/overview", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    analytics = response.json()
    print(f"   Analytics: {analytics['applications']['total']} applications, {analytics['applications']['interview_rate_pct']:.1f}% interview rate")
    
    # 17. Test AI health endpoint (should show all NOT_CONFIGURED)
    print("17. Testing AI health endpoint...")
    response = client.get("/api/v1/ai/providers", headers=headers)
    assert response.status_code == 200, f"Update status failed: {response.text}"
    providers = response.json()
    for p in providers:
        assert p["status"] in ["NOT_CONFIGURED", "OFFLINE"]
    provider_status = [f'{p["name"]}={p["status"]}' for p in providers]
    print(f"   All providers correctly report: {provider_status}")
    
    print("\nE2E Integration Test PASSED - Full workflow works without Oracle!")
    return True

def test_user_isolation():
    """Test that users cannot access each other's data"""
    print("\n=== E2E Test: User Isolation ===")
    
    clean_db()
    
    # Create two users
    user1_data = {"email": "user1@test.com", "password": "Password123!", "full_name": "User One"}
    user2_data = {"email": "user2@test.com", "password": "Password123!", "full_name": "User Two"}
    
    client.post("/api/v1/auth/register", json=user1_data)
    client.post("/api/v1/auth/register", json=user2_data)
    
    # Login both
    response1 = client.post("/api/v1/auth/token", data={"username": "user1@test.com", "password": "Password123!"})
    response2 = client.post("/api/v1/auth/token", data={"username": "user2@test.com", "password": "Password123!"})
    
    headers1 = {"Authorization": f"Bearer {response1.json()['access_token']}"}
    headers2 = {"Authorization": f"Bearer {response2.json()['access_token']}"}
    
    # User 1 creates a profile
    client.put("/api/v1/profiles", json={"summary": "User 1 profile", "skills": ["Python"]}, headers=headers1)
    
    # User 2 should not see User 1's profile
    response = client.get("/api/v1/profiles", headers=headers2)
    print(f"   Profile response for user2: {response.status_code} - {response.json()}"); assert response.status_code == 200 and response.json() is None  # No profile for user 2
    
    # User 1 creates a job
    job_data = {"title": "Job 1", "company": "Company A", "location": "SF", "description": "Desc", "source": "manual", "external_id": "ext-1"}
    client.post("/api/v1/jobs", json=job_data, headers=headers1)
    
    # User 2 should not see User 1's jobs
    response = client.get("/api/v1/jobs", headers=headers2)
    jobs = response.json()
    assert len(jobs) == 0
    
    print("   User isolation verified")
    return True

def run_e2e_tests():
    print("=" * 60)
    print("END-TO-END INTEGRATION TESTS")
    print("=" * 60)
    
    try:
        # Initialize DB
        init_db()
        
        test_full_workflow()
        test_user_isolation()
        
        print("\n" + "=" * 60)
        print("ALL E2E INTEGRATION TESTS PASSED")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\nE2E TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = run_e2e_tests()
    sys.exit(0 if success else 1)
