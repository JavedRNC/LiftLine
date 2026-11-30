"""Audit trail: who did what, to which entity, when, from which IP."""
from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog, User
from .ratelimit import client_ip


def audit(db: Session, request: Request | None, actor: User | None, action: str,
          entity: str, entity_id: int | None = None, summary: dict | None = None,
          gym_id: int | None = None) -> None:
    db.add(AuditLog(
        gym_id=gym_id if gym_id is not None else (actor.gym_id if actor else None),
        actor_id=actor.id if actor else None,
        action=action,
        entity=entity,
        entity_id=entity_id,
        summary=summary or {},
        ip=client_ip(request) if request is not None else None,
    ))
