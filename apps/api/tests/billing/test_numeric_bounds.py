"""L2 — over-large numeric amounts are rejected at validation (422), not 500."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.modules.billing.schemas import PaymentCreate
from app.modules.minibar.schemas import MinibarItemCreate
from app.modules.billing.enums import GuestPaymentMethod

# Just past Numeric(12, 2): would overflow the DB column.
OVER = "10000000000.00"


def test_payment_amount_over_bound_rejected():
    with pytest.raises(ValidationError):
        PaymentCreate(method=GuestPaymentMethod.CASH, amount=OVER)


def test_payment_amount_at_bound_accepted():
    p = PaymentCreate(method=GuestPaymentMethod.CASH, amount="9999999999.99")
    assert str(p.amount) == "9999999999.99"


def test_minibar_price_over_bound_rejected():
    with pytest.raises(ValidationError):
        MinibarItemCreate(name="Water", price=OVER)


def test_minibar_quantity_over_bound_rejected():
    with pytest.raises(ValidationError):
        MinibarItemCreate(name="Water", price="1.00", stock_quantity=10_000_000)
