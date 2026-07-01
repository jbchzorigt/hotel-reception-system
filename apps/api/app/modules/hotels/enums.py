"""Hotel enums."""
from __future__ import annotations

from app.core.enums import BaseEnum


class HotelStatus(BaseEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
