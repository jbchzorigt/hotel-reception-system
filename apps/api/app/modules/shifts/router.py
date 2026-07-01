"""Reception shift endpoints.

SHIFT_MANAGE (RECEPTION) opens/closes/hands over own shift; SHIFT_APPROVE
(MANAGER, ADMIN, TSA) approves/disputes; SHIFT_VIEW lists. Cleaner has none;
police/platform are out of realm.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.shifts import service
from app.modules.shifts.schemas import (
    ShiftApproveRequest,
    ShiftCloseRequest,
    ShiftHandoverRequest,
    ShiftListResponse,
    ShiftOut,
)
from app.rbac.permissions import Permission

router = APIRouter(tags=["shifts"])

_can_manage = require_permission(Permission.SHIFT_MANAGE)
_can_approve = require_permission(Permission.SHIFT_APPROVE)
_can_view = require_permission(Permission.SHIFT_VIEW)


@router.post(
    "/hotels/{hotel_id}/shifts/open",
    response_model=ShiftOut,
    status_code=status.HTTP_201_CREATED,
)
def open_shift(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> ShiftOut:
    return service.open_shift(db, user, hotel_id)


@router.post("/shifts/{shift_id}/close", response_model=ShiftOut)
def close_shift(
    shift_id: uuid.UUID,
    payload: ShiftCloseRequest,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> ShiftOut:
    return service.close_shift(db, user, shift_id, payload)


@router.post("/shifts/{shift_id}/handover", response_model=ShiftOut)
def handover_shift(
    shift_id: uuid.UUID,
    payload: ShiftHandoverRequest,
    db: DbSession,
    user: CurrentUser = Depends(_can_manage),
) -> ShiftOut:
    return service.handover_shift(db, user, shift_id, payload)


@router.post("/shifts/{shift_id}/approve", response_model=ShiftOut)
def approve_shift(
    shift_id: uuid.UUID,
    db: DbSession,
    payload: ShiftApproveRequest | None = None,
    user: CurrentUser = Depends(_can_approve),
) -> ShiftOut:
    return service.approve_shift(db, user, shift_id, payload or ShiftApproveRequest())


@router.get("/hotels/{hotel_id}/shifts", response_model=ShiftListResponse)
def list_shifts(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> ShiftListResponse:
    shifts = service.list_shifts(db, user, hotel_id)
    return ShiftListResponse(items=shifts, total=len(shifts))
