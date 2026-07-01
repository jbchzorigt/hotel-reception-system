"""Subscription-domain models (Main Platform).

This is the platform subscription payment domain. It is deliberately separate
from hotel guest payments (a later module): different tables, statuses, and
lifecycle. No hotel or police data lives here.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, SoftDeleteModel
from app.models.enums import enum_column
from app.modules.subscriptions.enums import (
    InvoiceStatus,
    PaymentStatus,
    QPayInvoiceStatus,
    SubscriptionStatus,
)


class SubscriptionPlan(BaseModel):
    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    duration_months: Mapped[int] = mapped_column(nullable=False, unique=True)
    price_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="MNT")
    is_active: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default="true"
    )


class Subscription(SoftDeleteModel):
    __tablename__ = "subscriptions"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id"), nullable=False, index=True
    )
    status: Mapped[SubscriptionStatus] = enum_column(
        SubscriptionStatus,
        default=SubscriptionStatus.PENDING_PAYMENT,
        nullable=False,
        length=32,
    )
    starts_at: Mapped[datetime | None] = mapped_column(nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(nullable=True)

    plan: Mapped["SubscriptionPlan"] = relationship()
    invoices: Mapped[list["SubscriptionInvoice"]] = relationship(
        back_populates="subscription",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SubscriptionInvoice(BaseModel):
    __tablename__ = "subscription_invoices"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="MNT")
    status: Mapped[InvoiceStatus] = enum_column(
        InvoiceStatus, default=InvoiceStatus.PENDING, nullable=False, length=16
    )
    paid_at: Mapped[datetime | None] = mapped_column(nullable=True)

    subscription: Mapped["Subscription"] = relationship(back_populates="invoices")
    qpay_invoice: Mapped["QPayInvoice"] = relationship(
        back_populates="invoice",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    payments: Mapped[list["SubscriptionPayment"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class QPayInvoice(BaseModel):
    __tablename__ = "qpay_invoices"

    subscription_invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_invoices.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    # The provider's invoice identifier (QPay invoice_id). Stored, never a secret.
    provider_invoice_id: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )
    qr_text: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    deeplink: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    status: Mapped[QPayInvoiceStatus] = enum_column(
        QPayInvoiceStatus,
        default=QPayInvoiceStatus.CREATED,
        nullable=False,
        length=16,
    )

    invoice: Mapped["SubscriptionInvoice"] = relationship(
        back_populates="qpay_invoice"
    )


class SubscriptionPayment(BaseModel):
    __tablename__ = "subscription_payments"

    subscription_invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="MNT")
    status: Mapped[PaymentStatus] = enum_column(
        PaymentStatus, default=PaymentStatus.PENDING, nullable=False, length=16
    )
    paid_at: Mapped[datetime | None] = mapped_column(nullable=True)

    invoice: Mapped["SubscriptionInvoice"] = relationship(back_populates="payments")
