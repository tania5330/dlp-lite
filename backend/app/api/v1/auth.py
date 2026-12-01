from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.core.security import (
    create_access_token, create_refresh_token, decode_token, get_current_user,
    verify_password,
)
from app.db.session import SessionLocal
from app.models.session import UserSession
from app.models.user import User
from app.schemas.auth import LoginRequest, LoginResponse, UserOut
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


async def _audit(**kwargs) -> None:
    """Registra un evento de autenticación en su propia transacción.

    Se usa una sesión dedicada para que el registro persista aunque la
    petición termine en error (p. ej. credenciales inválidas).
    """
    try:
        async with SessionLocal() as session:
            await AuditService(session).record(**kwargs)
            await session.commit()
    except Exception:  # pragma: no cover - el fallo de auditoría no debe romper el login
        logger.exception("No se pudo registrar el evento de auditoría de autenticación")


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        await _audit(
            user_id=None, username=None, module="auth", action="login_failed",
            method="POST", path="/api/v1/auth/login", status_code=401,
            ip=_ip(request), extra={"email": payload.email},
        )
        raise HTTPException(status_code=401, detail={"code": "DLP-AUTH-001", "message": "Credenciales inválidas"})
    if not user.is_active:
        await _audit(
            user_id=user.id, username=user.username, module="auth", action="login_blocked",
            method="POST", path="/api/v1/auth/login", status_code=403,
            ip=_ip(request), extra={"email": payload.email},
        )
        raise HTTPException(status_code=403, detail={"code": "DLP-AUTH-004", "message": "Cuenta bloqueada"})

    access = create_access_token(str(user.id), {"roles": user.role_names, "org": user.organization_id})
    refresh = create_refresh_token(str(user.id))
    refresh_hash = hashlib.sha256(refresh.encode()).hexdigest()
    db.add(UserSession(
        user_id=user.id, refresh_token_hash=refresh_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_days),
    ))
    await db.flush()

    await AuditService(db).record(
        user_id=user.id, username=user.username, module="auth", action="login",
        method="POST", path="/api/v1/auth/login", status_code=200, ip=_ip(request),
        extra={"email": user.email},
    )

    return LoginResponse(
        accessToken=access, refreshToken=refresh,
        user=UserOut(
            id=user.id, email=user.email, username=user.username,
            roles=user.role_names, organizationId=user.organization_id,
            isSuperadmin=user.is_superadmin,
        ),
        organizationId=user.organization_id,
    )


@router.post("/logout")
async def logout(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked.is_(False))
        .values(revoked=True)
    )
    await AuditService(db).record(
        user_id=user.id, username=user.username, module="auth", action="logout",
        method="POST", path="/api/v1/auth/logout", status_code=200, ip=_ip(request),
    )
    return {"ok": True}


@router.post("/refresh")
async def refresh(payload: dict, db: AsyncSession = Depends(get_db)):
    token = payload.get("refreshToken")
    if not token:
        raise HTTPException(status_code=400, detail="refreshToken requerido")
    data = decode_token(token, refresh=True)
    refresh_hash = hashlib.sha256(token.encode()).hexdigest()
    session = (await db.execute(
        select(UserSession).where(UserSession.refresh_token_hash == refresh_hash, UserSession.revoked.is_(False))
    )).scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=401, detail={"code": "DLP-AUTH-003", "message": "Refresh inválido"})
    return {"accessToken": create_access_token(str(data["sub"]))}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut(
        id=user.id, email=user.email, username=user.username,
        roles=user.role_names, organizationId=user.organization_id,
        isSuperadmin=user.is_superadmin,
    )
