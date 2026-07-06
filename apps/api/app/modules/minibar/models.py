"""Minibar: items, stock, consumptions, check logs, and missing reports.

Flow:
- Manager manages the item catalog, prices, and hotel stock.
- Reception records consumptions against a guest stay (each decreases stock and
  is summed into the stay's invoice `minibar_charge`).
- Cleaner checks a room's minibar: marking it full sets the room's minibar_status
  to full; reporting missing items creates PENDING reports and sets the status to
  missing_items — the cleaner never charges an invoice.
- Reception/Manager confirm a missing report, which creates a consumption
  (charging the stay's invoice) and decreases stock.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.minibar.enums import (
    ConsumptionSource,
    MinibarCheckResult,
    MinibarItemStatus,
    MissingReportStatus,
)


class MinibarItem(SoftDeleteModel):
    __tablename__ = "minibar_items"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    status: Mapped[MinibarItemStatus] = enum_column(
        MinibarItemStatus, default=MinibarItemStatus.ACTIVE, nullable=False, length=12
    )

    stock: Mapped["MinibarStock"] = relationship(
        back_populates="item", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )


class RoomMinibarItem(BaseModel):
    """What a specific room's minibar is stocked with.

    The manager picks products from the hotel catalog per room; stocking a room
    moves quantity from the central `MinibarStock` into the room (and back when
    reduced), so the catalog always shows what's left in the storeroom.
    """

    __tablename__ = "room_minibar_items"
    __table_args__ = (UniqueConstraint("room_id", "item_id"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("minibar_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    item: Mapped["MinibarItem"] = relationship()


class MinibarStock(BaseModel):
    __tablename__ = "minibar_stock"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("minibar_items.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    item: Mapped["MinibarItem"] = relationship(back_populates="stock")


class MinibarConsumption(BaseModel):
    __tablename__ = "minibar_consumptions"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    guest_stay_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("guest_stays.id"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("minibar_items.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    source: Mapped[ConsumptionSource] = enum_column(
        ConsumptionSource, default=ConsumptionSource.RECEPTION_DIRECT, nullable=False, length=20
    )
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class MinibarCheckLog(BaseModel):
    __tablename__ = "minibar_check_logs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    result: Mapped[MinibarCheckResult] = enum_column(
        MinibarCheckResult, nullable=False, length=16
    )
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class MinibarMissingReport(BaseModel):
    __tablename__ = "minibar_missing_reports"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The stay to charge on confirm (the room's latest stay at report time).
    guest_stay_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("minibar_items.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[MissingReportStatus] = enum_column(
        MissingReportStatus, default=MissingReportStatus.PENDING, nullable=False, length=12, index=True
    )
    reported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    check_log_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumption_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
