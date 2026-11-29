from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai_settings,
    analytics,
    agents,
    application_workflow,
    applications,
    assistant,
    auth,
    browser,
    company_intelligence,
    document_verification,
    integrations,
    interview,
    jd,
    job_discovery,
    jobs,
    profiles,
    reporting,
    resumes,
    salary_benchmark,
    tailoring,
    portals,
    templates,
    sync,
)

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
api_router.include_router(interview.router)
api_router.include_router(assistant.router)
api_router.include_router(analytics.router)
api_router.include_router(ai_settings.router)
api_router.include_router(company_intelligence.router)
api_router.include_router(job_discovery.router)
api_router.include_router(document_verification.router)
api_router.include_router(salary_benchmark.router)
api_router.include_router(reporting.router)
api_router.include_router(integrations.router)
api_router.include_router(agents.router)
api_router.include_router(application_workflow.router)
api_router.include_router(portals.router)
api_router.include_router(templates.router)
api_router.include_router(sync.router)


@api_router.get("/health")
def health_check():
    return {"status": "healthy"}
