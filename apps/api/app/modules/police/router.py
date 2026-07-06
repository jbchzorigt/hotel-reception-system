"""Police-realm endpoints (isolated portal).

Only police roles hold POLICE_* permissions, so these guards double as the
realm boundary — hotel/platform tokens get 403. No endpoint here is reachable
from, or leaks data to, the hotel-facing API.
"""
from __future__ import annotations

import uuid

from datetime import date

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.police import service
from app.modules.police.schemas import (
    AlertDetail,
    AlertListResponse,
    AlertOut,
    AlertResolveRequest,
    PoliceAuditResponse,
    PoliceSummary,
    RegistrationListResponse,
    WatchlistCreate,
    WatchlistEntryOut,
    WatchlistListResponse,
)
from app.rbac.permissions import Permission

router = APIRouter(prefix="/police", tags=["police"])

_watchlist = require_permission(Permission.POLICE_WATCHLIST_MANAGE)
_alert_view = require_permission(Permission.POLICE_ALERT_VIEW)
_alert_resolve = require_permission(Permission.POLICE_ALERT_RESOLVE)
_registration_view = require_permission(Permission.POLICE_REGISTRATION_VIEW)


def _xlsx_response(content: bytes, stem: str) -> Response:
    filename = f"{stem}-{date.today().isoformat()}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/summary", response_model=PoliceSummary)
def summary(db: DbSession, user: CurrentUser = Depends(_alert_view)) -> PoliceSummary:
    return service.summary(db, user)


@router.post("/watchlist", response_model=WatchlistEntryOut, status_code=status.HTTP_201_CREATED)
def add_watchlist_entry(
    payload: WatchlistCreate, db: DbSession, user: CurrentUser = Depends(_watchlist)
) -> WatchlistEntryOut:
    return service.add_entry(db, user, payload)


@router.get("/watchlist", response_model=WatchlistListResponse)
def list_watchlist(db: DbSession, user: CurrentUser = Depends(_watchlist)) -> WatchlistListResponse:
    return service.list_entries(db, user)


@router.post("/watchlist/{entry_id}/deactivate", response_model=WatchlistEntryOut)
def deactivate_watchlist_entry(
    entry_id: uuid.UUID, db: DbSession, user: CurrentUser = Depends(_watchlist)
) -> WatchlistEntryOut:
    return service.deactivate_entry(db, user, entry_id)


@router.get("/alerts", response_model=AlertListResponse)
def list_alerts(db: DbSession, user: CurrentUser = Depends(_alert_view)) -> AlertListResponse:
    return service.list_alerts(db, user)


@router.get("/matches/export")
def matches_export(db: DbSession, user: CurrentUser = Depends(_alert_view)) -> Response:
    """Download all watchlist matches (alerts) as an .xlsx workbook."""
    return _xlsx_response(service.export_matches_xlsx(db, user), "police-matches")


@router.get("/registrations", response_model=RegistrationListResponse)
def list_registrations(
    db: DbSession, user: CurrentUser = Depends(_registration_view)
) -> RegistrationListResponse:
    """The nationwide registration feed (police ADMIN only; audited)."""
    return service.list_registrations(db, user)


@router.get("/registrations/export")
def registrations_export(
    db: DbSession, user: CurrentUser = Depends(_registration_view)
) -> Response:
    return _xlsx_response(service.export_registrations_xlsx(db, user), "police-registrations")


@router.get("/alerts/{alert_id}", response_model=AlertDetail)
def get_alert(
    alert_id: uuid.UUID, db: DbSession, user: CurrentUser = Depends(_alert_view)
) -> AlertDetail:
    return service.get_alert_detail(db, user, alert_id)


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: uuid.UUID,
    payload: AlertResolveRequest,
    db: DbSession,
    user: CurrentUser = Depends(_alert_resolve),
) -> AlertOut:
    return service.resolve_alert(db, user, alert_id, payload)


@router.get("/audit", response_model=PoliceAuditResponse)
def police_audit(db: DbSession, user: CurrentUser = Depends(_alert_view)) -> PoliceAuditResponse:
    return service.list_audit(db, user)


@router.get("/audit/export")
def police_audit_export(db: DbSession, user: CurrentUser = Depends(_alert_view)) -> Response:
    """Download the police audit log as an .xlsx workbook."""
    content = service.export_audit_xlsx(db, user)
    filename = f"police-audit-{date.today().isoformat()}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
