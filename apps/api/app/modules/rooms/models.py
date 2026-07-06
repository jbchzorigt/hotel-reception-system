"""Room type, room, and room image models (RCSYSTEM)."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.rooms.enums import (
    BedType,
    CleaningStatus,
    MinibarStatus,
    OccupancyStatus,
    OperationalStatus,
    RoomTypeStatus,
)


class RoomType(SoftDeleteModel):
    __tablename__ = "room_types"

    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    base_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    capacity_adults: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    capacity_children: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    bed_type: Mapped[BedType | None] = enum_column(BedType, nullable=True, length=16)
    status: Mapped[RoomTypeStatus] = enum_column(
        RoomTypeStatus, default=RoomTypeStatus.ACTIVE, nullable=False, length=16
    )

    rooms: Mapped[list["Room"]] = relationship(back_populates="room_type")


class Room(SoftDeleteModel):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("hotel_id", "room_number"),)

    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("room_types.id"), nullable=False, index=True
    )
    room_number: Mapped[str] = mapped_column(String(32), nullable=False)
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)

    occupancy_status: Mapped[OccupancyStatus] = enum_column(
        OccupancyStatus, default=OccupancyStatus.VACANT, nullable=False, length=16
    )
    cleaning_status: Mapped[CleaningStatus] = enum_column(
        CleaningStatus, default=CleaningStatus.CLEAN, nullable=False, length=24
    )
    minibar_status: Mapped[MinibarStatus] = enum_column(
        MinibarStatus, default=MinibarStatus.UNCHECKED, nullable=False, length=16
    )
    operational_status: Mapped[OperationalStatus] = enum_column(
        OperationalStatus, default=OperationalStatus.ACTIVE, nullable=False, length=16
    )

    last_cleaned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_cleaned_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    room_type: Mapped["RoomType"] = relationship(back_populates="rooms")
    images: Mapped[list["RoomImage"]] = relationship(
        back_populates="room",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RoomImage.sort_order",
    )

    @property
    def is_ready(self) -> bool:
        """Ready only when all four statuses are in their ready state."""
        return (
            self.occupancy_status == OccupancyStatus.VACANT
            and self.cleaning_status == CleaningStatus.CLEAN
            and self.minibar_status == MinibarStatus.FULL
            and self.operational_status == OperationalStatus.ACTIVE
        )


class RoomImage(BaseModel):
    __tablename__ = "room_images"

    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    room: Mapped["Room"] = relationship(back_populates="images")
