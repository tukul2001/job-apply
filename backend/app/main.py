# Application Initialization Script (Backend)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.api import api_router
from app.core.config import settings, cors_origins
from app.core.database import init_db, get_db
from app.core.logging import setup_logging
from app.services.agent_orchestration.registry import get_message_bus, get_registry
from app.services.integrations.scheduler import IntegrationScheduler

setup_logging()

# Global scheduler instance for lifespan management
_scheduler_instance: IntegrationScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Local-first: create tables on SQLite so first run needs zero setup.
    # (Alembic migrations are the path for PostgreSQL in production.)
    init_db()

    # Start integration scheduler
    global _scheduler_instance
    db = next(get_db())
    _scheduler_instance = IntegrationScheduler(db)
    _scheduler_instance.start()

    # Schedule all enabled providers
    from app.models.integrations import JobProvider
    providers = db.query(JobProvider).filter(JobProvider.enabled == True).all()
    for provider in providers:
        _scheduler_instance.add_provider_sync_job(provider)

    yield

    # Shutdown scheduler
    if _scheduler_instance:
        _scheduler_instance.stop()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
def root():
    return {"message": "AI Career Agent API is online", "version": settings.VERSION}
