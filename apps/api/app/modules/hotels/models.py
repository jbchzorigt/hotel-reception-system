"""Hotel, hotel image, and hotel location models (RCSYSTEM).

A hotel belongs to a tenant (`tenant_id`) and an owner (`owner_id`). One owner
can have many hotels. `HotelLocation` is a 1:1 map/geocoding record kept in sync
with the hotel's own coordinate fields by the location endpoint.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.hotels.enums import HotelStatus


class Hotel(SoftDeleteModel):
    __tablename__ = "hotels"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("owners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    district: Mapped[str | None] = mapped_column(String(128), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[HotelStatus] = enum_column(
        HotelStatus, default=HotelStatus.ACTIVE, nullable=False, length=16
    )

    images: Mapped[list["HotelImage"]] = relationship(
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HotelImage.sort_order",
    )
    location: Mapped["HotelLocation"] = relationship(
        back_populates="hotel",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class HotelImage(BaseModel):
    __tablename__ = "hotel_images"

    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    hotel: Mapped["Hotel"] = relationship(back_populates="images")


class HotelLocation(BaseModel):
    __tablename__ = "hotel_locations"

    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    formatted_address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    place_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    country: Mapped[str | None] = mapped_column(String(128), nullable=True)

    hotel: Mapped["Hotel"] = relationship(back_populates="location")
