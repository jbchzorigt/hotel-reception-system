"""User and hotel-access models.

A user has exactly one global role (which determines its realm). `tenant_id` is
set for hotel-realm users and null for platform/police users. Hotel access for
non-tenant-wide roles is granted per-hotel via `user_hotel_access`, which also
carries an optional per-hotel role (`role_in_hotel`).

Note: `tenant_id` and `hotel_id` are UUIDs without FKs on the user side, because
the tenants and hotels tables are owned by later modules. `user_hotel_access.hotel_id`
gains an FK when convenient; today it is validated at the service layer.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.rbac.roles import Role


class User(SoftDeleteModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(320), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = enum_column(Role, nullable=False, length=64, index=True)

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    hotel_access: Mapped[list["UserHotelAccess"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class UserHotelAccess(BaseModel):
    __tablename__ = "user_hotel_access"
    __table_args__ = (UniqueConstraint("user_id", "hotel_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # FK to hotels added when convenient; validated at the service layer today.
    hotel_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    # Optional per-hotel role; falls back to the user's global role when null.
    role_in_hotel: Mapped[Role | None] = enum_column(
        Role, nullable=True, length=64
    )

    user: Mapped["User"] = relationship(back_populates="hotel_access")
