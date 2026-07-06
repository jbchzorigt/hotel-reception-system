"""Room type and room endpoints (RCSYSTEM).

Permission gating (only hotel roles hold these, so platform/police are rejected):
- create/update -> ROOM_MANAGE (TENANT_SUPER_ADMIN, MANAGER)
- read/list     -> ROOM_READ   (TSA, ADMIN, MANAGER, RECEPTION, CLEANER; scoped)
Hotel access (tenant + assignment) is enforced in the service layer.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.rooms import service
from app.modules.rooms.schemas import (
    RoomCreate,
    RoomListResponse,
    RoomBoardResponse,
    RoomOut,
    RoomTypeCreate,
    RoomTypeListResponse,
    RoomTypeOut,
    RoomTypeUpdate,
    RoomUpdate,
)
from app.rbac.permissions import Permission

router = APIRouter(tags=["rooms"])

_can_manage = require_permission(Permission.ROOM_MANAGE)
_can_read = require_permission(Permission.ROOM_READ)


# ---- Room types ----
@router.post(
    "/hotels/{hotel_id}/room-types",
    response_model=RoomTypeOut,
    status_code=status.HTTP_201_CREATED,
)
def create_room_type(
    hotel_id: uuid.UUID,
    payload: RoomTypeCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> RoomTypeOut:
    return RoomTypeOut.model_validate(
        service.create_room_type(db, user, hotel_id, payload)
    )


@router.get("/hotels/{hotel_id}/room-types", response_model=RoomTypeListResponse)
def list_room_types(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_read),
) -> RoomTypeListResponse:
    items = service.list_room_types(db, user, hotel_id)
    return RoomTypeListResponse(
        items=[RoomTypeOut.model_validate(rt) for rt in items], total=len(items)
    )


@router.patch("/room-types/{room_type_id}", response_model=RoomTypeOut)
def update_room_type(
    room_type_id: uuid.UUID,
    payload: RoomTypeUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> RoomTypeOut:
    return RoomTypeOut.model_validate(
        service.update_room_type(db, user, room_type_id, payload)
    )


# ---- Rooms ----
@router.post(
    "/hotels/{hotel_id}/rooms",
    response_model=RoomOut,
    status_code=status.HTTP_201_CREATED,
)
def create_room(
    hotel_id: uuid.UUID,
    payload: RoomCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> RoomOut:
    return RoomOut.model_validate(service.create_room(db, user, hotel_id, payload))


@router.get("/hotels/{hotel_id}/rooms", response_model=RoomListResponse)
def list_rooms(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_read),
) -> RoomListResponse:
    items = service.list_rooms(db, user, hotel_id)
    return RoomListResponse(
        items=[RoomOut.model_validate(r) for r in items], total=len(items)
    )


@router.patch("/rooms/{room_id}", response_model=RoomOut)
def update_room(
    room_id: uuid.UUID,
    payload: RoomUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> RoomOut:
    return RoomOut.model_validate(service.update_room(db, user, room_id, payload))


@router.get("/hotels/{hotel_id}/room-board", response_model=RoomBoardResponse)
def room_board(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_read),
) -> RoomBoardResponse:
    return service.get_room_board(db, user, hotel_id)
