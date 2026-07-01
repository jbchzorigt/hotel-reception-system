from __future__ import annotations

from app.core.enums import BaseEnum


class MinibarItemStatus(BaseEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class MinibarCheckResult(BaseEnum):
    FULL = "full"
    MISSING_ITEMS = "missing_items"


class MissingReportStatus(BaseEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class ConsumptionSource(BaseEnum):
    RECEPTION_DIRECT = "reception_direct"
    MISSING_CONFIRMED = "missing_confirmed"
