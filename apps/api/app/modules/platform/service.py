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

import secrets

from app.core.security import hash_password
from app.models.user import User
from app.modules.audit import service as audit_service
from app.modules.platform import repository as repo
from app.modules.platform.enums import OwnerStatus, TenantStatus
from app.modules.platform.models import (
    Owner,
    OwnerContact,
    TenantAccount,
)
from app.modules.platform.schemas import OwnerCreate, OwnerUpdate
from app.rbac.roles import Role
from app.repositories import user as user_repo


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


def activate_owner(
    db: Session, owner_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
) -> Owner:
    owner = get_owner_or_404(db, owner_id)
    owner.status = OwnerStatus.ACTIVE
    tenant = owner.tenant_account
    tenant.status = TenantStatus.ACTIVE
    if tenant.activated_at is None:
        tenant.activated_at = _utcnow()
    tenant.suspended_at = None
    audit_service.record(
        db, action="owner.activate", actor_user_id=actor_user_id,
        tenant_id=tenant.id, entity_type="owner", entity_id=owner.id,
        context={"tenant_status": tenant.status.value},
    )
    db.commit()
    db.refresh(owner)
    return owner


def provision_tenant_admin(
    db: Session,
    owner_id: uuid.UUID,
    *,
    email: str | None = None,
    full_name: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> tuple[User, str]:
    """Create the owner's tenant-admin login (TENANT_SUPER_ADMIN) — the account
    that then manages rooms/minibar and creates reception/cleaner staff.

    Bootstrap only: a tenant super admin cannot create the first one for itself,
    so the platform admin does it. Returns (user, temporary_password) — the
    password is shown once and never stored in plaintext."""
    owner = get_owner_or_404(db, owner_id)
    tenant = owner.tenant_account
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Owner has no tenant account"
        )

    login_email = (email or owner.email).lower()
    if user_repo.get_by_email(db, login_email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already in use"
        )

    name = full_name or owner.organization_name or owner.individual_full_name or login_email
    temp_password = secrets.token_urlsafe(12)
    admin = User(
        email=login_email,
        full_name=name,
        hashed_password=hash_password(temp_password),
        role=Role.TENANT_SUPER_ADMIN,
        tenant_id=tenant.id,
        is_active=True,
    )
    db.add(admin)
    db.flush()  # assign admin.id for the audit entry
    audit_service.record(
        db, action="owner.admin_provisioned", actor_user_id=actor_user_id,
        tenant_id=tenant.id, entity_type="user", entity_id=admin.id,
        context={"owner_id": str(owner.id), "email": login_email},
    )
    db.commit()
    db.refresh(admin)
    return admin, temp_password


def suspend_owner(
    db: Session, owner_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
) -> Owner:
    owner = get_owner_or_404(db, owner_id)
    owner.status = OwnerStatus.SUSPENDED
    tenant = owner.tenant_account
    tenant.status = TenantStatus.SUSPENDED
    tenant.suspended_at = _utcnow()
    audit_service.record(
        db, action="owner.suspend", actor_user_id=actor_user_id,
        tenant_id=tenant.id, entity_type="owner", entity_id=owner.id,
        context={"tenant_status": tenant.status.value},
    )
    db.commit()
    db.refresh(owner)
    return owner
