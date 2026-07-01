"""Tenant user management endpoints (Tenant Super Admin)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission, require_role
from app.dependencies.database import DbSession
from app.modules.tenant_users import service
from app.modules.tenant_users.schemas import (
    AssignHotelsRequest,
    TenantUserCreate,
    TenantUserCreateResponse,
    TenantUserListResponse,
    TenantUserOut,
    TenantUserUpdate,
)
from app.rbac.permissions import Permission
from app.rbac.roles import Role

router = APIRouter(prefix="/tenant/users", tags=["tenant-users"])

# Creating/managing tenant users is Tenant Super Admin only.
_super_admin = require_role(Role.TENANT_SUPER_ADMIN)
# Listing is available to roles that can read users (TSA, ADMIN).
_can_read_users = require_permission(Permission.USER_READ)


@router.post("", response_model=TenantUserCreateResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: TenantUserCreate,
    db: DbSession,
    user: CurrentUser = Depends(_super_admin),
) -> TenantUserCreateResponse:
    created, temp_password = service.create_user(db, user, payload)
    return TenantUserCreateResponse(
        user=TenantUserOut.model_validate(created),
        temporary_password=temp_password,
    )


@router.get("", response_model=TenantUserListResponse)
def list_users(
    db: DbSession,
    user: CurrentUser = Depends(_can_read_users),
) -> TenantUserListResponse:
    users = service.list_users(db, user)
    return TenantUserListResponse(
        items=[TenantUserOut.model_validate(u) for u in users], total=len(users)
    )


@router.patch("/{user_id}", response_model=TenantUserOut)
def update_user(
    user_id: uuid.UUID,
    payload: TenantUserUpdate,
    db: DbSession,
    user: CurrentUser = Depends(_super_admin),
) -> TenantUserOut:
    return TenantUserOut.model_validate(service.update_user(db, user, user_id, payload))


@router.post("/{user_id}/assign-hotels", response_model=TenantUserOut)
def assign_hotels(
    user_id: uuid.UUID,
    payload: AssignHotelsRequest,
    db: DbSession,
    user: CurrentUser = Depends(_super_admin),
) -> TenantUserOut:
    return TenantUserOut.model_validate(
        service.assign_hotels(db, user, user_id, payload)
    )


@router.post("/{user_id}/deactivate", response_model=TenantUserOut)
def deactivate_user(
    user_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_super_admin),
) -> TenantUserOut:
    return TenantUserOut.model_validate(service.deactivate_user(db, user, user_id))
