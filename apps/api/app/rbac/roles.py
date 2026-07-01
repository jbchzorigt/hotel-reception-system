"""Roles and realms.

Every role belongs to exactly one realm. Realms are the hard trust boundary:
hotel tokens cannot reach police APIs and vice versa. Platform roles operate on
the platform plane (owners, tenants, subscriptions), not hotel or police data.
"""
from __future__ import annotations

from app.core.enums import BaseEnum


class Realm(BaseEnum):
    PLATFORM = "platform"
    HOTEL = "hotel"
    POLICE = "police"


class Role(BaseEnum):
    # Platform realm
    PLATFORM_ADMIN = "platform_admin"
    SYSTEM_ADMIN = "system_admin"
    # Hotel realm (RCSYSTEM)
    TENANT_SUPER_ADMIN = "tenant_super_admin"
    ADMIN = "admin"
    MANAGER = "manager"
    RECEPTION = "reception"
    CLEANER = "cleaner"
    # Police realm
    POLICE_ADMIN = "police_admin"
    POLICE_OFFICER = "police_officer"


ROLE_REALM: dict[Role, Realm] = {
    Role.PLATFORM_ADMIN: Realm.PLATFORM,
    Role.SYSTEM_ADMIN: Realm.PLATFORM,
    Role.TENANT_SUPER_ADMIN: Realm.HOTEL,
    Role.ADMIN: Realm.HOTEL,
    Role.MANAGER: Realm.HOTEL,
    Role.RECEPTION: Realm.HOTEL,
    Role.CLEANER: Realm.HOTEL,
    Role.POLICE_ADMIN: Realm.POLICE,
    Role.POLICE_OFFICER: Realm.POLICE,
}

# Roles that are scoped to a tenant and therefore require a tenant_id.
TENANT_SCOPED_ROLES: frozenset[Role] = frozenset(
    {
        Role.TENANT_SUPER_ADMIN,
        Role.ADMIN,
        Role.MANAGER,
        Role.RECEPTION,
        Role.CLEANER,
    }
)

# Hotel roles with tenant-wide hotel visibility (no per-hotel assignment needed).
TENANT_WIDE_HOTEL_ROLES: frozenset[Role] = frozenset(
    {Role.TENANT_SUPER_ADMIN, Role.ADMIN}
)


def realm_for(role: Role) -> Realm:
    return ROLE_REALM[role]
