from fastapi import APIRouter

from app.api.v1.endpoints import ai_settings, applications, auth, browser, jd, jobs, profiles, resumes, tailoring

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(profiles.router)
# tailoring before resumes: its /resumes/cover-letters routes must not be
# captured by resumes' /{resume_id} int param
api_router.include_router(tailoring.router)
api_router.include_router(resumes.router)
api_router.include_router(jobs.router)
api_router.include_router(jd.router)
api_router.include_router(applications.router)
api_router.include_router(browser.router)
api_router.include_router(ai_settings.router)


@api_router.get("/health")
def health_check():
    return {"status": "healthy"}
