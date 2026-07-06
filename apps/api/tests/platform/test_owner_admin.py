"""Provisioning an owner's tenant-admin login, then staff creation by that admin."""
from tests.conftest import auth_headers, login
from app.modules.audit.models import AuditLog
from app.rbac.roles import Role

OWNERS = "/api/v1/platform/owners"


def _platform_headers(client, make_user):
    make_user(Role.PLATFORM_ADMIN, "padmin@example.com")
    return auth_headers(client, "padmin@example.com")


def _create_owner(client, headers, email="owner@acme.example"):
    res = client.post(
        OWNERS,
        headers=headers,
        json={"owner_type": "organization", "organization_name": "Acme Hotels",
              "phone": "+97611112222", "email": email},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_provision_admin_returns_tsa_login(client, db, make_user):
    hp = _platform_headers(client, make_user)
    owner_id = _create_owner(client, hp)

    res = client.post(f"{OWNERS}/{owner_id}/admin-user", headers=hp)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["user"]["role"] == "tenant_super_admin"
    assert body["user"]["email"] == "owner@acme.example"
    assert body["temporary_password"]

    # The provisioned login works.
    assert login(client, "owner@acme.example", body["temporary_password"]).status_code == 200
    # Audited.
    assert db.query(AuditLog).filter(AuditLog.action == "owner.admin_provisioned").count() == 1


def test_provisioned_admin_can_create_and_deactivate_staff(client, make_user):
    hp = _platform_headers(client, make_user)
    owner_id = _create_owner(client, hp)
    admin = client.post(f"{OWNERS}/{owner_id}/admin-user", headers=hp).json()
    admin_headers = auth_headers(client, "owner@acme.example", admin["temporary_password"])

    # The tenant admin creates a reception account.
    created = client.post(
        "/api/v1/tenant/users",
        headers=admin_headers,
        json={"email": "recep1@acme.example", "full_name": "Recep One", "role": "reception"},
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["user"]["id"]
    assert created.json()["temporary_password"]

    # And a cleaner account.
    cl = client.post(
        "/api/v1/tenant/users",
        headers=admin_headers,
        json={"email": "cleaner1@acme.example", "full_name": "Cleaner One", "role": "cleaner"},
    )
    assert cl.status_code == 201, cl.text

    # And can deactivate the reception account.
    deact = client.post(f"/api/v1/tenant/users/{user_id}/deactivate", headers=admin_headers)
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False


def test_duplicate_admin_email_conflicts(client, make_user):
    hp = _platform_headers(client, make_user)
    owner_id = _create_owner(client, hp)
    assert client.post(f"{OWNERS}/{owner_id}/admin-user", headers=hp).status_code == 201
    assert client.post(f"{OWNERS}/{owner_id}/admin-user", headers=hp).status_code == 409


def test_non_platform_admin_cannot_provision(client, make_user):
    hp = _platform_headers(client, make_user)
    owner_id = _create_owner(client, hp)
    admin = client.post(f"{OWNERS}/{owner_id}/admin-user", headers=hp).json()
    admin_headers = auth_headers(client, "owner@acme.example", admin["temporary_password"])
    # A tenant super admin is not a platform admin.
    res = client.post(f"{OWNERS}/{owner_id}/admin-user", headers=admin_headers)
    assert res.status_code == 403
