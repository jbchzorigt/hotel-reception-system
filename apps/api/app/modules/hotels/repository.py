"""Data access for hotels."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.user import UserHotelAccess
from app.modules.hotels.models import Hotel

_LOAD = (selectinload(Hotel.images), selectinload(Hotel.location))


def get(db: Session, hotel_id: uuid.UUID) -> Hotel | None:
    stmt = (
        select(Hotel)
        .where(Hotel.id == hotel_id, Hotel.deleted_at.is_(None))
        .options(*_LOAD)
    )
    return db.execute(stmt).scalar_one_or_none()


def list_for_tenant(db: Session, tenant_id: uuid.UUID) -> list[Hotel]:
    stmt = (
        select(Hotel)
        .where(Hotel.tenant_id == tenant_id, Hotel.deleted_at.is_(None))
        .options(*_LOAD)
        .order_by(Hotel.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def list_assigned(db: Session, user_id: uuid.UUID, tenant_id: uuid.UUID) -> list[Hotel]:
    stmt = (
        select(Hotel)
        .join(UserHotelAccess, UserHotelAccess.hotel_id == Hotel.id)
        .where(
            UserHotelAccess.user_id == user_id,
            Hotel.tenant_id == tenant_id,
            Hotel.deleted_at.is_(None),
        )
        .options(*_LOAD)
        .order_by(Hotel.created_at.desc())
    )
    return list(db.execute(stmt).scalars().unique().all())
