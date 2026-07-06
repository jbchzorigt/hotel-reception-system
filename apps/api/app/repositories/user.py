"""Data access for users and hotel assignments."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserHotelAccess


def get_by_email(db: Session, email: str) -> User | None:
    stmt = select(User).where(
        User.email == email.lower(), User.deleted_at.is_(None)
    )
    return db.execute(stmt).scalar_one_or_none()


def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
    return db.execute(stmt).scalar_one_or_none()


def hotel_assignment_exists(
    db: Session, user_id: uuid.UUID, hotel_id: uuid.UUID
) -> bool:
    stmt = select(UserHotelAccess.id).where(
        UserHotelAccess.user_id == user_id,
        UserHotelAccess.hotel_id == hotel_id,
    )
    return db.execute(stmt).first() is not None


def list_hotel_ids(db: Session, user_id: uuid.UUID) -> list[uuid.UUID]:
    stmt = select(UserHotelAccess.hotel_id).where(
        UserHotelAccess.user_id == user_id
    )
    return list(db.execute(stmt).scalars().all())
