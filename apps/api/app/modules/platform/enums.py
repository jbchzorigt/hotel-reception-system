"""Platform (owner/tenant) enums."""
from __future__ import annotations

from app.core.enums import BaseEnum


class OwnerType(BaseEnum):
    ORGANIZATION = "organization"
    INDIVIDUAL = "individual"


class OwnerStatus(BaseEnum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class TenantStatus(BaseEnum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class OwnerContactType(BaseEnum):
    PRIMARY = "primary"
    BILLING = "billing"
    TECHNICAL = "technical"


class OwnerDocumentType(BaseEnum):
    REGISTRATION_CERTIFICATE = "registration_certificate"
    ID_DOCUMENT = "id_document"
    OTHER = "other"
