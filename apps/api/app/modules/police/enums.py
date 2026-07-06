"""Police-realm enums."""
from __future__ import annotations

from app.core.enums import BaseEnum


class WatchlistStatus(BaseEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class AlertStatus(BaseEnum):
    OPEN = "open"
    RESOLVED = "resolved"
