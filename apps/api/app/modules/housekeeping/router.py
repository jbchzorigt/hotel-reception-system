"""Housekeeping (cleaning task) endpoints.

- List the housekeeping queue -> ROOM_READ (cleaner, reception, manager, admin, tsa).
- Start / complete a task -> CLEANING_PERFORM (cleaner). Managers assign; cleaners
  perform. Both are tenant-scoped via resolve_hotel (cross-tenant -> 404).
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.housekeeping import service
from app.modules.housekeeping.schemas import (
    CleaningTaskComplete,
    CleaningTaskListResponse,
    CleaningTaskOut,
)
from app.rbac.permissions import Permission

router = APIRouter(tags=["housekeeping"])

_can_view = require_permission(Permission.ROOM_READ)
_can_perform = require_permission(Permission.CLEANING_PERFORM)


@router.get("/hotels/{hotel_id}/cleaning-tasks", response_model=CleaningTaskListResponse)
def list_cleaning_tasks(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> CleaningTaskListResponse:
    return service.list_tasks(db, user, hotel_id)


@router.get("/cleaning-tasks/{task_id}", response_model=CleaningTaskOut)
def get_cleaning_task(
    task_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> CleaningTaskOut:
    return service.get_task(db, user, task_id)


@router.post("/cleaning-tasks/{task_id}/start", response_model=CleaningTaskOut)
def start_cleaning_task(
    task_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_perform),
) -> CleaningTaskOut:
    return service.start_task(db, user, task_id)


@router.post("/cleaning-tasks/{task_id}/complete", response_model=CleaningTaskOut)
def complete_cleaning_task(
    task_id: uuid.UUID,
    db: DbSession,
    payload: CleaningTaskComplete | None = None,
    user: CurrentUser = Depends(_can_perform),
) -> CleaningTaskOut:
    return service.complete_task(db, user, task_id, payload or CleaningTaskComplete())
