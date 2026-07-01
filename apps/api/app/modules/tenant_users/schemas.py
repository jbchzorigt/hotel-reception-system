"""Tenant user management schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.rbac.roles import Role


class HotelAssignmentIn(BaseModel):
    hotel_id: uuid.UUID
    role_in_hotel: Role | None = None


class TenantUserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    role: Role
    hotel_ids: list[uuid.UUID] = Field(default_factory=list)


class TenantUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None


class AssignHotelsRequest(BaseModel):
    assignments: list[HotelAssignmentIn] = Field(min_length=1)


class HotelAccessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hotel_id: uuid.UUID
    role_in_hotel: Role | None


class TenantUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: Role
    tenant_id: uuid.UUID | None
    is_active: bool
    created_at: datetime
    hotel_access: list[HotelAccessOut] = Field(default_factory=list)


class TenantUserCreateResponse(BaseModel):
    user: TenantUserOut
    # Shown once. The user should change it on first login (no permanent plaintext).
    temporary_password: str


class TenantUserListResponse(BaseModel):
    items: list[TenantUserOut]
    total: int
