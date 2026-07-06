"""Realm-boundary demonstration routes.

Minimal guarded endpoints proving the realm boundary until the real hotel and
police modules exist. They contain no business logic.
"""
from fastapi import APIRouter, Depends

from app.dependencies.auth import (
    CurrentUser,
    require_hotel_realm,
    require_police_realm,
)

hotel_router = APIRouter(prefix="/hotel", tags=["hotel"])
police_router = APIRouter(prefix="/police", tags=["police"])


@hotel_router.get("/ping")
def hotel_ping(user: CurrentUser = Depends(require_hotel_realm)) -> dict:
    return {"ok": True, "realm": user.realm.value}


@police_router.get("/ping")
def police_ping(user: CurrentUser = Depends(require_police_realm)) -> dict:
    return {"ok": True, "realm": user.realm.value}


# Operational demo route: available only when the tenant subscription is active.
from app.dependencies.subscription import require_active_subscription  # noqa: E402


@hotel_router.get("/operational-ping")
def hotel_operational_ping(
    user: CurrentUser = Depends(require_active_subscription),
) -> dict:
    return {"ok": True, "tenant_id": str(user.tenant_id)}
