from __future__ import annotations

from app.core.enums import BaseEnum


class CleaningTaskStatus(BaseEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CleaningTaskSource(BaseEnum):
    CHECKOUT = "checkout"
    MANUAL = "manual"
    INSPECTION = "inspection"
