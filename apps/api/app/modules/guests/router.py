"""Guest registration and check-in endpoints (RCSYSTEM).

Permissions: GUEST_REGISTER (RECEPTION) to register; CHECKIN_MANAGE (RECEPTION)
to check in; GUEST_VIEW (RECEPTION, MANAGER, ADMIN, TSA) to view stays. Cleaner
holds none of these; police/platform are out of realm. All responses are masked
and contain no police data.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.guests import service
from app.modules.guests.schemas import (
    CheckOutRequest,
    CitizenLookupResponse,
    CheckOutResponse,
    GuestRegistrationCreate,
    GuestRegistrationOut,
    GuestStayListResponse,
    GuestStayOut,
)
from app.rbac.permissions import Permission

router = APIRouter(tags=["guests"])

_can_register = require_permission(Permission.GUEST_REGISTER)
_can_checkin = require_permission(Permission.CHECKIN_MANAGE)
_can_view = require_permission(Permission.GUEST_VIEW)
_can_checkout = require_permission(Permission.CHECKOUT_MANAGE)


@router.post(
    "/hotels/{hotel_id}/guest-registrations",
    response_model=GuestRegistrationOut,
    status_code=status.HTTP_201_CREATED,
)
def register_guest(
    hotel_id: uuid.UUID,
    payload: GuestRegistrationCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_register),
) -> GuestRegistrationOut:
    return service.register_guest(db, user, hotel_id, payload)


@router.post(
    "/guest-registrations/{registration_id}/check-in",
    response_model=GuestStayOut,
    status_code=status.HTTP_201_CREATED,
)
def check_in(
    registration_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_checkin),
) -> GuestStayOut:
    return service.check_in(db, user, registration_id)


@router.get("/hotels/{hotel_id}/guest-stays", response_model=GuestStayListResponse)
def list_stays(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> GuestStayListResponse:
    stays = service.list_stays(db, user, hotel_id)
    return GuestStayListResponse(items=stays, total=len(stays))


@router.get("/guest-stays/{stay_id}", response_model=GuestStayOut)
def get_stay(
    stay_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> GuestStayOut:
    return service.get_stay(db, user, stay_id)


@router.post("/guest-stays/{stay_id}/check-out", response_model=CheckOutResponse)
def check_out(
    stay_id: uuid.UUID,
    db: DbSession,
    payload: CheckOutRequest | None = None,
    user: CurrentUser = Depends(_can_checkout),
) -> CheckOutResponse:
    return service.check_out(db, user, stay_id, payload)


@router.get("/citizens/lookup", response_model=CitizenLookupResponse)
def citizen_lookup(
    registry_number: str,
    db: DbSession,
    user: CurrentUser = Depends(_can_register),
) -> CitizenLookupResponse:
    """ХУР lookup: resolve a registry number to the citizen's name (audited)."""
    return service.lookup_citizen(db, user, registry_number)
