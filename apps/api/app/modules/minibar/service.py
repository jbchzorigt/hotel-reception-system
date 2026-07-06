"""Minibar business logic.

Charges always flow through a MinibarConsumption, which decreases stock and
re-syncs the stay's invoice minibar charge. Cleaners can only check and report;
they never create consumptions (no MINIBAR_CONSUME permission).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.audit import service as audit_service
from app.modules.billing import service as billing_service
from app.modules.guests.repository import get_stay as get_guest_stay
from app.modules.hotels.service import resolve_hotel
from app.modules.minibar import repository as repo
from app.modules.minibar.enums import (
    ConsumptionSource,
    MinibarCheckResult,
    MinibarItemStatus,
    MissingReportStatus,
)
from app.modules.minibar.models import (
    MinibarCheckLog,
    MinibarConsumption,
    MinibarItem,
    MinibarMissingReport,
    MinibarStock,
)
from app.modules.minibar.schemas import (
    ConsumptionCreate,
    ConsumptionOut,
    MinibarCheckRequest,
    MinibarCheckResponse,
    MinibarItemCreate,
    MinibarItemOut,
    MinibarItemUpdate,
    MissingConfirmResponse,
    MissingReportOut,
)
from app.modules.rooms.enums import MinibarStatus as RoomMinibarStatus
from app.modules.rooms.repository import get_room


# ---- serialization ----
def _item_out(item: MinibarItem) -> MinibarItemOut:
    return MinibarItemOut(
        id=item.id, hotel_id=item.hotel_id, name=item.name, description=item.description,
        price=item.price, status=item.status,
        stock_quantity=item.stock.quantity if item.stock else 0,
        created_at=item.created_at,
    )


def _consumption_out(c: MinibarConsumption) -> ConsumptionOut:
    return ConsumptionOut(
        id=c.id, guest_stay_id=c.guest_stay_id, item_id=c.item_id, quantity=c.quantity,
        unit_price=c.unit_price, total_amount=c.total_amount, source=c.source,
        created_at=c.created_at,
    )


def _report_out(db: Session, r: MinibarMissingReport) -> MissingReportOut:
    item = repo.get_item(db, r.item_id)
    room = get_room(db, r.room_id)
    return MissingReportOut(
        id=r.id, room_id=r.room_id,
        room_number=room.room_number if room else None,
        guest_stay_id=r.guest_stay_id, item_id=r.item_id,
        item_name=item.name if item else None,
        unit_price=Decimal(str(item.price)) if item else None,
        quantity=r.quantity, status=r.status, created_at=r.created_at,
    )


# ---- helpers ----
def _item_in_hotel(db: Session, hotel_id: uuid.UUID, item_id: uuid.UUID) -> MinibarItem:
    item = repo.get_item(db, item_id)
    if item is None or item.hotel_id != hotel_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Item is not in this hotel")
    return item


def _decrease_stock(db: Session, item_id: uuid.UUID, qty: int) -> None:
    stock = repo.get_stock(db, item_id)
    if stock is not None:
        stock.quantity = max(0, stock.quantity - qty)


def _consume_from_room(db: Session, room_id: uuid.UUID, item_id: uuid.UUID, qty: int) -> None:
    """Consumed items come out of the room's minibar when it is tracked there;
    otherwise fall back to the central storeroom (legacy hotels without
    per-room setup)."""
    from sqlalchemy import select

    from app.modules.minibar.models import RoomMinibarItem

    row = db.execute(
        select(RoomMinibarItem).where(
            RoomMinibarItem.room_id == room_id, RoomMinibarItem.item_id == item_id
        )
    ).scalar_one_or_none()
    if row is not None:
        row.quantity = max(0, row.quantity - qty)
    else:
        _decrease_stock(db, item_id, qty)


def _charge_consumption(
    db: Session, *, stay, item: MinibarItem, quantity: int, source: ConsumptionSource,
    user: CurrentUser,
) -> MinibarConsumption:
    """Create a consumption, decrease stock, and re-sync the stay's invoice."""
    unit_price = Decimal(str(item.price))
    total = unit_price * quantity
    consumption = MinibarConsumption(
        tenant_id=stay.tenant_id, hotel_id=stay.hotel_id, guest_stay_id=stay.id,
        item_id=item.id, quantity=quantity, unit_price=unit_price, total_amount=total,
        source=source, recorded_by_user_id=user.id,
    )
    db.add(consumption)
    _consume_from_room(db, stay.room_id, item.id, quantity)
    db.flush()
    new_total = repo.sum_consumptions_for_stay(db, stay.id)
    billing_service.set_invoice_minibar(db, stay.id, new_total)  # no-op pre-checkout
    return consumption


# ---- item management (manager) ----
def create_item(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: MinibarItemCreate
) -> MinibarItemOut:
    resolve_hotel(db, user, hotel_id)
    item = MinibarItem(
        tenant_id=user.tenant_id, hotel_id=hotel_id, name=payload.name,
        description=payload.description, price=payload.price,
        status=MinibarItemStatus.ACTIVE,
    )
    item.stock = MinibarStock(
        tenant_id=user.tenant_id, hotel_id=hotel_id, quantity=payload.stock_quantity
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _item_out(item)


def list_items(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[MinibarItemOut]:
    resolve_hotel(db, user, hotel_id)
    return [_item_out(i) for i in repo.list_items(db, hotel_id)]


def update_item(
    db: Session, user: CurrentUser, item_id: uuid.UUID, payload: MinibarItemUpdate
) -> MinibarItemOut:
    item = repo.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    resolve_hotel(db, user, item.hotel_id)

    before = {"price": float(item.price), "stock": item.stock.quantity if item.stock else 0}
    data = payload.model_dump(exclude_unset=True)
    stock_qty = data.pop("stock_quantity", None)
    for field, value in data.items():
        setattr(item, field, value)
    if stock_qty is not None and item.stock is not None:
        item.stock.quantity = stock_qty

    # Price/stock changes are corrections — always audited.
    if "price" in data or stock_qty is not None:
        audit_service.record(
            db, action="minibar.item_update", actor_user_id=user.id,
            tenant_id=item.tenant_id, hotel_id=item.hotel_id,
            entity_type="minibar_item", entity_id=item.id,
            context={"before": before,
                     "after": {"price": float(item.price),
                               "stock": item.stock.quantity if item.stock else 0}},
        )
    db.commit()
    db.refresh(item)
    return _item_out(item)


# ---- reception: add consumption ----
def add_consumption(
    db: Session, user: CurrentUser, guest_stay_id: uuid.UUID, payload: ConsumptionCreate
) -> ConsumptionOut:
    stay = get_guest_stay(db, guest_stay_id)
    if stay is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stay not found")
    resolve_hotel(db, user, stay.hotel_id)
    item = _item_in_hotel(db, stay.hotel_id, payload.item_id)

    consumption = _charge_consumption(
        db, stay=stay, item=item, quantity=payload.quantity,
        source=ConsumptionSource.RECEPTION_DIRECT, user=user,
    )
    audit_service.record(
        db, action="minibar.consumption", actor_user_id=user.id,
        tenant_id=stay.tenant_id, hotel_id=stay.hotel_id,
        entity_type="guest_stay", entity_id=stay.id,
        context={"item_id": str(item.id), "quantity": payload.quantity,
                 "total_amount": float(consumption.total_amount)},
    )
    db.commit()
    db.refresh(consumption)
    return _consumption_out(consumption)


# ---- cleaner: check minibar ----
def check_minibar(
    db: Session, user: CurrentUser, room_id: uuid.UUID, payload: MinibarCheckRequest
) -> MinibarCheckResponse:
    room = get_room(db, room_id)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    resolve_hotel(db, user, room.hotel_id)

    log = MinibarCheckLog(
        tenant_id=user.tenant_id, hotel_id=room.hotel_id,
        room_id=room.id, checked_by_user_id=user.id, result=payload.result,
        notes=payload.notes,
    )
    db.add(log)
    db.flush()

    reports: list[MinibarMissingReport] = []
    if payload.result == MinibarCheckResult.FULL:
        room.minibar_status = RoomMinibarStatus.FULL
    else:
        room.minibar_status = RoomMinibarStatus.MISSING_ITEMS
        stay_id = repo.latest_stay_id_for_room(db, room.id)
        for missing in payload.missing_items:
            # Validate the item belongs to this hotel.
            _item_in_hotel(db, room.hotel_id, missing.item_id)
            report = MinibarMissingReport(
                tenant_id=user.tenant_id, hotel_id=room.hotel_id, room_id=room.id,
                guest_stay_id=stay_id, item_id=missing.item_id, quantity=missing.quantity,
                status=MissingReportStatus.PENDING, reported_by_user_id=user.id,
                check_log_id=log.id,
            )
            db.add(report)
            reports.append(report)

    db.commit()
    for r in reports:
        db.refresh(r)
    return MinibarCheckResponse(
        room_id=room.id, minibar_status=room.minibar_status.value, check_log_id=log.id,
        missing_reports=[_report_out(db, r) for r in reports],
    )


# ---- reception/manager: confirm missing report (adds charge) ----
def confirm_missing(
    db: Session, user: CurrentUser, report_id: uuid.UUID
) -> MissingConfirmResponse:
    report = repo.get_missing_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    resolve_hotel(db, user, report.hotel_id)

    if report.status != MissingReportStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Report already resolved")
    if report.guest_stay_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No stay to charge for this report"
        )

    stay = get_guest_stay(db, report.guest_stay_id)
    if stay is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Stay not found")
    item = _item_in_hotel(db, report.hotel_id, report.item_id)

    consumption = _charge_consumption(
        db, stay=stay, item=item, quantity=report.quantity,
        source=ConsumptionSource.MISSING_CONFIRMED, user=user,
    )
    report.status = MissingReportStatus.CONFIRMED
    report.confirmed_by_user_id = user.id
    report.confirmed_at = datetime.now(timezone.utc)
    report.consumption_id = consumption.id

    audit_service.record(
        db, action="minibar.missing_confirm", actor_user_id=user.id,
        tenant_id=report.tenant_id, hotel_id=report.hotel_id,
        entity_type="minibar_missing_report", entity_id=report.id,
        context={"item_id": str(item.id), "quantity": report.quantity,
                 "guest_stay_id": str(report.guest_stay_id),
                 "total_amount": float(consumption.total_amount)},
    )
    db.commit()
    db.refresh(report)
    db.refresh(consumption)
    return MissingConfirmResponse(report=_report_out(db, report), consumption=_consumption_out(consumption))


# ---- per-room minibar setup (manager) ----
def _room_or_404(db: Session, user: CurrentUser, room_id: uuid.UUID):
    room = get_room(db, room_id)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    resolve_hotel(db, user, room.hotel_id)  # access + cross-tenant -> 404
    return room


def get_room_minibar(db: Session, user: CurrentUser, room_id: uuid.UUID) -> "RoomMinibarResponse":
    from sqlalchemy import select

    from app.modules.minibar.models import RoomMinibarItem
    from app.modules.minibar.schemas import RoomMinibarItemOut, RoomMinibarResponse

    room = _room_or_404(db, user, room_id)
    rows = list(
        db.execute(
            select(RoomMinibarItem).where(RoomMinibarItem.room_id == room.id)
        ).scalars()
    )
    items = []
    for row in rows:
        item = repo.get_item(db, row.item_id)
        if item is not None and row.quantity > 0:
            items.append(
                RoomMinibarItemOut(
                    item_id=item.id, name=item.name,
                    price=Decimal(str(item.price)), quantity=row.quantity,
                )
            )
    items.sort(key=lambda i: i.name)
    return RoomMinibarResponse(room_id=room.id, items=items, total=len(items))


def set_room_minibar_item(
    db: Session, user: CurrentUser, room_id: uuid.UUID, payload: "RoomMinibarSetRequest"
) -> "RoomMinibarResponse":
    """Set how many of one product this room's minibar holds.

    Quantity moves between the hotel storeroom and the room: increasing pulls
    from `MinibarStock` (400 if not enough left), decreasing returns to it,
    zero removes the product from the room."""
    from sqlalchemy import select

    from app.modules.minibar.models import RoomMinibarItem

    room = _room_or_404(db, user, room_id)
    item = _item_in_hotel(db, room.hotel_id, payload.item_id)

    row = db.execute(
        select(RoomMinibarItem).where(
            RoomMinibarItem.room_id == room.id, RoomMinibarItem.item_id == item.id
        )
    ).scalar_one_or_none()
    current = row.quantity if row else 0
    delta = payload.quantity - current

    stock = repo.get_stock(db, item.id)
    available = stock.quantity if stock else 0
    if delta > 0 and available < delta:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Not enough stock: {available} left in the storeroom",
        )
    if stock is not None:
        stock.quantity -= delta  # negative delta returns to the storeroom

    if payload.quantity == 0:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(
            RoomMinibarItem(
                tenant_id=user.tenant_id,
                hotel_id=room.hotel_id,
                room_id=room.id,
                item_id=item.id,
                quantity=payload.quantity,
            )
        )
    else:
        row.quantity = payload.quantity

    # Stock movements between storeroom and rooms are audited.
    audit_service.record(
        db, action="minibar.room_setup", actor_user_id=user.id,
        tenant_id=user.tenant_id, hotel_id=room.hotel_id,
        entity_type="room", entity_id=room.id,
        context={"item": item.name, "before": current, "after": payload.quantity},
    )
    db.commit()
    return get_room_minibar(db, user, room_id)


def list_missing_reports(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, status_filter: MissingReportStatus | None
) -> "MissingReportListResponse":
    from app.modules.minibar.schemas import MissingReportListResponse

    resolve_hotel(db, user, hotel_id)
    reports = repo.list_missing_reports(db, hotel_id, status_filter)
    items = [_report_out(db, r) for r in reports]
    return MissingReportListResponse(items=items, total=len(items))
