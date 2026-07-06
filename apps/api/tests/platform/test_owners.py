"""Main Platform owner/tenant endpoint tests."""
import uuid

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.platform import repository as repo, service
from app.modules.platform.schemas import OwnerCreate
from app.rbac.roles import Role
from app.repositories import user as user_repo

OWNERS = "/api/v1/platform/owners"


def _platform_admin(make_user):
    make_user(Role.PLATFORM_ADMIN, "padmin@example.com")


def test_create_organization_owner(client, make_user):
    _platform_admin(make_user)
    res = client.post(
        OWNERS,
        headers=auth_headers(client, "padmin@example.com"),
        json={
            "owner_type": "organization",
            "organization_name": "Acme Hotels LLC",
            "registration_number": "REG-123",
            "phone": "+97611112222",
            "email": "owner@acme.example",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["owner_type"] == "organization"
    assert body["organization_name"] == "Acme Hotels LLC"
    assert body["individual_full_name"] is None
    assert body["status"] == "pending"
    assert body["tenant_account"]["status"] == "pending"
    assert body["tenant_account"]["owner_id"] == body["id"]


def test_create_individual_owner(client, make_user):
    _platform_admin(make_user)
    res = client.post(
        OWNERS,
        headers=auth_headers(client, "padmin@example.com"),
        json={
            "owner_type": "individual",
            "individual_full_name": "Bat-Erdene Dorj",
            "phone": "+97699998888",
            "email": "bat@example.com",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["owner_type"] == "individual"
    assert body["individual_full_name"] == "Bat-Erdene Dorj"
    assert body["organization_name"] is None
    assert body["tenant_account"] is not None


def test_organization_owner_requires_org_name(client, make_user):
    _platform_admin(make_user)
    res = client.post(
        OWNERS,
        headers=auth_headers(client, "padmin@example.com"),
        json={
            "owner_type": "organization",
            "phone": "+97611112222",
            "email": "owner@acme.example",
        },
    )
    assert res.status_code == 422


def test_individual_owner_requires_full_name(client, make_user):
    _platform_admin(make_user)
    res = client.post(
        OWNERS,
        headers=auth_headers(client, "padmin@example.com"),
        json={
            "owner_type": "individual",
            "phone": "+97611112222",
            "email": "x@example.com",
        },
    )
    assert res.status_code == 422


def test_one_owner_can_have_multiple_hotels_later(client, db, make_user):
    """An owner has one tenant; that tenant is the container for many hotels.

    Hotels are added by a later module, so this verifies the structure is ready:
    one owner -> one tenant account -> a user in that tenant can reference
    multiple hotels with no per-owner cardinality limit.
    """
    owner = service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name="Multi Hotel Group",
            phone="+97600000000",
            email="multi@example.com",
        ),
    )
    owner = service.activate_owner(db, owner.id)
    tenant_id = owner.tenant_account.id
    assert owner.tenant_account.status.value == "active"

    # A reception user scoped to this owner's tenant, assigned to two hotels.
    recep = make_user(Role.RECEPTION, "front@multi.example", tenant_id=tenant_id)
    hotel_a, hotel_b = uuid.uuid4(), uuid.uuid4()
    db.add_all(
        [
            UserHotelAccess(user_id=recep.id, hotel_id=hotel_a),
            UserHotelAccess(user_id=recep.id, hotel_id=hotel_b),
        ]
    )
    db.commit()

    hotel_ids = set(user_repo.list_hotel_ids(db, recep.id))
    assert hotel_ids == {hotel_a, hotel_b}  # one owner's tenant -> multiple hotels


def test_non_platform_user_cannot_create_owner(client, make_user):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=uuid.uuid4())
    res = client.post(
        OWNERS,
        headers=auth_headers(client, "tsa@example.com"),
        json={
            "owner_type": "organization",
            "organization_name": "Sneaky Co",
            "phone": "+97600000000",
            "email": "sneaky@example.com",
        },
    )
    assert res.status_code == 403


def test_unauthenticated_cannot_create_owner(client):
    res = client.post(
        OWNERS,
        json={
            "owner_type": "organization",
            "organization_name": "NoAuth Co",
            "phone": "+97600000000",
            "email": "noauth@example.com",
        },
    )
    assert res.status_code == 401


def test_get_list_activate_suspend_flow(client, make_user):
    _platform_admin(make_user)
    headers = auth_headers(client, "padmin@example.com")
    created = client.post(
        OWNERS,
        headers=headers,
        json={
            "owner_type": "individual",
            "individual_full_name": "Solo Owner",
            "phone": "+97600000001",
            "email": "solo@example.com",
        },
    ).json()
    owner_id = created["id"]

    # get
    got = client.get(f"{OWNERS}/{owner_id}", headers=headers)
    assert got.status_code == 200

    # list
    listed = client.get(OWNERS, headers=headers).json()
    assert listed["total"] >= 1
    assert any(o["id"] == owner_id for o in listed["items"])

    # activate
    activated = client.post(f"{OWNERS}/{owner_id}/activate", headers=headers).json()
    assert activated["status"] == "active"
    assert activated["tenant_account"]["status"] == "active"
    assert activated["tenant_account"]["activated_at"] is not None

    # suspend
    suspended = client.post(f"{OWNERS}/{owner_id}/suspend", headers=headers).json()
    assert suspended["status"] == "suspended"
    assert suspended["tenant_account"]["status"] == "suspended"
    assert suspended["tenant_account"]["suspended_at"] is not None


def test_get_missing_owner_returns_404(client, make_user):
    _platform_admin(make_user)
    res = client.get(
        f"{OWNERS}/{uuid.uuid4()}", headers=auth_headers(client, "padmin@example.com")
    )
    assert res.status_code == 404
