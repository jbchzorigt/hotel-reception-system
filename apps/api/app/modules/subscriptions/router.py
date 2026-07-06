"""Subscription endpoints (Main Platform)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.auth import CurrentUser, get_current_user, require_role
from app.dependencies.database import DbSession
from app.modules.subscriptions import service
from app.modules.subscriptions.schemas import (
    CreateSubscriptionRequest,
    CreateSubscriptionResponse,
    InvoiceOut,
    PlanOut,
    SubscriptionOut,
    SubscriptionStatusResponse,
)
from app.rbac.roles import Role

router = APIRouter(prefix="/platform", tags=["subscriptions"])

_platform_admin = require_role(Role.PLATFORM_ADMIN)


@router.post(
    "/tenants/{tenant_id}/subscriptions",
    response_model=CreateSubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    tenant_id: uuid.UUID,
    payload: CreateSubscriptionRequest,
    db: DbSession,
    user: CurrentUser = Depends(_platform_admin),
) -> CreateSubscriptionResponse:
    invoice = service.create_subscription(db, tenant_id, payload.plan_months, user.id)
    return CreateSubscriptionResponse(
        subscription=SubscriptionOut.model_validate(invoice.subscription),
        invoice=InvoiceOut.model_validate(invoice),
    )


@router.post(
    "/subscription-invoices/{invoice_id}/mock-pay",
    response_model=SubscriptionOut,
)
def mock_pay(
    invoice_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_platform_admin),
) -> SubscriptionOut:
    subscription = service.confirm_payment_mock(db, invoice_id, user.id)
    return SubscriptionOut.model_validate(subscription)


@router.get(
    "/tenants/{tenant_id}/subscription-status",
    response_model=SubscriptionStatusResponse,
)
def subscription_status(
    tenant_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(get_current_user),
) -> SubscriptionStatusResponse:
    # Platform admin sees any tenant; a tenant super admin only its own.
    if user.role == Role.PLATFORM_ADMIN:
        pass
    elif user.role == Role.TENANT_SUPER_ADMIN and user.tenant_id == tenant_id:
        pass
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to view this tenant's subscription",
        )

    sub = service.get_status(db, tenant_id)
    return SubscriptionStatusResponse(
        tenant_id=tenant_id,
        has_subscription=sub is not None,
        status=sub.status if sub else None,
        is_active=service.is_subscription_active(sub),
        starts_at=sub.starts_at if sub else None,
        ends_at=sub.ends_at if sub else None,
        plan=PlanOut.model_validate(sub.plan) if sub else None,
    )
