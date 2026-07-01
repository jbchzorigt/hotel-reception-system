"""Transactional outbox for police matching.

Guest registration writes a QUEUED event here *in the same transaction* as the
registration (transactional outbox), so an event is guaranteed exactly when a
guest is registered. An out-of-band async worker (the isolated police portal /
deployment) consumes these by `registry_hash` and performs matching against the
police watchlist.

Isolation invariant: this table carries only the matching *inputs*
(`registry_hash` + references) and a processing status. It never stores or
exposes a match *result*, wanted/criminal status, risk level, or police notes.
The hotel-facing API never reads this table.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel
from app.models.enums import enum_column
from app.modules.police_match.enums import PoliceMatchEventStatus


class PoliceMatchEvent(BaseModel):
    __tablename__ = "police_match_events"

    registry_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    guest_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    status: Mapped[PoliceMatchEventStatus] = enum_column(
        PoliceMatchEventStatus,
        default=PoliceMatchEventStatus.QUEUED,
        nullable=False,
        length=16,
        index=True,
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
