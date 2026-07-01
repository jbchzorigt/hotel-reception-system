"""Data access for the subscription domain."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.subscriptions.models import (
    Subscription,
    SubscriptionInvoice,
    SubscriptionPlan,
)


def get_plan_by_months(db: Session, months: int) -> SubscriptionPlan | None:
    stmt = select(SubscriptionPlan).where(
        SubscriptionPlan.duration_months == months,
        SubscriptionPlan.is_active.is_(True),
    )
    return db.execute(stmt).scalar_one_or_none()


def get_subscription(db: Session, subscription_id: uuid.UUID) -> Subscription | None:
    stmt = (
        select(Subscription)
        .where(Subscription.id == subscription_id, Subscription.deleted_at.is_(None))
        .options(selectinload(Subscription.plan))
    )
    return db.execute(stmt).scalar_one_or_none()


def get_invoice(
    db: Session, invoice_id: uuid.UUID
) -> SubscriptionInvoice | None:
    stmt = (
        select(SubscriptionInvoice)
        .where(SubscriptionInvoice.id == invoice_id)
        .options(
            selectinload(SubscriptionInvoice.qpay_invoice),
            selectinload(SubscriptionInvoice.payments),
            selectinload(SubscriptionInvoice.subscription).selectinload(
                Subscription.plan
            ),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def get_current_subscription(
    db: Session, tenant_id: uuid.UUID
) -> Subscription | None:
    """Most recent subscription for a tenant (by creation)."""
    stmt = (
        select(Subscription)
        .where(
            Subscription.tenant_id == tenant_id,
            Subscription.deleted_at.is_(None),
        )
        .options(selectinload(Subscription.plan))
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none()
