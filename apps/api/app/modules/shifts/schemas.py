"""Reception shift schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.modules.shifts.enums import ShiftStatus


class ShiftCloseRequest(BaseModel):
    actual_cash_total: Decimal = Field(ge=0)
    notes: str | None = Field(default=None, max_length=2000)


class ShiftHandoverRequest(BaseModel):
    handover_to_user_id: uuid.UUID
    note: str | None = Field(default=None, max_length=2000)


class ShiftApproveRequest(BaseModel):
    dispute: bool = False
    note: str | None = Field(default=None, max_length=2000)


class ShiftTotals(BaseModel):
    cash_total: Decimal
    card_total: Decimal
    qpay_total: Decimal
    room_charge_total: Decimal
    minibar_total: Decimal


class ShiftOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    hotel_id: uuid.UUID
    opened_by_user_id: uuid.UUID | None
    closed_by_user_id: uuid.UUID | None
    handover_to_user_id: uuid.UUID | None
    status: ShiftStatus
    opened_at: datetime
    closed_at: datetime | None
    expected_cash_total: Decimal
    actual_cash_total: Decimal | None
    cash_difference: Decimal | None
    notes: str | None
    totals: ShiftTotals


class ShiftListResponse(BaseModel):
    items: list[ShiftOut]
    total: int
