"""Minibar schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.modules.minibar.enums import (
    ConsumptionSource,
    MinibarCheckResult,
    MinibarItemStatus,
    MissingReportStatus,
)


class MinibarItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal = Field(ge=0)
    stock_quantity: int = Field(default=0, ge=0)


class MinibarItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal | None = Field(default=None, ge=0)
    status: MinibarItemStatus | None = None
    stock_quantity: int | None = Field(default=None, ge=0)


class MinibarItemOut(BaseModel):
    id: uuid.UUID
    hotel_id: uuid.UUID
    name: str
    description: str | None
    price: Decimal
    status: MinibarItemStatus
    stock_quantity: int
    created_at: datetime


class MinibarItemListResponse(BaseModel):
    items: list[MinibarItemOut]
    total: int


class ConsumptionCreate(BaseModel):
    item_id: uuid.UUID
    quantity: int = Field(default=1, ge=1)


class ConsumptionOut(BaseModel):
    id: uuid.UUID
    guest_stay_id: uuid.UUID
    item_id: uuid.UUID
    quantity: int
    unit_price: Decimal
    total_amount: Decimal
    source: ConsumptionSource
    created_at: datetime


class MissingItemIn(BaseModel):
    item_id: uuid.UUID
    quantity: int = Field(default=1, ge=1)


class MinibarCheckRequest(BaseModel):
    result: MinibarCheckResult
    missing_items: list[MissingItemIn] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=1000)


class MissingReportOut(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    guest_stay_id: uuid.UUID | None
    item_id: uuid.UUID
    quantity: int
    status: MissingReportStatus
    created_at: datetime


class MinibarCheckResponse(BaseModel):
    room_id: uuid.UUID
    minibar_status: str
    check_log_id: uuid.UUID
    missing_reports: list[MissingReportOut]


class MissingConfirmResponse(BaseModel):
    report: MissingReportOut
    consumption: ConsumptionOut
