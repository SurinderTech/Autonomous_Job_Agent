from fastapi import APIRouter

from app.api.v1 import (
    admin,
    agent,
    auth,
    dashboard,
    health,
    integrations,
    jobs,
    matches,
    notifications,
    preferences,
    profile,
    sources,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(preferences.router)
api_router.include_router(jobs.router)
api_router.include_router(matches.router)
api_router.include_router(sources.router)
api_router.include_router(notifications.router)
api_router.include_router(dashboard.router)
api_router.include_router(agent.router)
api_router.include_router(integrations.router)
api_router.include_router(admin.router)
