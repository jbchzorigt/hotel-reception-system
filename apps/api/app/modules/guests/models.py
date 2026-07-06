"""Guest, registration, and stay models.

Sensitive PII is stored encrypted; the raw registry number is never persisted in
plain text. `registry_hash` (HMAC-SHA256 of the normalized number) is the
matching key; `registry_masked` is the only registry form hotel users may see.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.guests.enums import GuestSource, StayStatus, VerificationStatus


class Guest(SoftDeleteModel):
    __tablename__ = "guests"
    # A returning guest within the same tenant reuses one row (dedupe by hash).
    __table_args__ = (UniqueConstraint("tenant_id", "registry_hash"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    registry_number_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    registry_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    registry_masked: Mapped[str] = mapped_column(String(64), nullable=False)
    phone_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    first_name_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    last_name_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)


class GuestRegistration(BaseModel):
    __tablename__ = "guest_registrations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id"), nullable=False, index=True
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("guests.id"), nullable=False, index=True
    )
    registered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[GuestSource] = enum_column(GuestSource, nullable=False, length=16)
    verification_status: Mapped[VerificationStatus] = enum_column(
        VerificationStatus,
        default=VerificationStatus.UNVERIFIED,
        nullable=False,
        length=16,
    )

    guest: Mapped["Guest"] = relationship()


class GuestStay(BaseModel):
    __tablename__ = "guest_stays"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id"), nullable=False, index=True
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("guests.id"), nullable=False, index=True
    )
    registration_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("guest_registrations.id"), nullable=True
    )
    check_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    check_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[StayStatus] = enum_column(
        StayStatus, default=StayStatus.CHECKED_IN, nullable=False, length=16
    )
    # Linked to the open reception shift once the shifts module exists.
    shift_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    guest: Mapped["Guest"] = relationship()
