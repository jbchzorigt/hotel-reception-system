"""Enqueue side of police matching. No results ever flow back to hotel APIs."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.police_match.models import PoliceMatchEvent


def enqueue_match(
    db: Session,
    *,
    registry_hash: str,
    guest_id: uuid.UUID,
    tenant_id: uuid.UUID,
    hotel_id: uuid.UUID,
) -> PoliceMatchEvent:
    """Add a QUEUED event to the outbox within the caller's transaction.

    The caller commits; the async worker (police side) will pick it up. This
    function deliberately returns nothing that could leak a match outcome.
    """
    event = PoliceMatchEvent(
        registry_hash=registry_hash,
        guest_id=guest_id,
        tenant_id=tenant_id,
        hotel_id=hotel_id,
    )
    db.add(event)
    return event
