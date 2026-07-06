"""Minibar endpoints.

MINIBAR_MANAGE (MANAGER, TSA): items/price/stock. MINIBAR_CONSUME (RECEPTION,
MANAGER, TSA): add consumption / confirm missing (charge). MINIBAR_CHECK
(CLEANER, RECEPTION, MANAGER, TSA): check / mark full / report missing.
MINIBAR_VIEW: list items. Cleaner cannot charge (no MINIBAR_CONSUME).
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.minibar import service
from app.modules.minibar.schemas import (
    ConsumptionCreate,
    ConsumptionOut,
    MinibarCheckRequest,
    MinibarCheckResponse,
    MinibarItemCreate,
    MinibarItemListResponse,
    MinibarItemOut,
    MinibarItemUpdate,
    MissingConfirmResponse,
    MissingReportListResponse,
    RoomMinibarResponse,
    RoomMinibarSetRequest,
)
from app.modules.minibar.enums import MissingReportStatus
from app.rbac.permissions import Permission

router = APIRouter(tags=["minibar"])

_can_manage = require_permission(Permission.MINIBAR_MANAGE)
_can_consume = require_permission(Permission.MINIBAR_CONSUME)
_can_check = require_permission(Permission.MINIBAR_CHECK)
_can_view = require_permission(Permission.MINIBAR_VIEW)


@router.post(
    "/hotels/{hotel_id}/minibar/items",
    response_model=MinibarItemOut,
    status_code=status.HTTP_201_CREATED,
)
def create_item(
    hotel_id: uuid.UUID,
    payload: MinibarItemCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> MinibarItemOut:
    return service.create_item(db, user, hotel_id, payload)


@router.get("/hotels/{hotel_id}/minibar/items", response_model=MinibarItemListResponse)
def list_items(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> MinibarItemListResponse:
    items = service.list_items(db, user, hotel_id)
    return MinibarItemListResponse(items=items, total=len(items))


@router.patch("/minibar/items/{item_id}", response_model=MinibarItemOut)
def update_item(
    item_id: uuid.UUID,
    payload: MinibarItemUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> MinibarItemOut:
    return service.update_item(db, user, item_id, payload)


@router.post(
    "/guest-stays/{stay_id}/minibar/consumptions",
    response_model=ConsumptionOut,
    status_code=status.HTTP_201_CREATED,
)
def add_consumption(
    stay_id: uuid.UUID,
    payload: ConsumptionCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_consume),
) -> ConsumptionOut:
    return service.add_consumption(db, user, stay_id, payload)


@router.get(
    "/hotels/{hotel_id}/minibar/missing-reports", response_model=MissingReportListResponse
)
def list_missing_reports(
    hotel_id: uuid.UUID,
    db: DbSession,
    status_filter: MissingReportStatus | None = None,
    user: CurrentUser = Depends(_can_view),
) -> MissingReportListResponse:
    """Housekeeping's missing-item reports (pending ones await confirmation)."""
    return service.list_missing_reports(db, user, hotel_id, status_filter)


@router.get("/rooms/{room_id}/minibar", response_model=RoomMinibarResponse)
def get_room_minibar(
    room_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> RoomMinibarResponse:
    """What this room's minibar is stocked with."""
    return service.get_room_minibar(db, user, room_id)


@router.put("/rooms/{room_id}/minibar", response_model=RoomMinibarResponse)
def set_room_minibar(
    room_id: uuid.UUID,
    payload: RoomMinibarSetRequest,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> RoomMinibarResponse:
    """Set one product's quantity in this room (moves stock storeroom↔room)."""
    return service.set_room_minibar_item(db, user, room_id, payload)


@router.post(
    "/rooms/{room_id}/minibar/check",
    response_model=MinibarCheckResponse,
    status_code=status.HTTP_201_CREATED,
)
def check_minibar(
    room_id: uuid.UUID,
    payload: MinibarCheckRequest,
    db: DbSession,
    user: CurrentUser = Depends(_can_check),
) -> MinibarCheckResponse:
    return service.check_minibar(db, user, room_id, payload)


@router.post(
    "/minibar/missing-reports/{report_id}/confirm",
    response_model=MissingConfirmResponse,
)
def confirm_missing(
    report_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_consume),
) -> MissingConfirmResponse:
    return service.confirm_missing(db, user, report_id)
