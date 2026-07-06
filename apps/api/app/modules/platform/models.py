"""Owner and tenant-account models (Main Platform).

An owner is an ORGANIZATION or INDIVIDUAL. Each owner has exactly one
TenantAccount (the tenant), which is the container under which the owner's
hotels (added by a later module) will live — one tenant, many hotels.

No police data lives here.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.platform.enums import (
    OwnerContactType,
    OwnerDocumentType,
    OwnerStatus,
    OwnerType,
    TenantStatus,
)


class Owner(SoftDeleteModel):
    __tablename__ = "owners"

    owner_type: Mapped[OwnerType] = enum_column(OwnerType, nullable=False, length=32)
    organization_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    individual_full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    status: Mapped[OwnerStatus] = enum_column(
        OwnerStatus, default=OwnerStatus.PENDING, nullable=False, length=32
    )

    tenant_account: Mapped["TenantAccount"] = relationship(
        back_populates="owner",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    contacts: Mapped[list["OwnerContact"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )
    documents: Mapped[list["OwnerDocument"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )


class TenantAccount(BaseModel):
    __tablename__ = "tenant_accounts"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("owners.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[TenantStatus] = enum_column(
        TenantStatus, default=TenantStatus.PENDING, nullable=False, length=32
    )
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    suspended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    owner: Mapped["Owner"] = relationship(back_populates="tenant_account")


class OwnerContact(BaseModel):
    __tablename__ = "owner_contacts"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contact_type: Mapped[OwnerContactType] = enum_column(
        OwnerContactType, default=OwnerContactType.PRIMARY, nullable=False, length=32
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)

    owner: Mapped["Owner"] = relationship(back_populates="contacts")


class OwnerDocument(BaseModel):
    __tablename__ = "owner_documents"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[OwnerDocumentType] = enum_column(
        OwnerDocumentType, default=OwnerDocumentType.OTHER, nullable=False, length=48
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    owner: Mapped["Owner"] = relationship(back_populates="documents")
