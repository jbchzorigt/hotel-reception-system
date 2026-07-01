"""Report response schemas."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class PaymentSplit(BaseModel):
    cash_total: Decimal
    card_total: Decimal
    qpay_total: Decimal
    revenue_total: Decimal


class DailySummary(BaseModel):
    hotel_id: uuid.UUID
    date: date
    check_ins: int
    check_outs: int
    payments: PaymentSplit


class RevenueDay(BaseModel):
    date: date
    cash_total: Decimal
    card_total: Decimal
    qpay_total: Decimal
    revenue_total: Decimal


class RevenueReport(BaseModel):
    hotel_id: uuid.UUID
    start: date
    end: date
    days: list[RevenueDay]
    totals: PaymentSplit


class RoomTypeDemand(BaseModel):
    room_type_id: uuid.UUID
    name: str | None
    stay_count: int


class RoomOccupancy(BaseModel):
    room_id: uuid.UUID
    room_number: str
    stay_count: int


class PopularRoomsReport(BaseModel):
    hotel_id: uuid.UUID
    most_demanded_room_types: list[RoomTypeDemand]
    most_occupied_rooms: list[RoomOccupancy]


class MinibarProductSales(BaseModel):
    item_id: uuid.UUID
    name: str | None
    quantity_sold: int
    amount_sold: Decimal


class MinibarStockMovement(BaseModel):
    item_id: uuid.UUID
    name: str | None
    current_stock: int
    quantity_sold: int
    amount_sold: Decimal


class MinibarSalesReport(BaseModel):
    hotel_id: uuid.UUID
    top_products: list[MinibarProductSales]
    stock_movement: list[MinibarStockMovement]


class ShiftReportItem(BaseModel):
    shift_id: uuid.UUID
    opened_by_user_id: uuid.UUID | None
    status: str
    opened_at: str
    closed_at: str | None
    expected_cash_total: Decimal
    actual_cash_total: Decimal | None
    cash_difference: Decimal | None
    cash_total: Decimal
    card_total: Decimal
    qpay_total: Decimal
    room_charge_total: Decimal
    minibar_total: Decimal


class ShiftsReport(BaseModel):
    hotel_id: uuid.UUID
    scope: str  # "all" or "own"
    shifts: list[ShiftReportItem]


class TaskCompletion(BaseModel):
    pending: int
    in_progress: int
    completed: int
    cancelled: int
    total: int
    completion_rate: float


class RoomReadiness(BaseModel):
    total: int
    ready: int
    not_ready: int
    dirty: int
    cleaning_in_progress: int
    maintenance: int
    minibar_missing: int


class HousekeepingReport(BaseModel):
    hotel_id: uuid.UUID
    task_completion: TaskCompletion
    room_readiness: RoomReadiness
