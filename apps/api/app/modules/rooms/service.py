"""Room type / room business logic.

Hotel access (tenant + per-hotel assignment) is enforced by reusing
`hotels.service.resolve_hotel`, so cross-tenant access returns 404 and
same-tenant-unassigned returns 403. Permission gating (ROOM_MANAGE / ROOM_READ)
happens at the router.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.hotels.service import resolve_hotel
from app.modules.rooms import repository as repo
from app.modules.rooms.models import Room, RoomType
from app.modules.rooms.schemas import (
    RoomCreate,
    RoomTypeCreate,
    RoomTypeUpdate,
    RoomUpdate,
)


def _room_type_or_404(db: Session, room_type_id: uuid.UUID) -> RoomType:
    rt = repo.get_room_type(db, room_type_id)
    if rt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Room type not found"
        )
    return rt


def _room_or_404(db: Session, room_id: uuid.UUID) -> Room:
    room = repo.get_room(db, room_id)
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Room not found"
        )
    return room


# ---- Room types ----
def create_room_type(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: RoomTypeCreate
) -> RoomType:
    resolve_hotel(db, user, hotel_id)  # enforce hotel access
    rt = RoomType(hotel_id=hotel_id, **payload.model_dump())
    db.add(rt)
    db.commit()
    db.refresh(rt)
    return rt


def list_room_types(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID
) -> list[RoomType]:
    resolve_hotel(db, user, hotel_id)
    return repo.list_room_types(db, hotel_id)


def update_room_type(
    db: Session, user: CurrentUser, room_type_id: uuid.UUID, payload: RoomTypeUpdate
) -> RoomType:
    rt = _room_type_or_404(db, room_type_id)
    resolve_hotel(db, user, rt.hotel_id)  # enforce access via the owning hotel
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rt, field, value)
    db.commit()
    db.refresh(rt)
    return rt


# ---- Rooms ----
def _validate_room_type_in_hotel(
    db: Session, hotel_id: uuid.UUID, room_type_id: uuid.UUID
) -> None:
    rt = repo.get_room_type(db, room_type_id)
    if rt is None or rt.hotel_id != hotel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Room type is not in this hotel",
        )


def create_room(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: RoomCreate
) -> Room:
    resolve_hotel(db, user, hotel_id)
    _validate_room_type_in_hotel(db, hotel_id, payload.room_type_id)
    room = Room(hotel_id=hotel_id, **payload.model_dump())
    db.add(room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Room number already exists in this hotel",
        )
    return _room_or_404(db, room.id)


def list_rooms(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[Room]:
    resolve_hotel(db, user, hotel_id)
    return repo.list_rooms(db, hotel_id)


def update_room(
    db: Session, user: CurrentUser, room_id: uuid.UUID, payload: RoomUpdate
) -> Room:
    room = _room_or_404(db, room_id)
    resolve_hotel(db, user, room.hotel_id)
    data = payload.model_dump(exclude_unset=True)
    if "room_type_id" in data and data["room_type_id"] is not None:
        _validate_room_type_in_hotel(db, room.hotel_id, data["room_type_id"])
    for field, value in data.items():
        setattr(room, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Room number already exists in this hotel",
        )
    return _room_or_404(db, room.id)


def get_room_board(db: Session, user: CurrentUser, hotel_id: uuid.UUID):
    """Build the room board for a hotel.

    Enforces hotel access (tenant + assignment). Cleaners get a *limited* board:
    per-room occupancy and the occupancy summary counts are hidden, since a
    cleaner should not see explicit guest-presence data. All housekeeping-relevant
    statuses remain visible.
    """
    from app.modules.rooms.enums import (
        CleaningStatus,
        MinibarStatus,
        OccupancyStatus,
        OperationalStatus,
    )
    from app.modules.rooms.schemas import (
        RoomBoardItem,
        RoomBoardResponse,
        RoomBoardSummary,
    )
    from app.rbac.roles import Role

    resolve_hotel(db, user, hotel_id)
    rooms = repo.list_rooms(db, hotel_id)
    limited = user.role == Role.CLEANER

    items = [
        RoomBoardItem(
            id=r.id,
            room_number=r.room_number,
            floor=r.floor,
            room_type_id=r.room_type_id,
            room_type_name=r.room_type.name if r.room_type else None,
            occupancy_status=None if limited else r.occupancy_status,
            cleaning_status=r.cleaning_status,
            minibar_status=r.minibar_status,
            operational_status=r.operational_status,
            ready_status=r.is_ready,
        )
        for r in rooms
    ]

    summary = RoomBoardSummary(
        total=len(rooms),
        ready=sum(1 for r in rooms if r.is_ready),
        dirty=sum(1 for r in rooms if r.cleaning_status == CleaningStatus.DIRTY),
        cleaning=sum(
            1 for r in rooms if r.cleaning_status == CleaningStatus.CLEANING_IN_PROGRESS
        ),
        minibar_missing=sum(
            1 for r in rooms if r.minibar_status == MinibarStatus.MISSING_ITEMS
        ),
        maintenance=sum(
            1 for r in rooms if r.operational_status == OperationalStatus.MAINTENANCE
        ),
        vacant=None
        if limited
        else sum(1 for r in rooms if r.occupancy_status == OccupancyStatus.VACANT),
        occupied=None
        if limited
        else sum(1 for r in rooms if r.occupancy_status == OccupancyStatus.OCCUPIED),
    )

    return RoomBoardResponse(
        hotel_id=hotel_id, limited=limited, summary=summary, rooms=items
    )
