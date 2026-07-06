"""Subscription business logic: create (with QPay invoice) and confirm payment."""
from __future__ import annotations

import calendar
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.integrations.qpay import get_qpay_provider
from app.modules.audit import service as audit_service
from app.modules.platform.models import TenantAccount
from app.modules.subscriptions import repository as repo
from app.modules.subscriptions.enums import (
    InvoiceStatus,
    PaymentStatus,
    QPayInvoiceStatus,
    SubscriptionStatus,
)
from app.modules.subscriptions.models import (
    QPayInvoice,
    Subscription,
    SubscriptionInvoice,
    SubscriptionPayment,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def add_months(dt: datetime, months: int) -> datetime:
    """Add whole months, clamping the day to the target month's length."""
    m = dt.month - 1 + months
    year = dt.year + m // 12
    month = m % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def _tenant_or_404(db: Session, tenant_id: uuid.UUID) -> TenantAccount:
    tenant = db.get(TenantAccount, tenant_id)
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found"
        )
    return tenant


def create_subscription(
    db: Session, tenant_id: uuid.UUID, plan_months: int,
    actor_user_id: uuid.UUID | None = None,
) -> SubscriptionInvoice:
    """Create a subscription + invoice + a QPay invoice placeholder.

    Returns the invoice (with subscription, plan, and qpay_invoice loaded).
    """
    _tenant_or_404(db, tenant_id)

    plan = repo.get_plan_by_months(db, plan_months)
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No active {plan_months}-month plan configured",
        )

    subscription = Subscription(
        tenant_id=tenant_id,
        plan_id=plan.id,
        status=SubscriptionStatus.PENDING_PAYMENT,
    )
    invoice = SubscriptionInvoice(
        amount=plan.price_amount,
        currency=plan.currency,
        status=InvoiceStatus.PENDING,
    )
    subscription.invoices.append(invoice)
    db.add(subscription)
    db.flush()  # assign ids

    # Provider invoice placeholder (mock). Secrets stay server-side.
    provider = get_qpay_provider()
    result = provider.create_invoice(
        invoice_ref=str(invoice.id),
        amount=float(plan.price_amount),
        description=f"Subscription {plan.code} for tenant {tenant_id}",
    )
    invoice.qpay_invoice = QPayInvoice(
        provider=getattr(provider, "name", "qpay"),
        provider_invoice_id=result.provider_invoice_id,
        qr_text=result.qr_text,
        deeplink=result.deeplink,
        status=QPayInvoiceStatus.CREATED,
    )
    # A pending payment record for this invoice.
    invoice.payments.append(
        SubscriptionPayment(
            provider=getattr(provider, "name", "qpay"),
            amount=plan.price_amount,
            currency=plan.currency,
            status=PaymentStatus.PENDING,
        )
    )

    audit_service.record(
        db, action="subscription.create", actor_user_id=actor_user_id,
        tenant_id=tenant_id, entity_type="subscription", entity_id=subscription.id,
        context={"plan_code": plan.code, "plan_months": plan_months,
                 "amount": float(plan.price_amount), "invoice_id": str(invoice.id)},
    )
    db.commit()
    refreshed = repo.get_invoice(db, invoice.id)
    assert refreshed is not None
    return refreshed


def confirm_payment_mock(
    db: Session, invoice_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
) -> Subscription:
    """Simulate a QPay callback confirming payment, then activate the subscription."""
    invoice = repo.get_invoice(db, invoice_id)
    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found"
        )
    if invoice.status == InvoiceStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Invoice already paid"
        )

    provider = get_qpay_provider()
    qpay = invoice.qpay_invoice
    result = provider.check_payment(qpay.provider_invoice_id)
    if not result.paid:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Payment not completed",
        )

    now = _utcnow()
    # Mark payment + invoice + provider invoice paid.
    payment = invoice.payments[0] if invoice.payments else SubscriptionPayment(
        provider=qpay.provider,
        amount=invoice.amount,
        currency=invoice.currency,
    )
    payment.status = PaymentStatus.PAID
    payment.provider_payment_id = result.provider_payment_id
    payment.paid_at = now
    if payment not in invoice.payments:
        invoice.payments.append(payment)

    invoice.status = InvoiceStatus.PAID
    invoice.paid_at = now
    qpay.status = QPayInvoiceStatus.PAID

    # Activate the subscription and set the period from the plan.
    subscription = invoice.subscription
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.starts_at = now
    subscription.ends_at = add_months(now, subscription.plan.duration_months)

    audit_service.record(
        db, action="subscription.activate", actor_user_id=actor_user_id,
        tenant_id=subscription.tenant_id, entity_type="subscription",
        entity_id=subscription.id,
        context={"invoice_id": str(invoice.id), "status": subscription.status.value},
    )
    db.commit()
    db.refresh(subscription)
    return subscription


def is_subscription_active(subscription: Subscription | None) -> bool:
    """Effective active check: status ACTIVE and not past its end date."""
    if subscription is None:
        return False
    if subscription.status != SubscriptionStatus.ACTIVE:
        return False
    if subscription.ends_at is None:
        return False
    ends_at = subscription.ends_at
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=timezone.utc)
    return ends_at > _utcnow()


def get_status(db: Session, tenant_id: uuid.UUID) -> Subscription | None:
    return repo.get_current_subscription(db, tenant_id)
