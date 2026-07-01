"""Report aggregation.

Read-only. Aggregation is done in Python over the hotel's rows so the same code
works on Postgres and SQLite (tests); at scale these would move to SQL/read
models. Access is enforced via `resolve_hotel` (tenant + assignment; cross-tenant
returns 404). Payment amounts count only PAID payments.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date as date_cls
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.billing.enums import GuestPaymentMethod, PaymentStatus
from app.modules.billing.models import Payment
from app.modules.guests.models import GuestStay
from app.modules.hotels.service import resolve_hotel
from app.modules.housekeeping.enums import CleaningTaskStatus
from app.modules.housekeeping.models import CleaningTask
from app.modules.minibar.models import MinibarConsumption, MinibarItem, MinibarStock
from app.modules.reports import schemas as S
from app.modules.rooms.enums import (
    CleaningStatus,
    MinibarStatus,
    OperationalStatus,
)
from app.modules.rooms.models import Room, RoomType
from app.modules.shifts import service as shift_service
from app.modules.shifts.enums import ShiftStatus
from app.modules.shifts.models import ReceptionShift
from app.rbac.permissions import Permission

_ZERO = Decimal("0")


def _norm(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _paid_payments(db: Session, hotel_id: uuid.UUID) -> list[Payment]:
    return list(
        db.execute(
            select(Payment).where(
                Payment.hotel_id == hotel_id, Payment.status == PaymentStatus.PAID
            )
        ).scalars()
    )


def _split(payments: list[Payment]) -> S.PaymentSplit:
    def by(m: GuestPaymentMethod) -> Decimal:
        return sum((Decimal(str(p.amount)) for p in payments if p.method == m), _ZERO)

    cash, card, qpay = by(GuestPaymentMethod.CASH), by(GuestPaymentMethod.CARD), by(GuestPaymentMethod.QPAY)
    return S.PaymentSplit(cash_total=cash, card_total=card, qpay_total=qpay, revenue_total=cash + card + qpay)


# ---- 1-3) daily summary ----
def daily_summary(db: Session, user: CurrentUser, hotel_id: uuid.UUID, target: date_cls) -> S.DailySummary:
    resolve_hotel(db, user, hotel_id)
    stays = list(db.execute(select(GuestStay).where(GuestStay.hotel_id == hotel_id)).scalars())
    check_ins = sum(1 for s in stays if _norm(s.check_in_at) and _norm(s.check_in_at).date() == target)
    check_outs = sum(1 for s in stays if _norm(s.check_out_at) and _norm(s.check_out_at).date() == target)
    day_payments = [p for p in _paid_payments(db, hotel_id) if _norm(p.paid_at) and _norm(p.paid_at).date() == target]
    return S.DailySummary(
        hotel_id=hotel_id, date=target, check_ins=check_ins, check_outs=check_outs,
        payments=_split(day_payments),
    )


# ---- 2-3) revenue over a range ----
def revenue(db: Session, user: CurrentUser, hotel_id: uuid.UUID, start: date_cls, end: date_cls) -> S.RevenueReport:
    resolve_hotel(db, user, hotel_id)
    payments = [
        p for p in _paid_payments(db, hotel_id)
        if _norm(p.paid_at) and start <= _norm(p.paid_at).date() <= end
    ]
    by_day: dict[date_cls, list[Payment]] = defaultdict(list)
    for p in payments:
        by_day[_norm(p.paid_at).date()].append(p)

    days = []
    for d in sorted(by_day):
        sp = _split(by_day[d])
        days.append(S.RevenueDay(
            date=d, cash_total=sp.cash_total, card_total=sp.card_total,
            qpay_total=sp.qpay_total, revenue_total=sp.revenue_total,
        ))
    return S.RevenueReport(hotel_id=hotel_id, start=start, end=end, days=days, totals=_split(payments))


# ---- 5-6) popular rooms ----
def popular_rooms(db: Session, user: CurrentUser, hotel_id: uuid.UUID, limit: int = 10) -> S.PopularRoomsReport:
    resolve_hotel(db, user, hotel_id)
    rooms = list(db.execute(select(Room).where(Room.hotel_id == hotel_id)).scalars())
    room_by_id = {r.id: r for r in rooms}
    types = {t.id: t.name for t in db.execute(select(RoomType).where(RoomType.hotel_id == hotel_id)).scalars()}
    stays = list(db.execute(select(GuestStay).where(GuestStay.hotel_id == hotel_id)).scalars())

    room_counts: dict[uuid.UUID, int] = defaultdict(int)
    type_counts: dict[uuid.UUID, int] = defaultdict(int)
    for s in stays:
        room_counts[s.room_id] += 1
        room = room_by_id.get(s.room_id)
        if room is not None:
            type_counts[room.room_type_id] += 1

    demanded = sorted(
        (S.RoomTypeDemand(room_type_id=tid, name=types.get(tid), stay_count=c) for tid, c in type_counts.items()),
        key=lambda x: x.stay_count, reverse=True,
    )[:limit]
    occupied = sorted(
        (S.RoomOccupancy(room_id=rid, room_number=room_by_id[rid].room_number if rid in room_by_id else "?", stay_count=c)
         for rid, c in room_counts.items()),
        key=lambda x: x.stay_count, reverse=True,
    )[:limit]
    return S.PopularRoomsReport(hotel_id=hotel_id, most_demanded_room_types=demanded, most_occupied_rooms=occupied)


# ---- 7-8) minibar sales + stock movement ----
def minibar_sales(db: Session, user: CurrentUser, hotel_id: uuid.UUID, limit: int = 10) -> S.MinibarSalesReport:
    resolve_hotel(db, user, hotel_id)
    items = list(db.execute(
        select(MinibarItem).where(MinibarItem.hotel_id == hotel_id, MinibarItem.deleted_at.is_(None))
    ).scalars())
    item_names = {i.id: i.name for i in items}
    stock = {s.item_id: s.quantity for s in db.execute(select(MinibarStock).where(MinibarStock.hotel_id == hotel_id)).scalars()}
    cons = list(db.execute(select(MinibarConsumption).where(MinibarConsumption.hotel_id == hotel_id)).scalars())

    qty: dict[uuid.UUID, int] = defaultdict(int)
    amt: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0"))
    for c in cons:
        qty[c.item_id] += c.quantity
        amt[c.item_id] += Decimal(str(c.total_amount))

    top = sorted(
        (S.MinibarProductSales(item_id=iid, name=item_names.get(iid), quantity_sold=q, amount_sold=amt[iid])
         for iid, q in qty.items()),
        key=lambda x: x.quantity_sold, reverse=True,
    )[:limit]
    movement = [
        S.MinibarStockMovement(
            item_id=i.id, name=i.name, current_stock=stock.get(i.id, 0),
            quantity_sold=qty.get(i.id, 0), amount_sold=amt.get(i.id, Decimal("0")),
        )
        for i in items
    ]
    return S.MinibarSalesReport(hotel_id=hotel_id, top_products=top, stock_movement=movement)


# ---- 4) shift close reports ----
def shifts(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> S.ShiftsReport:
    resolve_hotel(db, user, hotel_id)
    # Reception (no shift-approval right) sees only its own shifts.
    own_only = Permission.SHIFT_APPROVE not in user.permissions and Permission.REPORT_VIEW not in user.permissions
    q = select(ReceptionShift).where(ReceptionShift.hotel_id == hotel_id)
    if own_only:
        q = q.where(ReceptionShift.opened_by_user_id == user.id)
    shifts_rows = list(db.execute(q.order_by(ReceptionShift.opened_at.desc())).scalars())

    items = []
    for sh in shifts_rows:
        t = shift_service._totals(db, sh.id)
        items.append(S.ShiftReportItem(
            shift_id=sh.id, opened_by_user_id=sh.opened_by_user_id, status=sh.status.value,
            opened_at=sh.opened_at.isoformat(), closed_at=sh.closed_at.isoformat() if sh.closed_at else None,
            expected_cash_total=sh.expected_cash_total, actual_cash_total=sh.actual_cash_total,
            cash_difference=sh.cash_difference, cash_total=t.cash_total, card_total=t.card_total,
            qpay_total=t.qpay_total, room_charge_total=t.room_charge_total, minibar_total=t.minibar_total,
        ))
    return S.ShiftsReport(hotel_id=hotel_id, scope="own" if own_only else "all", shifts=items)


# ---- 9-10) housekeeping ----
def housekeeping(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> S.HousekeepingReport:
    resolve_hotel(db, user, hotel_id)
    tasks = list(db.execute(select(CleaningTask).where(CleaningTask.hotel_id == hotel_id)).scalars())
    counts = {s: 0 for s in CleaningTaskStatus}
    for t in tasks:
        counts[t.status] += 1
    total_tasks = len(tasks)
    completed = counts[CleaningTaskStatus.COMPLETED]
    task_completion = S.TaskCompletion(
        pending=counts[CleaningTaskStatus.PENDING], in_progress=counts[CleaningTaskStatus.IN_PROGRESS],
        completed=completed, cancelled=counts[CleaningTaskStatus.CANCELLED], total=total_tasks,
        completion_rate=round(completed / total_tasks, 3) if total_tasks else 0.0,
    )

    rooms = list(db.execute(select(Room).where(Room.hotel_id == hotel_id, Room.deleted_at.is_(None))).scalars())
    ready = sum(1 for r in rooms if r.is_ready)
    readiness = S.RoomReadiness(
        total=len(rooms), ready=ready, not_ready=len(rooms) - ready,
        dirty=sum(1 for r in rooms if r.cleaning_status == CleaningStatus.DIRTY),
        cleaning_in_progress=sum(1 for r in rooms if r.cleaning_status == CleaningStatus.CLEANING_IN_PROGRESS),
        maintenance=sum(1 for r in rooms if r.operational_status == OperationalStatus.MAINTENANCE),
        minibar_missing=sum(1 for r in rooms if r.minibar_status == MinibarStatus.MISSING_ITEMS),
    )
    return S.HousekeepingReport(hotel_id=hotel_id, task_completion=task_completion, room_readiness=readiness)
