"""Owner / tenant schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.modules.platform.enums import (
    OwnerContactType,
    OwnerStatus,
    OwnerType,
    TenantStatus,
)
from app.rbac.roles import Role


class OwnerContactIn(BaseModel):
    contact_type: OwnerContactType = OwnerContactType.PRIMARY
    full_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None


class OwnerContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contact_type: OwnerContactType
    full_name: str
    phone: str | None
    email: EmailStr | None


class TenantAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    status: TenantStatus
    activated_at: datetime | None
    suspended_at: datetime | None


class OwnerCreate(BaseModel):
    owner_type: OwnerType
    organization_name: str | None = Field(default=None, max_length=255)
    individual_full_name: str | None = Field(default=None, max_length=255)
    registration_number: str | None = Field(default=None, max_length=64)
    phone: str = Field(min_length=1, max_length=32)
    email: EmailStr
    contacts: list[OwnerContactIn] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_type_fields(self) -> "OwnerCreate":
        if self.owner_type == OwnerType.ORGANIZATION:
            if not self.organization_name:
                raise ValueError(
                    "organization_name is required for ORGANIZATION owners"
                )
            self.individual_full_name = None
        else:  # INDIVIDUAL
            if not self.individual_full_name:
                raise ValueError(
                    "individual_full_name is required for INDIVIDUAL owners"
                )
            self.organization_name = None
        return self


class OwnerUpdate(BaseModel):
    """PATCH — all optional. Status transitions go through activate/suspend."""

    organization_name: str | None = Field(default=None, max_length=255)
    individual_full_name: str | None = Field(default=None, max_length=255)
    registration_number: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None


class OwnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_type: OwnerType
    organization_name: str | None
    individual_full_name: str | None
    registration_number: str | None
    phone: str
    email: EmailStr
    status: OwnerStatus
    created_at: datetime
    tenant_account: TenantAccountOut | None = None
    contacts: list[OwnerContactOut] = Field(default_factory=list)


class OwnerListResponse(BaseModel):
    items: list[OwnerOut]
    total: int
    limit: int
    offset: int


class ProvisionAdminRequest(BaseModel):
    """Optional overrides when provisioning the owner's tenant-admin login.
    Defaults to the owner's own email and name."""

    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=255)


class OwnerAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: Role
    tenant_id: uuid.UUID | None
    is_active: bool


class OwnerAdminResponse(BaseModel):
    user: OwnerAdminOut
    # Shown once; the admin should change it on first login.
    temporary_password: str
