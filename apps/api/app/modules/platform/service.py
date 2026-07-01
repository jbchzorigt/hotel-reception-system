"""Owner / tenant business logic.

Creating an owner also provisions its TenantAccount (status PENDING). Activating
an owner activates its tenant (sets activated_at); suspending sets suspended_at.
This is the platform-admin-driven lifecycle; payment-driven provisioning will
hook into the same activate path in a later module.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.modules.platform import repository as repo
from app.modules.platform.enums import OwnerStatus, TenantStatus
from app.modules.platform.models import (
    Owner,
    OwnerContact,
    TenantAccount,
)
from app.modules.platform.schemas import OwnerCreate, OwnerUpdate


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_owner(db: Session, payload: OwnerCreate) -> Owner:
    owner = Owner(
        owner_type=payload.owner_type,
        organization_name=payload.organization_name,
        individual_full_name=payload.individual_full_name,
        registration_number=payload.registration_number,
        phone=payload.phone,
        email=payload.email.lower(),
        status=OwnerStatus.PENDING,
    )
    # Each owner gets exactly one tenant account (the container for its hotels).
    owner.tenant_account = TenantAccount(status=TenantStatus.PENDING)
    for c in payload.contacts:
        owner.contacts.append(
            OwnerContact(
                contact_type=c.contact_type,
                full_name=c.full_name,
                phone=c.phone,
                email=c.email.lower() if c.email else None,
            )
        )
    repo.add(db, owner)
    db.commit()
    db.refresh(owner)
    return owner


def get_owner_or_404(db: Session, owner_id: uuid.UUID) -> Owner:
    owner = repo.get_owner(db, owner_id)
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Owner not found"
        )
    return owner


def update_owner(db: Session, owner_id: uuid.UUID, payload: OwnerUpdate) -> Owner:
    owner = get_owner_or_404(db, owner_id)
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"]:
        data["email"] = data["email"].lower()
    for field, value in data.items():
        setattr(owner, field, value)
    db.commit()
    db.refresh(owner)
    return owner


def activate_owner(db: Session, owner_id: uuid.UUID) -> Owner:
    owner = get_owner_or_404(db, owner_id)
    owner.status = OwnerStatus.ACTIVE
    tenant = owner.tenant_account
    tenant.status = TenantStatus.ACTIVE
    if tenant.activated_at is None:
        tenant.activated_at = _utcnow()
    tenant.suspended_at = None
    db.commit()
    db.refresh(owner)
    return owner


def suspend_owner(db: Session, owner_id: uuid.UUID) -> Owner:
    owner = get_owner_or_404(db, owner_id)
    owner.status = OwnerStatus.SUSPENDED
    tenant = owner.tenant_account
    tenant.status = TenantStatus.SUSPENDED
    tenant.suspended_at = _utcnow()
    db.commit()
    db.refresh(owner)
    return owner
