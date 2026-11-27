from fastapi import APIRouter

from app.api.v1.endpoints import ai_settings, auth, jd, jobs, profiles, resumes

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(profiles.router)
api_router.include_router(resumes.router)
api_router.include_router(jobs.router)
api_router.include_router(jd.router)
api_router.include_router(ai_settings.router)


@api_router.get("/health")
def health_check():
    return {"status": "healthy"}
