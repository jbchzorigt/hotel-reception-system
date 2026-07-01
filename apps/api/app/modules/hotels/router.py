"""Hotel endpoints (RCSYSTEM).

Permission gating (only hotel roles hold these permissions, so platform/police
users are implicitly rejected):
- create        -> HOTEL_CREATE  (TENANT_SUPER_ADMIN)
- read/list/get -> HOTEL_READ    (all hotel roles, scoped)
- edit/images/location -> HOTEL_MANAGE (TENANT_SUPER_ADMIN, MANAGER)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.hotels import service
from app.modules.hotels.schemas import (
    HotelCreate,
    HotelImageCreate,
    HotelListResponse,
    HotelLocationUpdate,
    HotelOut,
    HotelUpdate,
)
from app.rbac.permissions import Permission

router = APIRouter(prefix="/hotels", tags=["hotels"])

_can_create = require_permission(Permission.HOTEL_CREATE)
_can_read = require_permission(Permission.HOTEL_READ)
_can_manage = require_permission(Permission.HOTEL_MANAGE)


@router.post("", response_model=HotelOut, status_code=status.HTTP_201_CREATED)
def create_hotel(
    payload: HotelCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_create),
) -> HotelOut:
    return HotelOut.model_validate(service.create_hotel(db, user, payload))


@router.get("", response_model=HotelListResponse)
def list_hotels(
    db: DbSession,
    user: CurrentUser = Depends(_can_read),
) -> HotelListResponse:
    hotels = service.list_hotels(db, user)
    return HotelListResponse(
        items=[HotelOut.model_validate(h) for h in hotels], total=len(hotels)
    )


@router.get("/{hotel_id}", response_model=HotelOut)
def get_hotel(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_read),
) -> HotelOut:
    return HotelOut.model_validate(service.resolve_hotel(db, user, hotel_id))


@router.patch("/{hotel_id}", response_model=HotelOut)
def update_hotel(
    hotel_id: uuid.UUID,
    payload: HotelUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> HotelOut:
    return HotelOut.model_validate(service.update_hotel(db, user, hotel_id, payload))


@router.post(
    "/{hotel_id}/images", response_model=HotelOut, status_code=status.HTTP_201_CREATED
)
def add_hotel_image(
    hotel_id: uuid.UUID,
    payload: HotelImageCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> HotelOut:
    return HotelOut.model_validate(service.add_image(db, user, hotel_id, payload))


@router.patch("/{hotel_id}/location", response_model=HotelOut)
def update_hotel_location(
    hotel_id: uuid.UUID,
    payload: HotelLocationUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> HotelOut:
    return HotelOut.model_validate(
        service.update_location(db, user, hotel_id, payload)
    )
