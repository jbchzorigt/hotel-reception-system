"""Tenant user management business logic.

Rules enforced:
- Tenant Super Admin may create only ADMIN, MANAGER, RECEPTION, CLEANER.
  Police and platform roles (and another TENANT_SUPER_ADMIN) are rejected.
- New users belong to the caller's tenant (`tenant_id` from the authenticated
  user, never the request).
- Users may be assigned only to hotels within the same tenant.
"""
from __future__ import annotations

import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.dependencies.auth import CurrentUser
from app.models.user import User, UserHotelAccess
from app.modules.hotels.models import Hotel
from app.modules.tenant_users import repository as repo
from app.modules.tenant_users.schemas import (
    AssignHotelsRequest,
    TenantUserCreate,
    TenantUserUpdate,
)
from app.rbac.roles import Role
from app.repositories import user as user_repo

# Roles a Tenant Super Admin may create.
CREATABLE_ROLES: frozenset[Role] = frozenset(
    {Role.ADMIN, Role.MANAGER, Role.RECEPTION, Role.CLEANER}
)


def _require_tenant(user: CurrentUser) -> uuid.UUID:
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="No tenant context"
        )
    return user.tenant_id


def _validate_hotels_in_tenant(
    db: Session, tenant_id: uuid.UUID, hotel_ids: list[uuid.UUID]
) -> None:
    for hotel_id in hotel_ids:
        hotel = db.get(Hotel, hotel_id)
        if hotel is None or hotel.tenant_id != tenant_id or hotel.deleted_at is not None:
            # Do not reveal whether the hotel exists in another tenant.
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Hotel is not in your tenant",
            )


def create_user(
    db: Session, current_user: CurrentUser, payload: TenantUserCreate
) -> tuple[User, str]:
    tenant_id = _require_tenant(current_user)

    if payload.role not in CREATABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant Super Admin cannot create this role",
        )
    if user_repo.get_by_email(db, payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already in use"
        )

    _validate_hotels_in_tenant(db, tenant_id, payload.hotel_ids)

    temp_password = secrets.token_urlsafe(12)
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(temp_password),
        role=payload.role,
        tenant_id=tenant_id,
        is_active=True,
    )
    for hotel_id in payload.hotel_ids:
        user.hotel_access.append(UserHotelAccess(hotel_id=hotel_id))
    db.add(user)
    db.commit()
    loaded = repo.get_tenant_user(db, tenant_id, user.id)
    assert loaded is not None
    return loaded, temp_password


def list_users(db: Session, current_user: CurrentUser) -> list[User]:
    return repo.list_tenant_users(db, _require_tenant(current_user))


def _resolve(db: Session, current_user: CurrentUser, user_id: uuid.UUID) -> User:
    tenant_id = _require_tenant(current_user)
    user = repo.get_tenant_user(db, tenant_id, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return user


def update_user(
    db: Session, current_user: CurrentUser, user_id: uuid.UUID, payload: TenantUserUpdate
) -> User:
    user = _resolve(db, current_user, user_id)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(user, field, value)
    db.commit()
    return _resolve(db, current_user, user_id)


def assign_hotels(
    db: Session, current_user: CurrentUser, user_id: uuid.UUID, payload: AssignHotelsRequest
) -> User:
    tenant_id = _require_tenant(current_user)
    user = _resolve(db, current_user, user_id)

    hotel_ids = [a.hotel_id for a in payload.assignments]
    _validate_hotels_in_tenant(db, tenant_id, hotel_ids)

    for assignment in payload.assignments:
        existing = repo.access_for(db, user.id, assignment.hotel_id)
        if existing is None:
            db.add(
                UserHotelAccess(
                    user_id=user.id,
                    hotel_id=assignment.hotel_id,
                    role_in_hotel=assignment.role_in_hotel,
                )
            )
        else:
            existing.role_in_hotel = assignment.role_in_hotel
    db.commit()
    return _resolve(db, current_user, user_id)


def deactivate_user(
    db: Session, current_user: CurrentUser, user_id: uuid.UUID
) -> User:
    user = _resolve(db, current_user, user_id)
    user.is_active = False
    db.commit()
    return _resolve(db, current_user, user_id)
