"""ХУР citizen lookup: registry number → name auto-fill (mock provider)."""
import pytest

from tests.conftest import auth_headers
from app.modules.audit.models import AuditLog
from app.rbac.roles import Role

LOOKUP = "/api/v1/citizens/lookup"


@pytest.fixture()
def reception(db, make_user, client):
    make_user(Role.RECEPTION, "recep@example.com")
    return auth_headers(client, "recep@example.com")


def test_lookup_returns_deterministic_name(client, db, reception):
    res = client.get(f"{LOOKUP}?registry_number=УК99112233", headers=reception)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["found"] is True
    assert body["last_name"] and body["first_name"]

    # Same registry → same person (deterministic mock).
    again = client.get(f"{LOOKUP}?registry_number=ук99112233", headers=reception)  # normalized
    assert again.json() == body

    # Every state-data lookup is audited, masked only.
    row = db.query(AuditLog).filter(AuditLog.action == "citizen.lookup").first()
    assert row is not None
    assert "УК99112233" not in str(row.context)


def test_lookup_not_found_falls_back(client, reception):
    res = client.get(f"{LOOKUP}?registry_number=AA11223300", headers=reception)  # ends in 00
    assert res.status_code == 200
    body = res.json()
    assert body["found"] is False
    assert body["last_name"] is None


def test_lookup_requires_guest_register_permission(client, db, make_user):
    make_user(Role.CLEANER, "cl@example.com")
    hc = auth_headers(client, "cl@example.com")
    assert client.get(f"{LOOKUP}?registry_number=УК99112233", headers=hc).status_code == 403
