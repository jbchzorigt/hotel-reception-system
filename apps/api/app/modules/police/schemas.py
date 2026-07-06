"""Police-realm schemas.

Unlike hotel-facing views, police screens show the FULL registry and phone
numbers (decrypted on demand) — the police realm is the isolated system these
numbers exist for. Storage stays hash+masked+encrypted; only the response is
plain. Audit contexts still carry masked values only."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.police.enums import AlertStatus, WatchlistStatus


# ---- watchlist ----
class WatchlistCreate(BaseModel):
    registry_number: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=1000)


class WatchlistEntryOut(BaseModel):
    id: uuid.UUID
    registry_number: str  # full — the police's own input, decrypted for display
    registry_masked: str
    reason: str
    status: WatchlistStatus
    created_at: datetime
    deactivated_at: datetime | None
    open_alert_count: int = 0


class WatchlistListResponse(BaseModel):
    items: list[WatchlistEntryOut]
    total: int


# ---- alerts ----
class AlertOut(BaseModel):
    id: uuid.UUID
    watchlist_entry_id: uuid.UUID
    registry_number: str  # full
    registry_masked: str
    guest_name: str | None
    guest_phone: str | None  # full
    hotel_name: str | None
    hotel_city: str | None
    room_number: str | None  # which room the guest was registered into
    status: AlertStatus
    matched_at: datetime
    resolved_at: datetime | None


class AlertListResponse(BaseModel):
    items: list[AlertOut]
    total: int


class AlertDetail(AlertOut):
    """Audited detail view: adds stay timing, hotel contact, and resolution."""

    reason: str
    hotel_address: str | None
    hotel_phone: str | None
    stay_status: str | None
    check_in_at: datetime | None
    check_out_at: datetime | None
    resolution_note: str | None


class AlertResolveRequest(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


# ---- registrations (nationwide feed, police ADMIN only) ----
class RegistrationOut(BaseModel):
    id: uuid.UUID
    registry_number: str  # full
    guest_name: str | None
    guest_phone: str | None  # full
    hotel_name: str | None
    hotel_city: str | None
    room_number: str | None
    registered_at: datetime
    matched: bool  # this guest has at least one watchlist match alert


class RegistrationListResponse(BaseModel):
    items: list[RegistrationOut]
    total: int


# ---- dashboard / audit ----
class PoliceSummary(BaseModel):
    watchlist_active: int
    alerts_open: int
    alerts_resolved: int
    events_queued: int
    events_processed: int


class PoliceAuditEntry(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None
    actor_name: str | None  # resolved from the user record at read time
    registry_number: str | None  # full — resolved from the entity, decrypted
    entity_type: str | None
    entity_id: uuid.UUID | None
    context: dict | None
    created_at: datetime


class PoliceAuditResponse(BaseModel):
    items: list[PoliceAuditEntry]
    total: int
