from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.permissions import Permission, require_permission
from app.models.organization import Organization
from app.models.user import User
from app.schemas.organization import OrganizationCreate, OrganizationOut

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("", response_model=list[OrganizationOut])
async def list_orgs(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.ORG_READ)),
):
    rows = (await db.execute(select(Organization).order_by(Organization.name))).scalars().all()
    return rows


@router.post("", response_model=OrganizationOut, status_code=201)
async def create_org(
    payload: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission(Permission.ORG_WRITE)),
):
    exists = (await db.execute(select(Organization).where(Organization.slug == payload.slug))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Slug ya existe")
    org = Organization(**payload.model_dump())
    db.add(org)
    await db.flush()
    return org
