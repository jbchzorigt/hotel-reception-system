"""QPay provider factory."""
from __future__ import annotations

from app.core.config import settings
from app.integrations.qpay.base import (
    QPayInvoiceResult,
    QPayPaymentResult,
    QPayProvider,
)
from app.integrations.qpay.mock import MockQPayProvider

__all__ = [
    "QPayProvider",
    "QPayInvoiceResult",
    "QPayPaymentResult",
    "get_qpay_provider",
]


def get_qpay_provider() -> QPayProvider:
    """Return the configured provider. Only the mock is implemented so far."""
    provider = settings.QPAY_PROVIDER.lower()
    if provider == "mock":
        return MockQPayProvider()
    # A real provider would be constructed here from env-only credentials.
    raise NotImplementedError(
        f"QPay provider '{provider}' is not implemented; set QPAY_PROVIDER=mock"
    )
