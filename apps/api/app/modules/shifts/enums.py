from __future__ import annotations

from app.core.enums import BaseEnum


class ShiftStatus(BaseEnum):
    OPEN = "open"
    PENDING_HANDOVER = "pending_handover"
    CLOSED = "closed"
    APPROVED = "approved"
    DISPUTED = "disputed"


class ShiftTransactionType(BaseEnum):
    PAYMENT = "payment"   # a tender received (by method)
    CHARGE = "charge"     # a charge line (by category)


class ChargeCategory(BaseEnum):
    ROOM = "room"
    MINIBAR = "minibar"
    OTHER = "other"
