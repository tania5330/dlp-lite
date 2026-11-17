from __future__ import annotations
from contextvars import ContextVar

_current_org: ContextVar[int | None] = ContextVar("current_org", default=None)


def set_current_org(org_id: int | None) -> None:
    _current_org.set(org_id)


def get_current_org() -> int | None:
    return _current_org.get()


def require_current_org() -> int:
    org = get_current_org()
    if org is None:
        raise RuntimeError("No hay organización activa en el contexto")
    return org
