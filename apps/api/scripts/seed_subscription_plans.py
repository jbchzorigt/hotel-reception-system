"""Seed the 3/6/9/12-month subscription plans. Idempotent.

Prices are placeholders (MNT); adjust for production. Run from apps/api:

    python scripts/seed_subscription_plans.py
"""
from __future__ import annotations

import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.modules.subscriptions.models import SubscriptionPlan  # noqa: E402

PLANS = [
    {"code": "3M", "name": "3 Months", "duration_months": 3, "price_amount": Decimal("300000")},
    {"code": "6M", "name": "6 Months", "duration_months": 6, "price_amount": Decimal("550000")},
    {"code": "9M", "name": "9 Months", "duration_months": 9, "price_amount": Decimal("780000")},
    {"code": "12M", "name": "12 Months", "duration_months": 12, "price_amount": Decimal("1000000")},
]


def main() -> int:
    db = SessionLocal()
    created = 0
    try:
        for p in PLANS:
            exists = db.execute(
                select(SubscriptionPlan).where(
                    SubscriptionPlan.duration_months == p["duration_months"]
                )
            ).scalar_one_or_none()
            if exists:
                continue
            db.add(SubscriptionPlan(currency="MNT", is_active=True, **p))
            created += 1
        db.commit()
        print(f"[seed] subscription plans ensured; created {created} new.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
