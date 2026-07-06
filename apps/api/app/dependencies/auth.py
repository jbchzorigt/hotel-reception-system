"""Authentication & authorization dependencies.

Security guarantees enforced here:
- `tenant_id` and `realm` are derived from the authenticated user record in the
  database, never from client input.
- Realms are a hard boundary: hotel tokens cannot reach police APIs and police
  tokens cannot reach hotel APIs.
- Per-hotel access is checked against the user's assignments (tenant-wide roles
  excepted).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db, set_request_tenant
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.core.token_denylist import token_denylist
from app.rbac.permissions import Permission, permissions_for
from app.rbac.roles import (
    TENANT_WIDE_HOTEL_ROLES,
    Realm,
    Role,
    realm_for,
)
from app.repositories import user as user_repo

_bearer = HTTPBearer(auto_error=False)

_CREDENTIALS_EXC = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    realm: Realm
    tenant_id: uuid.UUID | None
    permissions: frozenset[Permission]

    def has_permission(self, permission: Permission) -> bool:
        return permission in self.permissions


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if creds is None or not creds.credentials:
        raise _CREDENTIALS_EXC
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise _CREDENTIALS_EXC

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise _CREDENTIALS_EXC
    jti = payload.get("jti")
    if jti and token_denylist.is_revoked(jti):
        raise _CREDENTIALS_EXC

    subject = payload.get("sub")
    try:
        user_id = uuid.UUID(str(subject))
    except (ValueError, TypeError):
        raise _CREDENTIALS_EXC

    user = user_repo.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _CREDENTIALS_EXC

    # Defense-in-depth: bind this request's tenant so Postgres RLS confines
    # tenant-scoped tables (no-op unless RLS is enabled). Platform-realm users have
    # tenant_id None and are intentionally not constrained by tenant RLS.
    set_request_tenant(db, user.tenant_id)

    # Realm, tenant, and permissions are derived from the DB record, not the token.
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        realm=realm_for(user.role),
        tenant_id=user.tenant_id,
        permissions=permissions_for(user.role),
    )


# --------------------------------------------------------------------------- #
# Role / permission / realm guards (dependency factories)
# --------------------------------------------------------------------------- #
def require_role(*allowed: Role):
    allowed_set = set(allowed)

    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role"
            )
        return user

    return _dep


def require_permission(*required: Permission):
    required_set = set(required)

    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not required_set.issubset(user.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return _dep


def require_realm(realm: Realm):
    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.realm != realm:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This API is not available to your account",
            )
        return user

    return _dep


# Convenience realm guards.
require_hotel_realm = require_realm(Realm.HOTEL)
require_police_realm = require_realm(Realm.POLICE)
require_platform_realm = require_realm(Realm.PLATFORM)


# --------------------------------------------------------------------------- #
# Tenant isolation + hotel access helpers
# --------------------------------------------------------------------------- #
def get_tenant_id(user: CurrentUser = Depends(get_current_user)) -> uuid.UUID:
    """Return the authenticated user's tenant_id, or 403 if it has none.

    Use this to scope all tenant data. The value always comes from the
    authenticated user, never from the request.
    """
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenant context for this account",
        )
    return user.tenant_id


def user_can_access_hotel(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID
) -> bool:
    """True if a hotel-realm user may act on the given hotel."""
    if user.realm != Realm.HOTEL:
        return False
    if user.role in TENANT_WIDE_HOTEL_ROLES:
        return True  # tenant-wide visibility (scoping still applies elsewhere)
    return user_repo.hotel_assignment_exists(db, user.id, hotel_id)


def require_hotel_access(
    hotel_id: uuid.UUID,
    user: CurrentUser = Depends(require_hotel_realm),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Path dependency: validates `hotel_id` against the user's allowed hotels.

    Reads `hotel_id` from the path/query, so endpoints just declare it:

        @router.get("/hotels/{hotel_id}/rooms")
        def rooms(hotel_id: uuid.UUID = Depends(require_hotel_access)): ...
    """
    if not user_can_access_hotel(db, user, hotel_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this hotel",
        )
    return hotel_id
