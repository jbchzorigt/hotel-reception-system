"""API v1 router aggregation."""
from fastapi import APIRouter
from sqlalchemy import text

from app.api.v1.realm_checks import hotel_router, police_router
from app.core.config import settings
from app.core.database import engine
from app.core.logging import get_logger
from app.modules.auth.router import router as auth_router
from app.modules.onboarding.router import router as onboarding_router
from app.modules.hotels.router import router as hotels_router
from app.modules.rooms.router import router as rooms_router
from app.modules.guests.router import router as guests_router
from app.modules.shifts.router import router as shifts_router
from app.modules.billing.router import router as billing_router
from app.modules.minibar.router import router as minibar_router
from app.modules.housekeeping.router import router as housekeeping_router
from app.modules.police.router import router as police_module_router
from app.modules.reports.router import router as reports_router
from app.modules.tenant_users.router import router as tenant_users_router
from app.modules.platform.router import router as platform_router
from app.modules.subscriptions.router import router as subscriptions_router

logger = get_logger("app.api.health")

api_router = APIRouter()


def _check_database() -> str:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "up"
    except Exception as exc:  # noqa: BLE001 - report, don't crash health
        logger.warning("Database health check failed: %s", exc.__class__.__name__)
        return "down"


@api_router.get("/health", tags=["meta"])
def health() -> dict:
    db_status = _check_database()
    return {
        "status": "ok" if db_status == "up" else "degraded",
        "service": settings.APP_NAME,
        "version": "0.1.0",
        "env": settings.APP_ENV,
        "dependencies": {"database": db_status},
    }


api_router.include_router(auth_router)
api_router.include_router(onboarding_router)
api_router.include_router(platform_router)
api_router.include_router(subscriptions_router)
api_router.include_router(hotels_router)
api_router.include_router(rooms_router)
api_router.include_router(guests_router)
api_router.include_router(shifts_router)
api_router.include_router(billing_router)
api_router.include_router(minibar_router)
api_router.include_router(housekeeping_router)
api_router.include_router(police_module_router)
api_router.include_router(reports_router)
api_router.include_router(tenant_users_router)
api_router.include_router(hotel_router)
api_router.include_router(police_router)
