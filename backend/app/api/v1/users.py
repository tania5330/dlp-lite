from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.core.security import hash_password
from app.models.role import Role
from app.models.user import User
from app.schemas.user import UserCreate, UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserRead])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.USER_READ)),
):
    users = (await db.execute(select(User))).scalars().all()
    return [
        UserRead(
            id=u.id, email=u.email, username=u.username,
            is_active=u.is_active, organization_id=u.organization_id, roles=u.role_names,
        )
        for u in users
    ]


@router.post("", response_model=UserRead, status_code=201)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.USER_WRITE)),
):
    user = User(
        email=payload.email, username=payload.username,
        password_hash=hash_password(payload.password),
        organization_id=payload.organization_id,
    )
    roles = (await db.execute(select(Role).where(Role.name.in_(payload.roles)))).scalars().all()
    user.roles = list(roles)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserRead(
        id=user.id, email=user.email, username=user.username,
        is_active=user.is_active, organization_id=user.organization_id, roles=user.role_names,
    )
