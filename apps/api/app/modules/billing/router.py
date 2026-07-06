"""Hotel guest payment endpoints.

PAYMENT_RECEIVE (RECEPTION) creates payments; PAYMENT_VIEW (RECEPTION, MANAGER,
ADMIN, TSA) views invoices and payment reports; PAYMENT_CORRECT (MANAGER)
corrects a payment (audited). Cleaner has none; police/platform are out of realm.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import CurrentUser, require_permission
from app.dependencies.database import DbSession
from app.modules.billing import service
from app.modules.billing.schemas import (
    InvoiceDetail,
    InvoiceListResponse,
    PaymentCorrect,
    PaymentCreate,
    PaymentListResponse,
    PaymentOut,
)
from app.rbac.permissions import Permission

router = APIRouter(tags=["payments"])

_can_receive = require_permission(Permission.PAYMENT_RECEIVE)
_can_view = require_permission(Permission.PAYMENT_VIEW)
_can_correct = require_permission(Permission.PAYMENT_CORRECT)


@router.post(
    "/invoices/{invoice_id}/payments",
    response_model=PaymentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_payment(
    invoice_id: uuid.UUID,
    payload: PaymentCreate,
    db: DbSession,
    user: CurrentUser = Depends(_can_receive),
) -> PaymentOut:
    return service.create_payment(db, user, invoice_id, payload)


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetail)
def get_invoice(
    invoice_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> InvoiceDetail:
    return service.get_invoice(db, user, invoice_id)


@router.get("/hotels/{hotel_id}/invoices", response_model=InvoiceListResponse)
def list_invoices(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> InvoiceListResponse:
    """All invoices for a hotel (newest first) — unpaid ones await settlement."""
    invoices = service.list_hotel_invoices(db, user, hotel_id)
    return InvoiceListResponse(items=invoices, total=len(invoices))


@router.get("/hotels/{hotel_id}/payments", response_model=PaymentListResponse)
def list_payments(
    hotel_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser = Depends(_can_view),
) -> PaymentListResponse:
    payments = service.list_hotel_payments(db, user, hotel_id)
    return PaymentListResponse(items=payments, total=len(payments))


@router.patch("/payments/{payment_id}/correct", response_model=PaymentOut)
def correct_payment(
    payment_id: uuid.UUID,
    payload: PaymentCorrect,
    db: DbSession,
    user: CurrentUser = Depends(_can_correct),
) -> PaymentOut:
    return service.correct_payment(db, user, payment_id, payload)
