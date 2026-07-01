"""Data access for guests, registrations, and stays."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.guests.enums import StayStatus
from app.modules.guests.models import Guest, GuestRegistration, GuestStay


def get_guest_by_hash(
    db: Session, tenant_id: uuid.UUID, registry_hash: str
) -> Guest | None:
    stmt = select(Guest).where(
        Guest.tenant_id == tenant_id,
        Guest.registry_hash == registry_hash,
        Guest.deleted_at.is_(None),
    )
    return db.execute(stmt).scalar_one_or_none()


def get_registration(db: Session, registration_id: uuid.UUID) -> GuestRegistration | None:
    stmt = (
        select(GuestRegistration)
        .where(GuestRegistration.id == registration_id)
        .options(selectinload(GuestRegistration.guest))
    )
    return db.execute(stmt).scalar_one_or_none()


def open_stay_for_registration(
    db: Session, registration_id: uuid.UUID
) -> GuestStay | None:
    stmt = select(GuestStay).where(
        GuestStay.registration_id == registration_id,
        GuestStay.status == StayStatus.CHECKED_IN,
    )
    return db.execute(stmt).scalar_one_or_none()


def get_stay(db: Session, stay_id: uuid.UUID) -> GuestStay | None:
    stmt = (
        select(GuestStay)
        .where(GuestStay.id == stay_id)
        .options(selectinload(GuestStay.guest))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_stays(db: Session, hotel_id: uuid.UUID) -> list[GuestStay]:
    stmt = (
        select(GuestStay)
        .where(GuestStay.hotel_id == hotel_id)
        .options(selectinload(GuestStay.guest))
        .order_by(GuestStay.check_in_at.desc())
    )
    return list(db.execute(stmt).scalars().all())
