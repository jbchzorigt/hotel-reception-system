"""Data access for cleaning tasks."""
from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.housekeeping.enums import CleaningTaskStatus
from app.modules.housekeeping.models import CleaningTask


def get_task(db: Session, task_id: uuid.UUID) -> CleaningTask | None:
    return db.get(CleaningTask, task_id)


def list_tasks(
    db: Session, hotel_id: uuid.UUID, statuses: Sequence[CleaningTaskStatus] | None = None
) -> list[CleaningTask]:
    stmt = select(CleaningTask).where(CleaningTask.hotel_id == hotel_id)
    if statuses:
        stmt = stmt.where(CleaningTask.status.in_(list(statuses)))
    stmt = stmt.order_by(CleaningTask.created_at.desc())
    return list(db.execute(stmt).scalars().all())
