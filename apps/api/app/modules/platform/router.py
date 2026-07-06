"""Main Platform owner/tenant endpoints (PLATFORM_ADMIN only)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.dependencies.auth import CurrentUser, require_role
from app.dependencies.database import DbSession
from app.modules.platform import repository as repo
from app.modules.platform import service
from app.modules.platform.schemas import (
    OwnerAdminOut,
    OwnerAdminResponse,
    OwnerCreate,
    OwnerListResponse,
    OwnerOut,
    OwnerUpdate,
    ProvisionAdminRequest,
)
from app.rbac.roles import Role

router = APIRouter(prefix="/platform", tags=["platform"])

# Every route here requires the platform admin role.
_platform_admin = require_role(Role.PLATFORM_ADMIN)


@router.post(
    "/owners",
    response_model=OwnerOut,
    status_code=status.HTTP_201_CREATED,
)
def create_owner(
    payload: OwnerCreate,
    db: DbSession,
    _: CurrentUser = Depends(_platform_admin),
) -> OwnerOut:
    owner = service.create_owner(db, payload)
    return OwnerOut.model_validate(owner)


@router.get("/owners", response_model=OwnerListResponse)
def list_owners(
    db: DbSession,
    _: CurrentUser = Depends(_platform_admin),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> OwnerListResponse:
    items, total = repo.list_owners(db, limit=limit, offset=offset)
    return OwnerListResponse(
        items=[OwnerOut.model_validate(o) for o in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/owners/{owner_id}", response_model=OwnerOut)
def get_owner(
    owner_id: uuid.UUID,
    db: DbSession,
    _: CurrentUser = Depends(_platform_admin),
) -> OwnerOut:
    return OwnerOut.model_validate(service.get_owner_or_404(db, owner_id))


@router.patch("/owners/{owner_id}", response_model=OwnerOut)
def update_owner(
    owner_id: uuid.UUID,
    payload: OwnerUpdate,
    db: DbSession,
    _: CurrentUser = Depends(_platform_admin),
) -> OwnerOut:
    return OwnerOut.model_validate(service.update_owner(db, owner_id, payload))


@router.post("/owners/{owner_id}/activate", response_model=OwnerOut)
def activate_owner(
    owner_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_platform_admin),
) -> OwnerOut:
    return OwnerOut.model_validate(service.activate_owner(db, owner_id, user.id))


@router.post("/owners/{owner_id}/suspend", response_model=OwnerOut)
def suspend_owner(
    owner_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_platform_admin),
) -> OwnerOut:
    return OwnerOut.model_validate(service.suspend_owner(db, owner_id, user.id))


@router.post(
    "/owners/{owner_id}/admin-user",
    response_model=OwnerAdminResponse,
    status_code=status.HTTP_201_CREATED,
)
def provision_owner_admin(
    owner_id: uuid.UUID,
    db: DbSession,
    payload: ProvisionAdminRequest | None = None,
    user: CurrentUser = Depends(_platform_admin),
) -> OwnerAdminResponse:
    payload = payload or ProvisionAdminRequest()
    admin, temp_password = service.provision_tenant_admin(
        db, owner_id, email=payload.email, full_name=payload.full_name, actor_user_id=user.id
    )
    return OwnerAdminResponse(
        user=OwnerAdminOut.model_validate(admin), temporary_password=temp_password
    )
