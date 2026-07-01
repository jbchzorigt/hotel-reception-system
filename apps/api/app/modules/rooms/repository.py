"""Data access for room types and rooms."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.rooms.models import Room, RoomType


def get_room_type(db: Session, room_type_id: uuid.UUID) -> RoomType | None:
    stmt = select(RoomType).where(
        RoomType.id == room_type_id, RoomType.deleted_at.is_(None)
    )
    return db.execute(stmt).scalar_one_or_none()


def list_room_types(db: Session, hotel_id: uuid.UUID) -> list[RoomType]:
    stmt = (
        select(RoomType)
        .where(RoomType.hotel_id == hotel_id, RoomType.deleted_at.is_(None))
        .order_by(RoomType.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_room(db: Session, room_id: uuid.UUID) -> Room | None:
    stmt = (
        select(Room)
        .where(Room.id == room_id, Room.deleted_at.is_(None))
        .options(selectinload(Room.room_type))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_rooms(db: Session, hotel_id: uuid.UUID) -> list[Room]:
    stmt = (
        select(Room)
        .where(Room.hotel_id == hotel_id, Room.deleted_at.is_(None))
        .options(selectinload(Room.room_type))
        .order_by(Room.room_number)
    )
    return list(db.execute(stmt).scalars().all())
