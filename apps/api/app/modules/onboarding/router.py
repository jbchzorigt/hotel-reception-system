"""Public self-signup endpoints (unauthenticated by design).

Only two operations exist here, both narrow: start a registration (creates a
PENDING owner + a payment invoice) and confirm its payment. Nothing sensitive
is readable through them, and activation happens only after the provider
confirms payment.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.dependencies.database import DbSession
from app.modules.onboarding import service
from app.modules.onboarding.schemas import (
    ConfirmSignupResponse,
    SignupRequest,
    SignupResponse,
)

router = APIRouter(prefix="/public", tags=["onboarding"])


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: DbSession) -> SignupResponse:
    return service.signup(db, payload)


@router.post("/signup/{invoice_id}/confirm-payment", response_model=ConfirmSignupResponse)
def confirm_signup_payment(invoice_id: uuid.UUID, db: DbSession) -> ConfirmSignupResponse:
    return service.confirm_payment(db, invoice_id)
