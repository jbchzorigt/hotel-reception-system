"""Data access for minibar."""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.guests.models import GuestStay
from app.modules.minibar.enums import MissingReportStatus
from app.modules.minibar.models import (
    MinibarConsumption,
    MinibarItem,
    MinibarMissingReport,
    MinibarStock,
)


def get_item(db: Session, item_id: uuid.UUID) -> MinibarItem | None:
    stmt = (
        select(MinibarItem)
        .where(MinibarItem.id == item_id, MinibarItem.deleted_at.is_(None))
        .options(selectinload(MinibarItem.stock))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_items(db: Session, hotel_id: uuid.UUID) -> list[MinibarItem]:
    stmt = (
        select(MinibarItem)
        .where(MinibarItem.hotel_id == hotel_id, MinibarItem.deleted_at.is_(None))
        .options(selectinload(MinibarItem.stock))
        .order_by(MinibarItem.name)
    )
    return list(db.execute(stmt).scalars().all())


def get_stock(db: Session, item_id: uuid.UUID) -> MinibarStock | None:
    stmt = select(MinibarStock).where(MinibarStock.item_id == item_id)
    return db.execute(stmt).scalar_one_or_none()


def sum_consumptions_for_stay(db: Session, guest_stay_id: uuid.UUID) -> Decimal:
    rows = db.execute(
        select(MinibarConsumption.total_amount).where(
            MinibarConsumption.guest_stay_id == guest_stay_id
        )
    ).scalars()
    return sum((Decimal(str(v)) for v in rows), Decimal("0"))


def get_missing_report(db: Session, report_id: uuid.UUID) -> MinibarMissingReport | None:
    return db.get(MinibarMissingReport, report_id)


def latest_stay_id_for_room(db: Session, room_id: uuid.UUID) -> uuid.UUID | None:
    stmt = (
        select(GuestStay.id)
        .where(GuestStay.room_id == room_id)
        .order_by(GuestStay.check_in_at.desc())
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none()


def list_missing_reports(
    db: Session, hotel_id: uuid.UUID, status: MissingReportStatus | None = None
) -> list[MinibarMissingReport]:
    stmt = select(MinibarMissingReport).where(MinibarMissingReport.hotel_id == hotel_id)
    if status is not None:
        stmt = stmt.where(MinibarMissingReport.status == status)
    stmt = stmt.order_by(MinibarMissingReport.created_at.desc())
    return list(db.execute(stmt).scalars().all())
