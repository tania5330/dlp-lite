from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.feature_flags import FeatureFlagService
from app.core.permissions import Permission, require_permission
from app.models.user import User
from app.schemas.feature_flag import FlagOut, FlagUpdate

router = APIRouter(prefix="/feature-flags", tags=["feature-flags"])


@router.get("/{org_id}", response_model=dict[str, FlagOut])
async def list_flags(
    org_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.FLAG_READ)),
):
    return await FeatureFlagService(db).all_for_org(org_id)


@router.patch("/{org_id}/{key}", response_model=FlagOut)
async def update_flag(
    org_id: int, key: str, payload: FlagUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(Permission.FLAG_WRITE)),
):
    result = await FeatureFlagService(db).set(org_id, key, payload.value, actor_id=user.id)
    return FlagOut(key=result.key, value=result.value, description=result.description)
