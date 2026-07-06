"""Subscription module tests (mock QPay)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from tests.conftest import auth_headers
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.subscriptions import repository as sub_repo
from app.modules.subscriptions.models import SubscriptionPlan
from app.rbac.roles import Role

PLANS = [(3, "3M", 300000), (6, "6M", 550000), (9, "9M", 780000), (12, "12M", 1000000)]


@pytest.fixture()
def seed_plans(db):
    for months, code, price in PLANS:
        db.add(
            SubscriptionPlan(
                code=code,
                name=f"{months} Months",
                duration_months=months,
                price_amount=Decimal(price),
                currency="MNT",
                is_active=True,
            )
        )
    db.commit()


@pytest.fixture()
def tenant_id(db):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name="Sub Test Co",
            phone="+97600000000",
            email="subtest@example.com",
        ),
    )
    return owner.tenant_account.id


@pytest.fixture()
def admin_headers(client, make_user):
    make_user(Role.PLATFORM_ADMIN, "padmin@example.com")
    return auth_headers(client, "padmin@example.com")


def _create(client, headers, tenant_id, months):
    return client.post(
        f"/api/v1/platform/tenants/{tenant_id}/subscriptions",
        headers=headers,
        json={"plan_months": months},
    )


def test_create_3_month_subscription(client, seed_plans, tenant_id, admin_headers):
    res = _create(client, admin_headers, tenant_id, 3)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["subscription"]["status"] == "pending_payment"
    assert body["subscription"]["plan"]["duration_months"] == 3
    assert float(body["invoice"]["amount"]) == 300000.0
    qp = body["invoice"]["qpay_invoice"]
    assert qp["provider_invoice_id"].startswith("MOCK-INV-")
    assert qp["status"] == "created"
    # provider secret must never appear
    assert "client_secret" not in res.text
    assert "secret" not in res.text.lower()


def test_create_6_month_subscription(client, seed_plans, tenant_id, admin_headers):
    res = _create(client, admin_headers, tenant_id, 6)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["subscription"]["plan"]["duration_months"] == 6
    assert float(body["invoice"]["amount"]) == 550000.0


def test_invalid_plan_months_rejected(client, seed_plans, tenant_id, admin_headers):
    res = _create(client, admin_headers, tenant_id, 5)
    assert res.status_code == 422


def test_non_platform_admin_cannot_create(client, seed_plans, tenant_id, make_user):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_id)
    res = _create(client, auth_headers(client, "tsa@example.com"), tenant_id, 3)
    assert res.status_code == 403


def test_payment_activates_subscription(
    client, seed_plans, tenant_id, admin_headers
):
    created = _create(client, admin_headers, tenant_id, 3).json()
    invoice_id = created["invoice"]["id"]

    paid = client.post(
        f"/api/v1/platform/subscription-invoices/{invoice_id}/mock-pay",
        headers=admin_headers,
    )
    assert paid.status_code == 200, paid.text
    sub = paid.json()
    assert sub["status"] == "active"
    assert sub["starts_at"] is not None
    assert sub["ends_at"] is not None
    starts = datetime.fromisoformat(sub["starts_at"])
    ends = datetime.fromisoformat(sub["ends_at"])
    assert ends > starts

    # status endpoint reflects active
    status_res = client.get(
        f"/api/v1/platform/tenants/{tenant_id}/subscription-status",
        headers=admin_headers,
    )
    assert status_res.status_code == 200
    assert status_res.json()["is_active"] is True


def test_double_payment_conflicts(client, seed_plans, tenant_id, admin_headers):
    invoice_id = _create(client, admin_headers, tenant_id, 3).json()["invoice"]["id"]
    url = f"/api/v1/platform/subscription-invoices/{invoice_id}/mock-pay"
    assert client.post(url, headers=admin_headers).status_code == 200
    assert client.post(url, headers=admin_headers).status_code == 409


def test_active_subscription_allows_operations(
    client, seed_plans, tenant_id, admin_headers, make_user
):
    invoice_id = _create(client, admin_headers, tenant_id, 3).json()["invoice"]["id"]
    client.post(
        f"/api/v1/platform/subscription-invoices/{invoice_id}/mock-pay",
        headers=admin_headers,
    )
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=tenant_id)
    res = client.get(
        "/api/v1/hotel/operational-ping",
        headers=auth_headers(client, "recep@example.com"),
    )
    assert res.status_code == 200


def test_expired_subscription_blocks_operations(
    client, db, seed_plans, tenant_id, admin_headers, make_user
):
    invoice_id = _create(client, admin_headers, tenant_id, 3).json()["invoice"]["id"]
    client.post(
        f"/api/v1/platform/subscription-invoices/{invoice_id}/mock-pay",
        headers=admin_headers,
    )
    # Force the subscription past its end date.
    sub = sub_repo.get_current_subscription(db, tenant_id)
    sub.ends_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.add(sub)
    db.commit()

    make_user(Role.RECEPTION, "recep@example.com", tenant_id=tenant_id)
    res = client.get(
        "/api/v1/hotel/operational-ping",
        headers=auth_headers(client, "recep@example.com"),
    )
    assert res.status_code == 403
