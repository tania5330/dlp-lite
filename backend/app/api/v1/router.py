from fastapi import APIRouter

from app.api.v1 import (
    audit, auth, chat, dashboard, feature_flags, files, findings, health,
    internal, organizations, remediation, reports, repositories, users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(feature_flags.router)
api_router.include_router(repositories.router)
api_router.include_router(files.router)
api_router.include_router(findings.router)
api_router.include_router(remediation.router)
api_router.include_router(dashboard.router)
api_router.include_router(reports.router)
api_router.include_router(audit.router)
api_router.include_router(internal.router)
