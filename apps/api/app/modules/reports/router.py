"""Admin/manager report endpoints (read-only).

- Financial reports (daily-summary, revenue) -> REPORT_VIEW (ADMIN, TSA).
- Operational reports (popular-rooms, minibar-sales, housekeeping)
  -> REPORT_OPERATIONAL (MANAGER, ADMIN, TSA).
- Shifts report -> SHIFT_VIEW; Reception sees only its own shifts, others see all.
Cleaner has no report access; police/platform are out of realm; cross-tenant -> 404.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.reports import schemas as S
from app.modules.reports import service
from app.rbac.permissions import Permission

router = APIRouter(prefix="/hotels/{hotel_id}/reports", tags=["reports"])

_financial = require_permission(Permission.REPORT_VIEW)
_operational = require_permission(Permission.REPORT_OPERATIONAL)
_shift_view = require_permission(Permission.SHIFT_VIEW)


@router.get("/daily-summary", response_model=S.DailySummary)
def daily_summary(
    hotel_id: uuid.UUID,
    db: DbSession,
    date_: date | None = Query(default=None, alias="date"),
    user: CurrentUser = Depends(_financial),
) -> S.DailySummary:
    return service.daily_summary(db, user, hotel_id, date_ or date.today())


@router.get("/revenue", response_model=S.RevenueReport)
def revenue(
    hotel_id: uuid.UUID,
    db: DbSession,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    user: CurrentUser = Depends(_financial),
) -> S.RevenueReport:
    end_d = end or date.today()
    start_d = start or (end_d - timedelta(days=6))
    return service.revenue(db, user, hotel_id, start_d, end_d)


@router.get("/popular-rooms", response_model=S.PopularRoomsReport)
def popular_rooms(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_operational),
) -> S.PopularRoomsReport:
    return service.popular_rooms(db, user, hotel_id)


@router.get("/minibar-sales", response_model=S.MinibarSalesReport)
def minibar_sales(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_operational),
) -> S.MinibarSalesReport:
    return service.minibar_sales(db, user, hotel_id)


@router.get("/shifts", response_model=S.ShiftsReport)
def shifts(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_shift_view),
) -> S.ShiftsReport:
    return service.shifts(db, user, hotel_id)


@router.get("/housekeeping", response_model=S.HousekeepingReport)
def housekeeping(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_operational),
) -> S.HousekeepingReport:
    return service.housekeeping(db, user, hotel_id)
