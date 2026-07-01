"""Audit recording helper. Adds a row to the caller's open transaction."""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


def record(
    db: Session,
    *,
    action: str,
    actor_user_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    hotel_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    shift_id: uuid.UUID | None = None,
    context: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        hotel_id=hotel_id,
        entity_type=entity_type,
        entity_id=entity_id,
        shift_id=shift_id,
        context=context,
    )
    db.add(entry)
    return entry
