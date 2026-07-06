"""Data access for tenant user management."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.user import User, UserHotelAccess


def get_tenant_user(
    db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID
) -> User | None:
    stmt = (
        select(User)
        .where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.deleted_at.is_(None),
        )
        .options(selectinload(User.hotel_access))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_tenant_users(db: Session, tenant_id: uuid.UUID) -> list[User]:
    stmt = (
        select(User)
        .where(User.tenant_id == tenant_id, User.deleted_at.is_(None))
        .options(selectinload(User.hotel_access))
        .order_by(User.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def access_for(
    db: Session, user_id: uuid.UUID, hotel_id: uuid.UUID
) -> UserHotelAccess | None:
    stmt = select(UserHotelAccess).where(
        UserHotelAccess.user_id == user_id,
        UserHotelAccess.hotel_id == hotel_id,
    )
    return db.execute(stmt).scalar_one_or_none()
