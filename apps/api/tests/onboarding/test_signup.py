"""Public self-signup: register → pay → credentials emailed → sign in."""
from decimal import Decimal

import pytest

from app.core import email as email_core
from app.modules.audit.models import AuditLog
from app.modules.subscriptions.models import SubscriptionPlan
from tests.conftest import login

SIGNUP = "/api/v1/public/signup"


@pytest.fixture(autouse=True)
def _plans_and_clean_outbox(db):
    db.add(
        SubscriptionPlan(
            code="3M", name="3 Months", duration_months=3,
            price_amount=Decimal("300000"), currency="MNT", is_active=True,
        )
    )
    db.commit()
    email_core.outbox.clear()
    yield
    email_core.outbox.clear()


def _signup(client, **overrides):
    payload = {
        "owner_type": "organization",
        "organization_name": "Selfserve Hotels LLC",
        "phone": "+97688990011",
        "email": "selfserve@example.com",
        "plan_months": 3,
        **overrides,
    }
    return client.post(SIGNUP, json=payload)


def test_signup_creates_pending_owner_and_invoice(client):
    res = _signup(client)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["amount"] == "300000.00"
    assert body["plan_name"] == "3 Months"
    assert body["qr_text"]  # mock QPay invoice to pay
    # Nothing sent yet — payment hasn't been confirmed.
    assert email_core.outbox == []


def test_confirm_payment_activates_and_emails_credentials(client, db):
    invoice_id = _signup(client).json()["invoice_id"]

    res = client.post(f"{SIGNUP}/{invoice_id}/confirm-payment")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["login_email"] == "selfserve@example.com"
    creds = body["dev_credentials"]  # non-production convenience
    assert creds and creds["password"]

    # The credentials email went to the registration address with a login link.
    assert len(email_core.outbox) == 1
    mail = email_core.outbox[0]
    assert mail.to == "selfserve@example.com"
    assert creds["password"] in mail.body
    assert "/login" in mail.body

    # The emailed credentials actually work, as a TENANT_SUPER_ADMIN.
    login_res = login(client, "selfserve@example.com", creds["password"])
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["role"] == "tenant_super_admin"

    # Subscription is active for the tenant.
    sub_status = client.get(
        f"/api/v1/platform/tenants/{me['tenant_id']}/subscription-status",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert sub_status["is_active"] is True

    # Lifecycle audited (subscription.activate + owner.activate + provisioning).
    actions = {a.action for a in db.query(AuditLog).all()}
    assert {"subscription.activate", "owner.activate", "owner.admin_provisioned"} <= actions


def test_confirm_twice_conflicts(client):
    invoice_id = _signup(client).json()["invoice_id"]
    assert client.post(f"{SIGNUP}/{invoice_id}/confirm-payment").status_code == 200
    assert client.post(f"{SIGNUP}/{invoice_id}/confirm-payment").status_code == 409


def test_duplicate_email_rejected(client):
    assert _signup(client).status_code == 201
    assert _signup(client).status_code == 409


def test_individual_requires_full_name(client):
    res = _signup(client, owner_type="individual", organization_name=None)
    assert res.status_code == 422
    res = _signup(
        client, owner_type="individual", organization_name=None,
        individual_full_name="Bold Bat", email="bold-self@example.com",
    )
    assert res.status_code == 201
