"""Police-realm business logic: watchlist, matching, alerts.

Matching design (worker substitute): guest registration enqueues a
PoliceMatchEvent (transactional outbox, hotel side). The police side consumes
the queue *lazily* — `process_pending_events` runs whenever police list alerts
or load the dashboard, and a new watchlist entry retro-scans past events. The
hotel request path never touches the watchlist, and no result ever flows back
to a hotel API, preserving the isolation invariant.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import crypto
from app.dependencies.auth import CurrentUser
from app.modules.audit import service as audit_service
from app.modules.audit.models import AuditLog
from app.modules.guests.models import Guest, GuestRegistration, GuestStay
from app.modules.hotels.models import Hotel
from app.modules.rooms.models import Room
from app.modules.police.enums import AlertStatus, WatchlistStatus
from app.modules.police.models import PoliceAlert, PoliceWatchlistEntry
from app.modules.police.schemas import (
    AlertDetail,
    AlertListResponse,
    AlertOut,
    AlertResolveRequest,
    PoliceAuditEntry,
    PoliceAuditResponse,
    PoliceSummary,
    RegistrationListResponse,
    RegistrationOut,
    WatchlistCreate,
    WatchlistEntryOut,
    WatchlistListResponse,
)
from app.modules.police_match.enums import PoliceMatchEventStatus
from app.modules.police_match.models import PoliceMatchEvent


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _alert_exists(db: Session, entry_id: uuid.UUID, event_id: uuid.UUID) -> bool:
    stmt = select(PoliceAlert.id).where(
        PoliceAlert.watchlist_entry_id == entry_id,
        PoliceAlert.match_event_id == event_id,
    )
    return db.execute(stmt).scalar_one_or_none() is not None


def _create_alert(db: Session, entry: PoliceWatchlistEntry, event: PoliceMatchEvent) -> None:
    if _alert_exists(db, entry.id, event.id):
        return
    db.add(
        PoliceAlert(
            watchlist_entry_id=entry.id,
            match_event_id=event.id,
            registry_hash=event.registry_hash,
            guest_id=event.guest_id,
            tenant_id=event.tenant_id,
            hotel_id=event.hotel_id,
        )
    )


# ---- matching (queue consumer) ----
def process_pending_events(db: Session) -> int:
    """Consume QUEUED match events against the active watchlist. Returns the
    number of events processed. Called lazily from police read endpoints."""
    events = list(
        db.execute(
            select(PoliceMatchEvent).where(
                PoliceMatchEvent.status == PoliceMatchEventStatus.QUEUED
            )
        ).scalars()
    )
    if not events:
        return 0

    hashes = {e.registry_hash for e in events}
    entries = list(
        db.execute(
            select(PoliceWatchlistEntry).where(
                PoliceWatchlistEntry.status == WatchlistStatus.ACTIVE,
                PoliceWatchlistEntry.registry_hash.in_(hashes),
            )
        ).scalars()
    )
    by_hash: dict[str, list[PoliceWatchlistEntry]] = {}
    for entry in entries:
        by_hash.setdefault(entry.registry_hash, []).append(entry)

    now = _utcnow()
    for event in events:
        for entry in by_hash.get(event.registry_hash, []):
            # An alert means the wanted person was FOUND: they registered at a
            # hotel *after* being put on the watchlist. Registrations that
            # predate the entry never alert (no retroactive matching).
            if entry.created_at <= event.created_at:
                _create_alert(db, entry, event)
        event.status = PoliceMatchEventStatus.PROCESSED
        event.processed_at = now
    db.commit()
    return len(events)


# ---- watchlist ----
def add_entry(db: Session, user: CurrentUser, payload: WatchlistCreate) -> WatchlistEntryOut:
    normalized = crypto.normalize_registry(payload.registry_number)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid registry number"
        )
    reg_hash = crypto.registry_hash(normalized)

    # Drain the queue BEFORE the entry exists: anything already registered gets
    # processed without matching this entry, so it can never alert retroactively.
    process_pending_events(db)

    entry = PoliceWatchlistEntry(
        registry_hash=reg_hash,
        registry_masked=crypto.mask_registry(normalized),
        registry_number_encrypted=crypto.encrypt(normalized),
        reason=payload.reason,
        created_by_user_id=user.id,
    )
    db.add(entry)
    db.flush()  # assign entry.id

    # Deliberately NO retroactive matching: registering a wanted person creates
    # no alerts. An alert appears only when they register at a hotel from now on.

    # Audit with masked registry only — never the raw number or its hash.
    audit_service.record(
        db, action="police.watchlist.add", actor_user_id=user.id,
        entity_type="police_watchlist_entry", entity_id=entry.id,
        context={"registry_masked": entry.registry_masked, "reason": payload.reason},
    )
    db.commit()
    db.refresh(entry)
    return _entry_out(db, entry)


def _entry_out(db: Session, entry: PoliceWatchlistEntry) -> WatchlistEntryOut:
    open_count = db.execute(
        select(func.count()).select_from(PoliceAlert).where(
            PoliceAlert.watchlist_entry_id == entry.id,
            PoliceAlert.status == AlertStatus.OPEN,
        )
    ).scalar_one()
    return WatchlistEntryOut(
        id=entry.id,
        registry_number=crypto.decrypt(entry.registry_number_encrypted),
        registry_masked=entry.registry_masked,
        reason=entry.reason,
        status=entry.status,
        created_at=entry.created_at,
        deactivated_at=entry.deactivated_at,
        open_alert_count=int(open_count),
    )


def list_entries(db: Session, user: CurrentUser) -> WatchlistListResponse:
    entries = list(
        db.execute(
            select(PoliceWatchlistEntry).order_by(PoliceWatchlistEntry.created_at.desc())
        ).scalars()
    )
    items = [_entry_out(db, e) for e in entries]
    return WatchlistListResponse(items=items, total=len(items))


def deactivate_entry(db: Session, user: CurrentUser, entry_id: uuid.UUID) -> WatchlistEntryOut:
    entry = db.get(PoliceWatchlistEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")
    entry.status = WatchlistStatus.INACTIVE
    entry.deactivated_at = _utcnow()
    audit_service.record(
        db, action="police.watchlist.deactivate", actor_user_id=user.id,
        entity_type="police_watchlist_entry", entity_id=entry.id,
        context={"registry_masked": entry.registry_masked},
    )
    db.commit()
    db.refresh(entry)
    return _entry_out(db, entry)


# ---- alerts ----
def _latest_stay_and_room(
    db: Session, guest_id: uuid.UUID, hotel_id: uuid.UUID
) -> tuple[GuestStay | None, str | None]:
    """The guest's latest stay at this hotel and the room number they went into.
    Falls back to the latest registration's room when they haven't checked in yet."""
    stay = db.execute(
        select(GuestStay)
        .where(GuestStay.guest_id == guest_id, GuestStay.hotel_id == hotel_id)
        .order_by(GuestStay.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    room_id = stay.room_id if stay else None
    if room_id is None:
        reg = db.execute(
            select(GuestRegistration)
            .where(
                GuestRegistration.guest_id == guest_id,
                GuestRegistration.hotel_id == hotel_id,
            )
            .order_by(GuestRegistration.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        room_id = reg.room_id if reg else None
    room = db.get(Room, room_id) if room_id else None
    return stay, room.room_number if room else None


def _alert_out(db: Session, alert: PoliceAlert) -> AlertOut:
    """Enriched alert row: full registry + guest identity + hotel + room. Police
    screens show these plainly — this realm is what the numbers exist for."""
    entry = db.get(PoliceWatchlistEntry, alert.watchlist_entry_id)
    assert entry is not None  # FK-guaranteed
    hotel = db.get(Hotel, alert.hotel_id)
    guest = db.get(Guest, alert.guest_id)

    guest_name = None
    guest_phone = None
    if guest is not None:
        first = crypto.decrypt_optional(guest.first_name_encrypted)
        last = crypto.decrypt_optional(guest.last_name_encrypted)
        guest_name = " ".join(p for p in (first, last) if p) or None
        guest_phone = crypto.decrypt_optional(guest.phone_encrypted)

    _stay, room_number = _latest_stay_and_room(db, alert.guest_id, alert.hotel_id)

    return AlertOut(
        id=alert.id,
        watchlist_entry_id=alert.watchlist_entry_id,
        registry_number=crypto.decrypt(entry.registry_number_encrypted),
        registry_masked=entry.registry_masked,
        guest_name=guest_name,
        guest_phone=guest_phone,
        hotel_name=hotel.name if hotel else None,
        hotel_city=hotel.city if hotel else None,
        room_number=room_number,
        status=alert.status,
        matched_at=alert.created_at,
        resolved_at=alert.resolved_at,
    )


def _get_alert_or_404(db: Session, alert_id: uuid.UUID) -> PoliceAlert:
    alert = db.get(PoliceAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return alert


def list_alerts(db: Session, user: CurrentUser) -> AlertListResponse:
    process_pending_events(db)  # lazy queue consumption
    alerts = list(
        db.execute(select(PoliceAlert).order_by(PoliceAlert.created_at.desc())).scalars()
    )
    items = [_alert_out(db, alert) for alert in alerts]
    return AlertListResponse(items=items, total=len(items))


def get_alert_detail(db: Session, user: CurrentUser, alert_id: uuid.UUID) -> AlertDetail:
    alert = _get_alert_or_404(db, alert_id)
    entry = db.get(PoliceWatchlistEntry, alert.watchlist_entry_id)
    assert entry is not None
    hotel = db.get(Hotel, alert.hotel_id)
    stay, _room = _latest_stay_and_room(db, alert.guest_id, alert.hotel_id)

    # Viewing full identity is a sensitive action — always audited (no PII in context).
    audit_service.record(
        db, action="police.alert.view", actor_user_id=user.id,
        entity_type="police_alert", entity_id=alert.id,
        context={"registry_masked": entry.registry_masked},
    )
    db.commit()

    base = _alert_out(db, alert)
    return AlertDetail(
        **base.model_dump(),
        reason=entry.reason,
        hotel_address=hotel.address if hotel else None,
        hotel_phone=hotel.phone if hotel else None,
        stay_status=stay.status.value if stay else None,
        check_in_at=stay.check_in_at if stay else None,
        check_out_at=stay.check_out_at if stay else None,
        resolution_note=alert.resolution_note,
    )


def resolve_alert(
    db: Session, user: CurrentUser, alert_id: uuid.UUID, payload: AlertResolveRequest
) -> AlertOut:
    alert = _get_alert_or_404(db, alert_id)
    if alert.status == AlertStatus.RESOLVED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Alert already resolved")
    entry = db.get(PoliceWatchlistEntry, alert.watchlist_entry_id)
    assert entry is not None

    alert.status = AlertStatus.RESOLVED
    alert.resolved_by_user_id = user.id
    alert.resolved_at = _utcnow()
    alert.resolution_note = payload.note
    audit_service.record(
        db, action="police.alert.resolve", actor_user_id=user.id,
        entity_type="police_alert", entity_id=alert.id,
        context={"registry_masked": entry.registry_masked, "note": payload.note},
    )
    db.commit()
    db.refresh(alert)
    return _alert_out(db, alert)


# ---- dashboard / audit ----
def summary(db: Session, user: CurrentUser) -> PoliceSummary:
    process_pending_events(db)

    def count(stmt) -> int:
        return int(db.execute(stmt).scalar_one())

    return PoliceSummary(
        watchlist_active=count(
            select(func.count()).select_from(PoliceWatchlistEntry).where(
                PoliceWatchlistEntry.status == WatchlistStatus.ACTIVE
            )
        ),
        alerts_open=count(
            select(func.count()).select_from(PoliceAlert).where(
                PoliceAlert.status == AlertStatus.OPEN
            )
        ),
        alerts_resolved=count(
            select(func.count()).select_from(PoliceAlert).where(
                PoliceAlert.status == AlertStatus.RESOLVED
            )
        ),
        events_queued=count(
            select(func.count()).select_from(PoliceMatchEvent).where(
                PoliceMatchEvent.status == PoliceMatchEventStatus.QUEUED
            )
        ),
        events_processed=count(
            select(func.count()).select_from(PoliceMatchEvent).where(
                PoliceMatchEvent.status == PoliceMatchEventStatus.PROCESSED
            )
        ),
    )


def _audit_registry_number(db: Session, row: AuditLog) -> str | None:
    """Resolve the full registry number behind an audit row's entity.

    Audit STORAGE keeps only masked values (shared audit_logs table, per the
    security policy); the police display decrypts through the entity reference."""
    entry: PoliceWatchlistEntry | None = None
    if row.entity_type == "police_watchlist_entry" and row.entity_id:
        entry = db.get(PoliceWatchlistEntry, row.entity_id)
    elif row.entity_type == "police_alert" and row.entity_id:
        alert = db.get(PoliceAlert, row.entity_id)
        if alert is not None:
            entry = db.get(PoliceWatchlistEntry, alert.watchlist_entry_id)
    return crypto.decrypt(entry.registry_number_encrypted) if entry else None


def _enriched_audit_rows(db: Session, limit: int) -> list[PoliceAuditEntry]:
    from app.models.user import User

    rows = list(
        db.execute(
            select(AuditLog)
            .where(AuditLog.action.like("police.%"))
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        ).scalars()
    )
    items: list[PoliceAuditEntry] = []
    for r in rows:
        actor = db.get(User, r.actor_user_id) if r.actor_user_id else None
        items.append(
            PoliceAuditEntry(
                id=r.id,
                action=r.action,
                actor_user_id=r.actor_user_id,
                actor_name=actor.full_name if actor else None,
                registry_number=_audit_registry_number(db, r),
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                context=r.context,
                created_at=r.created_at,
            )
        )
    return items


def list_audit(db: Session, user: CurrentUser, limit: int = 100) -> PoliceAuditResponse:
    """Recent police-realm audit entries (actions prefixed `police.`)."""
    items = _enriched_audit_rows(db, limit)
    return PoliceAuditResponse(items=items, total=len(items))


def _xlsx(title: str, headers: list[str], rows: list[list], widths: tuple[int, ...]) -> bytes:
    from io import BytesIO

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = title
    ws.append(headers)
    for row in rows:
        ws.append(row)
    for col, width in zip("ABCDEFGHIJ", widths):
        ws.column_dimensions[col].width = width
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fmt_ts(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else ""  # tz-naive string for Excel


def export_audit_xlsx(db: Session, user: CurrentUser, limit: int = 1000) -> bytes:
    """The audit log as an Excel workbook. Exporting is itself audited."""
    items = _enriched_audit_rows(db, limit)
    rows = []
    for e in items:
        ctx = e.context or {}
        rows.append([
            _fmt_ts(e.created_at),
            e.action,
            e.registry_number or "",
            e.actor_name or "",
            ctx.get("reason") or ctx.get("note") or "",
        ])
    audit_service.record(
        db, action="police.audit.export", actor_user_id=user.id,
        context={"rows": len(rows)},
    )
    db.commit()
    return _xlsx(
        "Police audit",
        ["Timestamp", "Action", "Registry number", "Officer", "Details"],
        rows,
        (20, 28, 18, 22, 48),
    )


# ---- registrations (nationwide feed, police ADMIN only) ----
def _registration_rows(db: Session, limit: int) -> list[RegistrationOut]:
    process_pending_events(db)  # keep the matched flag current
    regs = list(
        db.execute(
            select(GuestRegistration)
            .order_by(GuestRegistration.created_at.desc())
            .limit(limit)
        ).scalars()
    )
    # Guests that have at least one match alert (any hotel).
    matched_guest_ids = {
        gid for (gid,) in db.execute(select(PoliceAlert.guest_id).distinct()).all()
    }

    items: list[RegistrationOut] = []
    for reg in regs:
        guest = db.get(Guest, reg.guest_id)
        hotel = db.get(Hotel, reg.hotel_id)
        room = db.get(Room, reg.room_id) if reg.room_id else None
        guest_name = None
        guest_phone = None
        registry_number = ""
        if guest is not None:
            first = crypto.decrypt_optional(guest.first_name_encrypted)
            last = crypto.decrypt_optional(guest.last_name_encrypted)
            guest_name = " ".join(p for p in (first, last) if p) or None
            guest_phone = crypto.decrypt_optional(guest.phone_encrypted)
            registry_number = crypto.decrypt(guest.registry_number_encrypted)
        items.append(
            RegistrationOut(
                id=reg.id,
                registry_number=registry_number,
                guest_name=guest_name,
                guest_phone=guest_phone,
                hotel_name=hotel.name if hotel else None,
                hotel_city=hotel.city if hotel else None,
                room_number=room.room_number if room else None,
                registered_at=reg.created_at,
                matched=reg.guest_id in matched_guest_ids,
            )
        )
    return items


def list_registrations(db: Session, user: CurrentUser, limit: int = 200) -> RegistrationListResponse:
    """Every guest registration nationwide, with full identity. Mass-PII view —
    always audited (who looked, when, how many rows)."""
    items = _registration_rows(db, limit)
    audit_service.record(
        db, action="police.registrations.view", actor_user_id=user.id,
        context={"rows": len(items)},
    )
    db.commit()
    return RegistrationListResponse(items=items, total=len(items))


def export_registrations_xlsx(db: Session, user: CurrentUser, limit: int = 5000) -> bytes:
    items = _registration_rows(db, limit)
    rows = [
        [
            _fmt_ts(r.registered_at),
            r.registry_number,
            r.guest_name or "",
            r.guest_phone or "",
            r.hotel_name or "",
            r.hotel_city or "",
            r.room_number or "",
            "MATCHED" if r.matched else "",
        ]
        for r in items
    ]
    audit_service.record(
        db, action="police.registrations.export", actor_user_id=user.id,
        context={"rows": len(rows)},
    )
    db.commit()
    return _xlsx(
        "Registrations",
        ["Registered at", "Registry number", "Guest name", "Phone", "Hotel", "City", "Room", "Watchlist match"],
        rows,
        (20, 18, 24, 16, 24, 16, 10, 16),
    )


def export_matches_xlsx(db: Session, user: CurrentUser) -> bytes:
    """All watchlist matches (alerts) as an Excel workbook."""
    process_pending_events(db)
    alerts = list(
        db.execute(select(PoliceAlert).order_by(PoliceAlert.created_at.desc())).scalars()
    )
    rows = []
    for alert in alerts:
        a = _alert_out(db, alert)
        rows.append([
            _fmt_ts(a.matched_at),
            a.registry_number,
            a.guest_name or "",
            a.guest_phone or "",
            a.hotel_name or "",
            a.hotel_city or "",
            a.room_number or "",
            a.status.value,
            _fmt_ts(a.resolved_at),
        ])
    audit_service.record(
        db, action="police.matches.export", actor_user_id=user.id,
        context={"rows": len(rows)},
    )
    db.commit()
    return _xlsx(
        "Matches",
        ["Matched at", "Registry number", "Guest name", "Phone", "Hotel", "City", "Room", "Status", "Resolved at"],
        rows,
        (20, 18, 24, 16, 24, 16, 10, 12, 20),
    )
