"""QPay provider interface.

The application depends on this interface, never on a concrete provider. The
mock provider is used until real QPay is wired. Provider credentials
(`QPAY_CLIENT_SECRET`) are read from the environment only and are never returned
to callers or the frontend.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class QPayInvoiceResult:
    provider_invoice_id: str
    qr_text: str | None = None
    qr_image: str | None = None
    deeplink: str | None = None


@dataclass(frozen=True)
class QPayPaymentResult:
    provider_invoice_id: str
    paid: bool
    provider_payment_id: str | None = None
    amount: float | None = None


class QPayProvider(Protocol):
    """Payment provider abstraction (subscription domain only)."""

    def create_invoice(
        self, *, invoice_ref: str, amount: float, description: str
    ) -> QPayInvoiceResult:
        ...

    def check_payment(self, provider_invoice_id: str) -> QPayPaymentResult:
        ...
