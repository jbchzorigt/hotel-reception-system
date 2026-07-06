"""Police-realm data: watchlist entries and match alerts.

Isolation invariants:
- These tables live behind the police realm guard. No hotel-facing code imports
  or reads them (the reverse of the outbox invariant in police_match).
- The watchlist stores the registry number the police entered themselves —
  HMAC-hashed for matching, masked for display, Fernet-encrypted for the
  audited detail view. Never plaintext.
- An alert references the match event / guest / hotel by id only; guest PII is
  decrypted on demand in the service layer for the audited detail endpoint.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel
from app.models.enums import enum_column
from app.modules.police.enums import AlertStatus, WatchlistStatus


class PoliceWatchlistEntry(BaseModel):
    __tablename__ = "police_watchlist_entries"

    registry_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    registry_masked: Mapped[str] = mapped_column(String(64), nullable=False)
    registry_number_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    # Every watchlist addition requires a reason (docs/permissions.md) and is audited.
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[WatchlistStatus] = enum_column(
        WatchlistStatus, default=WatchlistStatus.ACTIVE, nullable=False, length=16, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PoliceAlert(BaseModel):
    __tablename__ = "police_alerts"

    watchlist_entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("police_watchlist_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    match_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("police_match_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    registry_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    guest_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    status: Mapped[AlertStatus] = enum_column(
        AlertStatus, default=AlertStatus.OPEN, nullable=False, length=16, index=True
    )
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_note: Mapped[str | None] = mapped_column(String(2000), nullable=True)
