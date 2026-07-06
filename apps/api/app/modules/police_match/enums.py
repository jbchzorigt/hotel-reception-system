from __future__ import annotations

from app.core.enums import BaseEnum


class PoliceMatchEventStatus(BaseEnum):
    QUEUED = "queued"
    PROCESSED = "processed"
    FAILED = "failed"
