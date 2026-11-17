from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.utils.tenant_context import set_current_org


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        org_id: int | None = None
        header = request.headers.get("X-Organization-Id")
        if header and header.isdigit():
            org_id = int(header)
        user = getattr(request.state, "user", None)
        if user is not None and org_id is None:
            org_id = getattr(user, "organization_id", None)
        set_current_org(org_id)
        try:
            return await call_next(request)
        finally:
            set_current_org(None)
