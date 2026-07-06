"""Cleaning task. Created automatically at check-out; the full housekeeping
module (assignment, status transitions writing last_cleaned_at/by, minibar
inspection) builds on this model."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel
from app.models.enums import enum_column
from app.modules.housekeeping.enums import CleaningTaskSource, CleaningTaskStatus


class CleaningTask(BaseModel):
    __tablename__ = "cleaning_tasks"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stay_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("guest_stays.id"), nullable=True
    )
    status: Mapped[CleaningTaskStatus] = enum_column(
        CleaningTaskStatus, default=CleaningTaskStatus.PENDING, nullable=False, length=16
    )
    source: Mapped[CleaningTaskSource] = enum_column(
        CleaningTaskSource, nullable=False, length=16
    )
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
