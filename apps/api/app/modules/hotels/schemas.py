"""Hotel schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.hotels.enums import HotelStatus


class HotelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    phone: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    district: str | None = Field(default=None, max_length=128)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class HotelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    phone: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    district: str | None = Field(default=None, max_length=128)
    status: HotelStatus | None = None


class HotelLocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    district: str | None = Field(default=None, max_length=128)
    formatted_address: str | None = Field(default=None, max_length=512)
    place_id: str | None = Field(default=None, max_length=255)
    postal_code: str | None = Field(default=None, max_length=32)
    country: str | None = Field(default=None, max_length=128)


class HotelImageCreate(BaseModel):
    url: str = Field(min_length=1, max_length=1024)
    caption: str | None = Field(default=None, max_length=255)
    is_primary: bool = False
    sort_order: int = 0


class HotelImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    url: str
    caption: str | None
    is_primary: bool
    sort_order: int


class HotelLocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    latitude: float | None
    longitude: float | None
    formatted_address: str | None
    place_id: str | None
    postal_code: str | None
    country: str | None


class HotelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    description: str | None
    phone: str | None
    address: str | None
    city: str | None
    district: str | None
    latitude: float | None
    longitude: float | None
    status: HotelStatus
    created_at: datetime
    images: list[HotelImageOut] = Field(default_factory=list)
    location: HotelLocationOut | None = None


class HotelListResponse(BaseModel):
    items: list[HotelOut]
    total: int
