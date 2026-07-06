"""Housekeeping (cleaning task) schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.housekeeping.enums import CleaningTaskSource, CleaningTaskStatus


class CleaningTaskOut(BaseModel):
    id: uuid.UUID
    hotel_id: uuid.UUID
    room_id: uuid.UUID
    room_number: str | None
    stay_id: uuid.UUID | None
    status: CleaningTaskStatus
    source: CleaningTaskSource
    assigned_to_user_id: uuid.UUID | None
    notes: str | None
    completed_at: datetime | None
    created_at: datetime


class CleaningTaskListResponse(BaseModel):
    items: list[CleaningTaskOut]
    total: int


class CleaningTaskComplete(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
