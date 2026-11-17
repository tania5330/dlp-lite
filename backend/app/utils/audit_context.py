from __future__ import annotations
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(slots=True)
class AuditActor:
    user_id: int | None
    username: str | None
    request_id: str | None


_actor: ContextVar[AuditActor] = ContextVar(
    "audit_actor", default=AuditActor(None, None, None)
)


def set_audit_actor(user_id: int | None, username: str | None, request_id: str | None) -> None:
    _actor.set(AuditActor(user_id=user_id, username=username, request_id=request_id))


def get_audit_actor() -> AuditActor:
    return _actor.get()
