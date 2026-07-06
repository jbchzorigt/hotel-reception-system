"""Data access for reception shifts."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.shifts.enums import ShiftStatus
from app.modules.shifts.models import ReceptionShift


def open_shift_for(
    db: Session, hotel_id: uuid.UUID, user_id: uuid.UUID
) -> ReceptionShift | None:
    """The caller's own currently-open shift at a hotel (one per reception/hotel)."""
    stmt = select(ReceptionShift).where(
        ReceptionShift.hotel_id == hotel_id,
        ReceptionShift.opened_by_user_id == user_id,
        ReceptionShift.status == ShiftStatus.OPEN,
    )
    return db.execute(stmt).scalar_one_or_none()


def get_shift(db: Session, shift_id: uuid.UUID) -> ReceptionShift | None:
    return db.get(ReceptionShift, shift_id)


def list_shifts(db: Session, hotel_id: uuid.UUID) -> list[ReceptionShift]:
    stmt = (
        select(ReceptionShift)
        .where(ReceptionShift.hotel_id == hotel_id)
        .order_by(ReceptionShift.opened_at.desc())
    )
    return list(db.execute(stmt).scalars().all())
