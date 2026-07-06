"""Cleaning task business logic: list the housekeeping queue, and let a cleaner
start and complete a task. Completing a task flips the room back to CLEAN; the
room becomes "ready" once its minibar is checked full (a separate cleaner action).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.audit import service as audit_service
from app.modules.hotels.service import resolve_hotel
from app.modules.housekeeping import repository as repo
from app.modules.housekeeping.enums import CleaningTaskStatus
from app.modules.housekeeping.models import CleaningTask
from app.modules.housekeeping.schemas import (
    CleaningTaskComplete,
    CleaningTaskListResponse,
    CleaningTaskOut,
)
from app.modules.rooms.enums import CleaningStatus
from app.modules.rooms.repository import get_room, list_rooms


def _out(task: CleaningTask, room_number: str | None) -> CleaningTaskOut:
    return CleaningTaskOut(
        id=task.id,
        hotel_id=task.hotel_id,
        room_id=task.room_id,
        room_number=room_number,
        stay_id=task.stay_id,
        status=task.status,
        source=task.source,
        assigned_to_user_id=task.assigned_to_user_id,
        notes=task.notes,
        completed_at=task.completed_at,
        created_at=task.created_at,
    )


def _resolve(db: Session, user: CurrentUser, task_id: uuid.UUID) -> CleaningTask:
    task = repo.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    resolve_hotel(db, user, task.hotel_id)  # access + cross-tenant -> 404
    return task


def list_tasks(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> CleaningTaskListResponse:
    resolve_hotel(db, user, hotel_id)
    tasks = repo.list_tasks(db, hotel_id)
    numbers = {r.id: r.room_number for r in list_rooms(db, hotel_id)}
    items = [_out(t, numbers.get(t.room_id)) for t in tasks]
    return CleaningTaskListResponse(items=items, total=len(items))


def get_task(db: Session, user: CurrentUser, task_id: uuid.UUID) -> CleaningTaskOut:
    task = _resolve(db, user, task_id)
    room = get_room(db, task.room_id)
    return _out(task, room.room_number if room else None)


def start_task(db: Session, user: CurrentUser, task_id: uuid.UUID) -> CleaningTaskOut:
    task = _resolve(db, user, task_id)
    if task.status not in (CleaningTaskStatus.PENDING, CleaningTaskStatus.IN_PROGRESS):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Task is not open"
        )

    task.status = CleaningTaskStatus.IN_PROGRESS
    task.assigned_to_user_id = user.id
    room = get_room(db, task.room_id)
    if room is not None:
        room.cleaning_status = CleaningStatus.CLEANING_IN_PROGRESS

    audit_service.record(
        db, action="cleaning.start", actor_user_id=user.id,
        tenant_id=task.tenant_id, hotel_id=task.hotel_id,
        entity_type="cleaning_task", entity_id=task.id,
        context={"room_id": str(task.room_id)},
    )
    db.commit()
    db.refresh(task)
    return _out(task, room.room_number if room else None)


def complete_task(
    db: Session, user: CurrentUser, task_id: uuid.UUID, payload: CleaningTaskComplete
) -> CleaningTaskOut:
    task = _resolve(db, user, task_id)
    if task.status == CleaningTaskStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Task already completed"
        )
    if task.status == CleaningTaskStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Task was cancelled"
        )

    task.status = CleaningTaskStatus.COMPLETED
    task.completed_at = datetime.now(timezone.utc)
    if payload.notes:
        task.notes = payload.notes
    if task.assigned_to_user_id is None:
        task.assigned_to_user_id = user.id

    room = get_room(db, task.room_id)
    if room is not None:
        room.cleaning_status = CleaningStatus.CLEAN  # ready once minibar is checked full

    audit_service.record(
        db, action="cleaning.complete", actor_user_id=user.id,
        tenant_id=task.tenant_id, hotel_id=task.hotel_id,
        entity_type="cleaning_task", entity_id=task.id,
        context={"room_id": str(task.room_id)},
    )
    db.commit()
    db.refresh(task)
    return _out(task, room.room_number if room else None)
