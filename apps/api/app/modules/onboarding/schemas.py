"""Public self-signup schemas (no authentication)."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

PlanMonths = Literal[3, 6, 9, 12]


class SignupRequest(BaseModel):
    owner_type: Literal["organization", "individual"]
    organization_name: str | None = Field(default=None, max_length=255)
    individual_full_name: str | None = Field(default=None, max_length=255)
    registration_number: str | None = Field(default=None, max_length=64)
    phone: str = Field(min_length=1, max_length=32)
    email: EmailStr
    plan_months: PlanMonths

    @model_validator(mode="after")
    def _name_for_type(self) -> "SignupRequest":
        if self.owner_type == "organization" and not self.organization_name:
            raise ValueError("organization_name is required for organizations")
        if self.owner_type == "individual" and not self.individual_full_name:
            raise ValueError("individual_full_name is required for individuals")
        return self


class SignupResponse(BaseModel):
    """Step 1 done: pay this invoice to finish registration."""

    invoice_id: uuid.UUID
    amount: Decimal
    currency: str
    plan_name: str
    qr_text: str | None
    deeplink: str | None


class DevCredentials(BaseModel):
    email: EmailStr
    password: str


class ConfirmSignupResponse(BaseModel):
    detail: str
    login_email: EmailStr
    # Populated ONLY outside production, so the local flow is testable without
    # a real mailbox. Production delivers credentials by email exclusively.
    dev_credentials: DevCredentials | None = None
