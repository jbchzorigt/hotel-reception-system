"""Guest schemas. Hotel-facing output is masked and free of police data."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.guests.enums import GuestSource, StayStatus, VerificationStatus


class GuestRegistrationCreate(BaseModel):
    registry_number: str = Field(min_length=1, max_length=128)
    room_id: uuid.UUID
    source: GuestSource
    phone: str | None = Field(default=None, max_length=64)
    first_name: str | None = Field(default=None, max_length=128)
    last_name: str | None = Field(default=None, max_length=128)


class GuestOut(BaseModel):
    """Masked, hotel-safe guest view. Never carries the raw registry or a hash."""

    id: uuid.UUID
    registry_masked: str
    first_name: str | None
    last_name: str | None
    phone: str | None


class GuestRegistrationOut(BaseModel):
    id: uuid.UUID
    hotel_id: uuid.UUID
    room_id: uuid.UUID
    guest_id: uuid.UUID
    registered_by_user_id: uuid.UUID | None
    source: GuestSource
    verification_status: VerificationStatus
    created_at: datetime
    guest: GuestOut


class GuestStayOut(BaseModel):
    id: uuid.UUID
    hotel_id: uuid.UUID
    room_id: uuid.UUID
    guest_id: uuid.UUID
    registration_id: uuid.UUID | None
    check_in_at: datetime
    check_out_at: datetime | None
    status: StayStatus
    shift_id: uuid.UUID | None
    created_at: datetime
    guest: GuestOut


class GuestStayListResponse(BaseModel):
    items: list[GuestStayOut]
    total: int


# ---- check-out ----
from decimal import Decimal  # noqa: E402
from app.core.limits import MAX_MONEY_AMOUNT  # noqa: E402
from app.modules.billing.enums import GuestPaymentMethod, InvoicePaymentStatus  # noqa: E402
from app.modules.housekeeping.enums import (  # noqa: E402
    CleaningTaskSource,
    CleaningTaskStatus,
)


class CheckOutPayment(BaseModel):
    method: GuestPaymentMethod
    amount: Decimal = Field(ge=0, le=MAX_MONEY_AMOUNT)


class CheckOutRequest(BaseModel):
    payment: CheckOutPayment | None = None


class InvoiceOut(BaseModel):
    id: uuid.UUID
    guest_stay_id: uuid.UUID
    nights: int
    room_charge: Decimal
    minibar_charge: Decimal
    other_charge: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    payment_status: InvoicePaymentStatus


class CleaningTaskOut(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    stay_id: uuid.UUID | None
    status: CleaningTaskStatus
    source: CleaningTaskSource
    created_at: datetime


class CheckOutResponse(BaseModel):
    stay: GuestStayOut
    invoice: InvoiceOut
    housekeeping_task: CleaningTaskOut


class CitizenLookupResponse(BaseModel):
    """ХУР lookup result. Names come from the state registry when found;
    reception falls back to manual entry otherwise."""

    found: bool
    registry_number: str
    last_name: str | None = None
    first_name: str | None = None
