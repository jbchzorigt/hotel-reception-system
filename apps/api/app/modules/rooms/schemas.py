"""Room type and room schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.rooms.enums import (
    BedType,
    CleaningStatus,
    MinibarStatus,
    OccupancyStatus,
    OperationalStatus,
    RoomTypeStatus,
)


# ---- Room types ----
class RoomTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    base_price: Decimal = Field(ge=0)
    capacity_adults: int = Field(default=2, ge=1, le=20)
    capacity_children: int = Field(default=0, ge=0, le=20)
    bed_type: BedType | None = None


class RoomTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    base_price: Decimal | None = Field(default=None, ge=0)
    capacity_adults: int | None = Field(default=None, ge=1, le=20)
    capacity_children: int | None = Field(default=None, ge=0, le=20)
    bed_type: BedType | None = None
    status: RoomTypeStatus | None = None


class RoomTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hotel_id: uuid.UUID
    name: str
    description: str | None
    base_price: Decimal
    capacity_adults: int
    capacity_children: int
    bed_type: BedType | None
    status: RoomTypeStatus
    created_at: datetime


class RoomTypeListResponse(BaseModel):
    items: list[RoomTypeOut]
    total: int


# ---- Rooms ----
class RoomCreate(BaseModel):
    room_type_id: uuid.UUID
    room_number: str = Field(min_length=1, max_length=32)
    floor: int | None = None


class RoomUpdate(BaseModel):
    room_type_id: uuid.UUID | None = None
    room_number: str | None = Field(default=None, min_length=1, max_length=32)
    floor: int | None = None
    occupancy_status: OccupancyStatus | None = None
    cleaning_status: CleaningStatus | None = None
    minibar_status: MinibarStatus | None = None
    operational_status: OperationalStatus | None = None


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hotel_id: uuid.UUID
    room_type_id: uuid.UUID
    room_number: str
    floor: int | None
    occupancy_status: OccupancyStatus
    cleaning_status: CleaningStatus
    minibar_status: MinibarStatus
    operational_status: OperationalStatus
    last_cleaned_at: datetime | None
    last_cleaned_by: uuid.UUID | None
    is_ready: bool
    created_at: datetime
    room_type: RoomTypeOut | None = None


class RoomListResponse(BaseModel):
    items: list[RoomOut]
    total: int


# ---- Room board ----
class RoomBoardItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    room_number: str
    floor: int | None
    room_type_id: uuid.UUID
    room_type_name: str | None
    # occupancy is hidden (null) on the cleaner's limited board
    occupancy_status: OccupancyStatus | None
    cleaning_status: CleaningStatus
    minibar_status: MinibarStatus
    operational_status: OperationalStatus
    ready_status: bool


class RoomBoardSummary(BaseModel):
    total: int
    ready: int
    dirty: int
    cleaning: int
    minibar_missing: int
    maintenance: int
    # occupancy counts are omitted (null) on the limited board
    vacant: int | None = None
    occupied: int | None = None


class RoomBoardResponse(BaseModel):
    hotel_id: uuid.UUID
    limited: bool
    summary: RoomBoardSummary
    rooms: list[RoomBoardItem]
