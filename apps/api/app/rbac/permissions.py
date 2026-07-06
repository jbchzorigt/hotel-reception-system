"""Permission constants and the role -> permissions mapping.

Permissions are string constants (namespaced `domain:action`). Endpoints declare
the permission they need via `require_permission(...)`. The mapping below is the
single source of truth and mirrors docs/permissions.md.
"""
from __future__ import annotations

from app.core.enums import BaseEnum
from app.rbac.roles import Role


class Permission(BaseEnum):
    # Platform
    TENANT_MANAGE = "tenant:manage"
    SUBSCRIPTION_VIEW = "subscription:view"
    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    HOTEL_ASSIGN = "hotel:assign"
    # Hotel operations
    HOTEL_CREATE = "hotel:create"
    HOTEL_READ = "hotel:read"
    HOTEL_MANAGE = "hotel:manage"
    ROOM_MANAGE = "room:manage"
    ROOM_READ = "room:read"
    MINIBAR_MANAGE = "minibar:manage"
    MINIBAR_CONSUME = "minibar:consume"
    MINIBAR_CHECK = "minibar:check"
    MINIBAR_VIEW = "minibar:view"
    REPORT_VIEW = "report:view"
    REPORT_OPERATIONAL = "report:operational"
    GUEST_REGISTER = "guest:register"
    GUEST_VIEW = "guest:view"
    CHECKIN_MANAGE = "checkin:manage"
    CHECKOUT_MANAGE = "checkout:manage"
    PAYMENT_RECEIVE = "payment:receive"
    PAYMENT_VIEW = "payment:view"
    PAYMENT_CORRECT = "payment:correct"
    SHIFT_MANAGE = "shift:manage"
    SHIFT_APPROVE = "shift:approve"
    SHIFT_VIEW = "shift:view"
    CLEANING_ASSIGN = "cleaning:assign"
    CLEANING_PERFORM = "cleaning:perform"
    # Police
    POLICE_WATCHLIST_MANAGE = "police:watchlist:manage"
    POLICE_ALERT_VIEW = "police:alert:view"
    POLICE_ALERT_RESOLVE = "police:alert:resolve"
    # Mass-PII view: the nationwide registration feed. Police ADMIN only.
    POLICE_REGISTRATION_VIEW = "police:registration:view"
    # System (intentionally minimal — no sensitive business data)
    SYSTEM_HEALTH_VIEW = "system:health:view"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.PLATFORM_ADMIN: frozenset(
        {
            Permission.TENANT_MANAGE,
            Permission.SUBSCRIPTION_VIEW,
            Permission.USER_READ,
        }
    ),
    # System admin operates infrastructure only; no guest/police/report data.
    Role.SYSTEM_ADMIN: frozenset({Permission.SYSTEM_HEALTH_VIEW}),
    Role.TENANT_SUPER_ADMIN: frozenset(
        {
            Permission.USER_CREATE,
            Permission.USER_READ,
            Permission.HOTEL_ASSIGN,
            Permission.HOTEL_CREATE,
            Permission.HOTEL_MANAGE,
            Permission.HOTEL_READ,
            Permission.REPORT_VIEW,
            Permission.REPORT_OPERATIONAL,
            Permission.ROOM_MANAGE,
            Permission.ROOM_READ,
            Permission.GUEST_VIEW,
            Permission.SUBSCRIPTION_VIEW,
            Permission.SHIFT_APPROVE,
            Permission.SHIFT_VIEW,
            Permission.PAYMENT_VIEW,
            Permission.MINIBAR_MANAGE,
            Permission.MINIBAR_CONSUME,
            Permission.MINIBAR_CHECK,
            Permission.MINIBAR_VIEW,
        }
    ),
    Role.ADMIN: frozenset(
        {
            Permission.REPORT_VIEW,
            Permission.REPORT_OPERATIONAL,
            Permission.GUEST_VIEW,
            Permission.USER_READ,
            Permission.HOTEL_READ,
            Permission.ROOM_READ,
            Permission.SHIFT_APPROVE,
            Permission.SHIFT_VIEW,
            Permission.PAYMENT_VIEW,
            Permission.MINIBAR_VIEW,
        }
    ),
    Role.MANAGER: frozenset(
        {
            Permission.HOTEL_MANAGE,
            Permission.HOTEL_READ,
            Permission.REPORT_OPERATIONAL,
            Permission.ROOM_MANAGE,
            Permission.ROOM_READ,
            Permission.GUEST_VIEW,
            Permission.CHECKOUT_MANAGE,
            Permission.MINIBAR_MANAGE,
            Permission.CLEANING_ASSIGN,
            Permission.SHIFT_APPROVE,
            Permission.SHIFT_VIEW,
            Permission.PAYMENT_VIEW,
            Permission.PAYMENT_CORRECT,
            Permission.MINIBAR_CONSUME,
            Permission.MINIBAR_CHECK,
            Permission.MINIBAR_VIEW,
        }
    ),
    Role.RECEPTION: frozenset(
        {
            Permission.HOTEL_READ,
            Permission.ROOM_READ,
            Permission.GUEST_REGISTER,
            Permission.GUEST_VIEW,
            Permission.CHECKIN_MANAGE,
            Permission.CHECKOUT_MANAGE,
            Permission.PAYMENT_RECEIVE,
            Permission.PAYMENT_VIEW,
            Permission.MINIBAR_CONSUME,
            Permission.MINIBAR_CHECK,
            Permission.MINIBAR_VIEW,
            Permission.SHIFT_MANAGE,
            Permission.SHIFT_VIEW,
        }
    ),
    Role.CLEANER: frozenset(
        {
            Permission.HOTEL_READ,
            Permission.ROOM_READ,
            Permission.CLEANING_PERFORM,
            Permission.MINIBAR_CHECK,
            Permission.MINIBAR_VIEW,
        }
    ),
    Role.POLICE_ADMIN: frozenset(
        {
            Permission.POLICE_WATCHLIST_MANAGE,
            Permission.POLICE_ALERT_VIEW,
            Permission.POLICE_ALERT_RESOLVE,
            Permission.POLICE_REGISTRATION_VIEW,
            Permission.USER_CREATE,
            Permission.USER_READ,
        }
    ),
    Role.POLICE_OFFICER: frozenset(
        {
            Permission.POLICE_WATCHLIST_MANAGE,
            Permission.POLICE_ALERT_VIEW,
            Permission.POLICE_ALERT_RESOLVE,
        }
    ),
}


def permissions_for(role: Role) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())
