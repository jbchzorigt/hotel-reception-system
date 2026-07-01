"""Room enums.

Rooms use four independent status fields (never a single room_status). A room is
"ready" only when occupancy=vacant, cleaning=clean, minibar=full, operational=active.
"""
from __future__ import annotations

from app.core.enums import BaseEnum


class RoomTypeStatus(BaseEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class BedType(BaseEnum):
    SINGLE = "single"
    DOUBLE = "double"
    TWIN = "twin"
    QUEEN = "queen"
    KING = "king"
    SUITE = "suite"


class OccupancyStatus(BaseEnum):
    VACANT = "vacant"
    OCCUPIED = "occupied"
    RESERVED = "reserved"


class CleaningStatus(BaseEnum):
    CLEAN = "clean"
    DIRTY = "dirty"
    CLEANING_IN_PROGRESS = "cleaning_in_progress"
    INSPECTION_REQUIRED = "inspection_required"


class MinibarStatus(BaseEnum):
    UNCHECKED = "unchecked"
    FULL = "full"
    MISSING_ITEMS = "missing_items"
    NOT_APPLICABLE = "not_applicable"


class OperationalStatus(BaseEnum):
    ACTIVE = "active"
    MAINTENANCE = "maintenance"
    BLOCKED = "blocked"
