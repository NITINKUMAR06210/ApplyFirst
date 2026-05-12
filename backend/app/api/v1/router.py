from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    assisted_apply,
    auth,
    email_connections,
    feeds,
    health,
    jobs,
    llm_settings,
    matching,
    monitoring,
    profile,
    system,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(llm_settings.router, prefix="/llm-settings", tags=["llm-settings"])
api_router.include_router(profile.router, prefix="/profile", tags=["profile"])
api_router.include_router(ai.router, prefix="/ai", tags=["ai"])
api_router.include_router(matching.router, prefix="/matching", tags=["matching"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
api_router.include_router(assisted_apply.router, prefix="/jobs", tags=["assisted-apply"])
api_router.include_router(feeds.router, prefix="/job-feeds", tags=["job-feeds"])
api_router.include_router(email_connections.router, prefix="/email-connections", tags=["email-connections"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["monitoring"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
