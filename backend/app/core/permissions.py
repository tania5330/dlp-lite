from __future__ import annotations

from enum import Enum
from typing import Iterable

from fastapi import Depends, HTTPException, status

from app.core.security import get_current_user
from app.models.user import User


class Role(str, Enum):
    ADMIN = "administrador"
    ANALYST = "analista_soc"
    AUDITOR = "auditor"


class Permission(str, Enum):
    FILE_READ = "file:read"
    FINDING_READ = "finding:read"
    FINDING_WRITE = "finding:write"
    FINDING_DISMISS = "finding:dismiss"
    REMEDIATION_EXECUTE = "remediation:execute"
    REMEDIATION_READ = "remediation:read"
    REPORT_READ = "report:read"
    REPORT_EXPORT = "report:export"
    REPOSITORY_READ = "repository:read"
    REPOSITORY_WRITE = "repository:write"
    USER_READ = "user:read"
    USER_WRITE = "user:write"
    ROLE_READ = "role:read"
    ROLE_WRITE = "role:write"
    AUDIT_READ = "audit:read"
    AUDIT_EXPORT = "audit:export"
    ORG_READ = "org:read"
    ORG_WRITE = "org:write"
    FLAG_READ = "flag:read"
    FLAG_WRITE = "flag:write"


ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.ADMIN: set(Permission),
    Role.ANALYST: {
        Permission.FILE_READ,
        Permission.FINDING_READ, Permission.FINDING_WRITE, Permission.FINDING_DISMISS,
        Permission.REMEDIATION_EXECUTE, Permission.REMEDIATION_READ,
        Permission.REPORT_READ, Permission.REPORT_EXPORT,
        Permission.REPOSITORY_READ,
        Permission.AUDIT_READ,
        Permission.ORG_READ, Permission.FLAG_READ,
    },
    Role.AUDITOR: {
        Permission.FILE_READ,
        Permission.FINDING_READ,
        Permission.REMEDIATION_READ,
        Permission.REPORT_READ, Permission.REPORT_EXPORT,
        Permission.REPOSITORY_READ,
        Permission.USER_READ, Permission.ROLE_READ,
        Permission.AUDIT_READ, Permission.AUDIT_EXPORT,
        Permission.ORG_READ, Permission.FLAG_READ,
    },
}


def has_permission(user: User, permission: Permission) -> bool:
    if getattr(user, "is_superadmin", False):
        return True
    for name in user.role_names:
        try:
            role = Role(name)
        except ValueError:
            continue
        if permission in ROLE_PERMISSIONS.get(role, set()):
            return True
    return False


def require_permission(*permissions: Permission, any_of: bool = False):
    required = set(permissions)

    async def _guard(user: User = Depends(get_current_user)) -> User:
        if not required:
            return user
        check = any if any_of else all
        if not check(has_permission(user, p) for p in required):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "DLP-AUTH-006", "message": "Permisos insuficientes"},
            )
        return user

    return _guard


def permissions_for(user: User) -> Iterable[Permission]:
    if getattr(user, "is_superadmin", False):
        return set(Permission)
    out: set[Permission] = set()
    for name in user.role_names:
        try:
            out |= ROLE_PERMISSIONS.get(Role(name), set())
        except ValueError:
            continue
    return out
