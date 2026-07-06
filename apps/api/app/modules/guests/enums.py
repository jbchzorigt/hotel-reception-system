from __future__ import annotations

from app.core.enums import BaseEnum


class GuestSource(BaseEnum):
    WALK_IN = "walk_in"
    BOOKING = "booking"


class VerificationStatus(BaseEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"


class StayStatus(BaseEnum):
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    CANCELLED = "cancelled"
