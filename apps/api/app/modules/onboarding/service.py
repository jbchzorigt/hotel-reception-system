"""Public self-signup: register as an organization or individual, pay the
subscription, and receive login credentials by email.

Flow (two public steps):
1. `signup` — creates the owner (PENDING) + tenant + a subscription invoice
   (QPay; mock provider in dev). Nothing is active yet.
2. `confirm_payment` — verifies the payment with the provider; on success
   activates the owner/tenant/subscription, provisions the tenant-admin
   (TENANT_SUPER_ADMIN) login, and emails the credentials + system link to the
   registration email. The password never appears in a production response.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email import send_email
from app.modules.onboarding.schemas import (
    ConfirmSignupResponse,
    DevCredentials,
    SignupRequest,
    SignupResponse,
)
from app.modules.platform import service as platform_service
from app.modules.platform.models import Owner, TenantAccount
from app.modules.platform.schemas import OwnerCreate
from app.modules.subscriptions import repository as subs_repo
from app.modules.subscriptions import service as subs_service
from app.repositories import user as user_repo

_CREDENTIALS_SUBJECT = "Your Hotel Platform account"
_CREDENTIALS_BODY = """Welcome to Hotel Platform!

Your registration is complete and your subscription is active.

Sign in here:  {link}
Login email:   {email}
Password:      {password}

For security, change this password right after your first sign-in
(use "Forgot password" on the sign-in page — a verification code
will be sent to this email address).

— Hotel Platform
"""


def signup(db: Session, payload: SignupRequest) -> SignupResponse:
    email = payload.email.lower()
    # One account per email, across logins and owners alike.
    if user_repo.get_by_email(db, email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use")
    existing_owner = db.execute(
        select(Owner).where(Owner.email == email, Owner.deleted_at.is_(None))
    ).scalar_one_or_none()
    if existing_owner is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A registration with this email already exists"
        )

    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type=payload.owner_type,
            organization_name=payload.organization_name,
            individual_full_name=payload.individual_full_name,
            registration_number=payload.registration_number,
            phone=payload.phone,
            email=email,
        ),
    )
    invoice = subs_service.create_subscription(db, owner.tenant_account.id, payload.plan_months)
    qpay = invoice.qpay_invoice
    return SignupResponse(
        invoice_id=invoice.id,
        amount=invoice.amount,
        currency=invoice.currency,
        plan_name=invoice.subscription.plan.name,
        qr_text=qpay.qr_text if qpay else None,
        deeplink=qpay.deeplink if qpay else None,
    )


def confirm_payment(db: Session, invoice_id: uuid.UUID) -> ConfirmSignupResponse:
    invoice = subs_repo.get_invoice(db, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    # Verify with the provider and activate the subscription (409 if already
    # paid, 402 if the provider says unpaid).
    subscription = subs_service.confirm_payment_mock(db, invoice_id)

    tenant = db.get(TenantAccount, subscription.tenant_id)
    assert tenant is not None
    owner = db.get(Owner, tenant.owner_id)
    assert owner is not None

    platform_service.activate_owner(db, owner.id)
    admin, temp_password = platform_service.provision_tenant_admin(db, owner.id)

    link = f"{settings.PUBLIC_WEB_URL}/login"
    send_email(
        to=admin.email,
        subject=_CREDENTIALS_SUBJECT,
        body=_CREDENTIALS_BODY.format(link=link, email=admin.email, password=temp_password),
    )

    return ConfirmSignupResponse(
        detail="Payment confirmed. Your login details were sent to your email.",
        login_email=admin.email,
        dev_credentials=(
            DevCredentials(email=admin.email, password=temp_password)
            if not settings.is_production
            else None
        ),
    )
