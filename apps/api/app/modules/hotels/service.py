"""Hotel business logic with tenant + per-hotel-assignment scoping.

Scoping rules:
- `tenant_id`/`owner_id` are derived from the authenticated user's tenant,
  never from the request body.
- Tenant-wide roles (TENANT_SUPER_ADMIN, ADMIN) see all hotels in their tenant.
- Other hotel roles (MANAGER, RECEPTION, CLEANER) see only assigned hotels.
- Cross-tenant access returns 404 (existence hidden); same-tenant-but-unassigned
  returns 403.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.hotels import repository as repo
from app.modules.hotels.models import Hotel, HotelImage, HotelLocation
from app.modules.hotels.schemas import (
    HotelCreate,
    HotelImageCreate,
    HotelLocationUpdate,
    HotelUpdate,
)
from app.modules.platform.models import TenantAccount
from app.rbac.roles import TENANT_WIDE_HOTEL_ROLES
from app.repositories import user as user_repo


def _require_tenant(user: CurrentUser) -> uuid.UUID:
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="No tenant context"
        )
    return user.tenant_id


def create_hotel(db: Session, user: CurrentUser, payload: HotelCreate) -> Hotel:
    tenant_id = _require_tenant(user)
    tenant = db.get(TenantAccount, tenant_id)
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found"
        )
    hotel = Hotel(
        tenant_id=tenant_id,
        owner_id=tenant.owner_id,  # derived, never from client
        name=payload.name,
        description=payload.description,
        phone=payload.phone,
        address=payload.address,
        city=payload.city,
        district=payload.district,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    db.add(hotel)
    db.commit()
    loaded = repo.get(db, hotel.id)
    assert loaded is not None
    return loaded


def list_hotels(db: Session, user: CurrentUser) -> list[Hotel]:
    tenant_id = _require_tenant(user)
    if user.role in TENANT_WIDE_HOTEL_ROLES:
        return repo.list_for_tenant(db, tenant_id)
    return repo.list_assigned(db, user.id, tenant_id)


def resolve_hotel(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> Hotel:
    """Load a hotel enforcing tenant + assignment scope."""
    tenant_id = _require_tenant(user)
    hotel = repo.get(db, hotel_id)
    if hotel is None or hotel.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found"
        )
    if user.role not in TENANT_WIDE_HOTEL_ROLES and not user_repo.hotel_assignment_exists(
        db, user.id, hotel.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="No access to this hotel"
        )
    return hotel


def update_hotel(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: HotelUpdate
) -> Hotel:
    hotel = resolve_hotel(db, user, hotel_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(hotel, field, value)
    db.commit()
    return _reloaded(db, hotel_id)


def add_image(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: HotelImageCreate
) -> Hotel:
    hotel = resolve_hotel(db, user, hotel_id)
    hotel.images.append(
        HotelImage(
            url=payload.url,
            caption=payload.caption,
            is_primary=payload.is_primary,
            sort_order=payload.sort_order,
        )
    )
    db.commit()
    return _reloaded(db, hotel_id)


def update_location(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: HotelLocationUpdate
) -> Hotel:
    hotel = resolve_hotel(db, user, hotel_id)
    # Keep the hotel's own coordinate/address fields in sync.
    hotel.latitude = payload.latitude
    hotel.longitude = payload.longitude
    if payload.address is not None:
        hotel.address = payload.address
    if payload.city is not None:
        hotel.city = payload.city
    if payload.district is not None:
        hotel.district = payload.district
    # Upsert the 1:1 location detail record.
    loc = hotel.location or HotelLocation(hotel_id=hotel.id)
    loc.latitude = payload.latitude
    loc.longitude = payload.longitude
    loc.formatted_address = payload.formatted_address
    loc.place_id = payload.place_id
    loc.postal_code = payload.postal_code
    loc.country = payload.country
    hotel.location = loc
    db.commit()
    return _reloaded(db, hotel_id)


def _reloaded(db: Session, hotel_id: uuid.UUID) -> Hotel:
    loaded = repo.get(db, hotel_id)
    assert loaded is not None
    return loaded
