"""Shared numeric bounds for request schemas.

Money columns are `Numeric(12, 2)`, so anything at or above 10^10 overflows at the
DB and would surface as a 500. Bounding the schema turns that into a clean 422
(see docs/security-review.md L2). Quantities get a sane cap for the same reason.
"""
from __future__ import annotations

from decimal import Decimal

# Largest value that fits in Numeric(12, 2).
MAX_MONEY_AMOUNT = Decimal("9999999999.99")

# Upper bound for item counts (stock, consumption, missing reports).
MAX_QUANTITY = 1_000_000
