from __future__ import annotations
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.db.session import SessionLocal
from app.services.audit_service import AuditService
from app.utils.audit_context import set_audit_actor


AUDITED_PREFIXES = (
    "/api/v1/findings",
    "/api/v1/remediation",
    "/api/v1/users",
    "/api/v1/reports",
    "/api/v1/audit",
    "/api/v1/repositories",
    "/api/v1/organizations",
    "/api/v1/feature-flags",
)

METHOD_ACTION = {"GET": "read", "POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if not path.startswith(AUDITED_PREFIXES):
            return await call_next(request)

        request_id = getattr(request.state, "request_id", None)
        set_audit_actor(None, None, request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            await self._write(request, request_id, 500, time.perf_counter() - start, str(exc))
            raise
        await self._write(request, request_id, response.status_code, time.perf_counter() - start, None)
        return response

    async def _write(self, request: Request, request_id: str | None, status: int, dur: float, error: str | None):
        try:
            user = getattr(request.state, "user", None)
            module = request.url.path.strip("/").split("/")[2] if len(request.url.path.strip("/").split("/")) > 2 else "root"
            async with SessionLocal() as session:
                svc = AuditService(session)
                await svc.record(
                    user_id=getattr(user, "id", None),
                    username=getattr(user, "username", None),
                    module=module,
                    action=METHOD_ACTION.get(request.method, request.method.lower()),
                    method=request.method,
                    path=request.url.path,
                    query=str(request.url.query),
                    status_code=status,
                    ip=request.client.host if request.client else None,
                    user_agent=request.headers.get("user-agent"),
                    request_id=request_id,
                    duration_ms=round(dur * 1000, 2),
                    error=error,
                )
                await session.commit()
        except Exception:
            pass
