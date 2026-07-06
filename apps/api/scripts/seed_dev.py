"""Seed a ready-to-use hotel for local development. Idempotent.

Creates an active owner/tenant, one hotel with room types + rooms, a RECEPTION
user assigned to that hotel, an ADMIN user (tenant-wide, for reports/dashboard),
and a few minibar items. Prints the hotel id and logins so the frontend can be
exercised end to end.

    python scripts/seed_dev.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import User, UserHotelAccess  # noqa: E402
from app.modules.hotels.models import Hotel  # noqa: E402
from app.modules.minibar.models import MinibarItem, MinibarStock  # noqa: E402
from app.modules.platform import service as platform_service  # noqa: E402
from app.modules.platform.schemas import OwnerCreate  # noqa: E402
from app.modules.rooms.models import Room, RoomType  # noqa: E402
from app.rbac.roles import Role  # noqa: E402
from app.repositories import user as user_repo  # noqa: E402

PASSWORD = os.environ.get("SEED_PASSWORD", "Passw0rd!secure")
RECEPTION_EMAIL = "reception@example.com"
ADMIN_EMAIL = "admin@example.com"
CLEANER_EMAIL = "cleaner@example.com"
TSA_EMAIL = "owner@example.com"  # the owner's tenant-admin login (manages staff)
OWNER_EMAIL = "dev-owner@example.com"


def _ensure_hotel(db):
    """Return (tenant_id, hotel) — creating the owner/tenant/hotel/rooms once."""
    existing = db.query(Hotel).filter_by(name="Dev Grand Hotel").first()
    if existing is not None:
        return existing.tenant_id, existing

    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name="Dev Hotel Group",
            phone="+97611000000",
            email=OWNER_EMAIL,
        ),
    )
    platform_service.activate_owner(db, owner.id)
    tenant_id = owner.tenant_account.id

    hotel = Hotel(tenant_id=tenant_id, owner_id=owner.id, name="Dev Grand Hotel")
    db.add(hotel)
    db.commit()
    db.refresh(hotel)

    standard = RoomType(hotel_id=hotel.id, name="Standard", base_price=120000)
    deluxe = RoomType(hotel_id=hotel.id, name="Deluxe", base_price=200000)
    db.add_all([standard, deluxe])
    db.commit()
    db.refresh(standard)
    db.refresh(deluxe)

    rooms = []
    for floor in (1, 2):
        for n in range(1, 5):
            rt = standard if n <= 3 else deluxe
            rooms.append(
                Room(hotel_id=hotel.id, room_type_id=rt.id, room_number=f"{floor}0{n}", floor=floor)
            )
    db.add_all(rooms)

    db.commit()
    return tenant_id, hotel


def _ensure_minibar_items(db, tenant_id, hotel_id) -> None:
    if db.query(MinibarItem).filter_by(hotel_id=hotel_id).first() is not None:
        return
    for name, price in [("Water 0.5L", 3000), ("Coca-Cola", 4500), ("Snickers", 5000), ("Beer", 8000)]:
        item = MinibarItem(tenant_id=tenant_id, hotel_id=hotel_id, name=name, price=price)
        db.add(item)
        db.flush()
        db.add(MinibarStock(tenant_id=tenant_id, hotel_id=hotel_id, item_id=item.id, quantity=24))
    db.commit()


def _ensure_user(db, *, email, full_name, role, tenant_id, hotel_id=None) -> bool:
    if user_repo.get_by_email(db, email) is not None:
        return False
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password(PASSWORD),
        role=role,
        tenant_id=tenant_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    if hotel_id is not None:
        db.add(UserHotelAccess(user_id=user.id, hotel_id=hotel_id))
        db.commit()
    return True


def main() -> int:
    db = SessionLocal()
    try:
        tenant_id, hotel = _ensure_hotel(db)
        _ensure_minibar_items(db, tenant_id, hotel.id)
        _ensure_user(
            db, email=RECEPTION_EMAIL, full_name="Front Desk",
            role=Role.RECEPTION, tenant_id=tenant_id, hotel_id=hotel.id,
        )
        # TSA is the owner's tenant admin — tenant-wide; manages rooms/minibar/staff.
        _ensure_user(
            db, email=TSA_EMAIL, full_name="Hotel Owner",
            role=Role.TENANT_SUPER_ADMIN, tenant_id=tenant_id,
        )
        # ADMIN is tenant-wide (sees all hotels + financial reports); no per-hotel row.
        _ensure_user(
            db, email=ADMIN_EMAIL, full_name="Hotel Admin",
            role=Role.ADMIN, tenant_id=tenant_id,
        )
        _ensure_user(
            db, email=CLEANER_EMAIL, full_name="Housekeeping",
            role=Role.CLEANER, tenant_id=tenant_id, hotel_id=hotel.id,
        )
        # Police realm users (no tenant — the isolated national portal).
        _ensure_user(
            db, email="police@example.com", full_name="Police Admin",
            role=Role.POLICE_ADMIN, tenant_id=None,
        )
        _ensure_user(
            db, email="officer@example.com", full_name="Police Officer",
            role=Role.POLICE_OFFICER, tenant_id=None,
        )

        print("=" * 60)
        print(f"[seed] Dev hotel ready · hotel_id: {hotel.id}")
        print(f"       owner/TSA : {TSA_EMAIL} / {PASSWORD}  (rooms, minibar, staff)")
        print(f"       reception : {RECEPTION_EMAIL} / {PASSWORD}")
        print(f"       admin     : {ADMIN_EMAIL} / {PASSWORD}  (reports + dashboard)")
        print(f"       cleaner   : {CLEANER_EMAIL} / {PASSWORD}  (housekeeping)")
        print(f"       police    : police@example.com / {PASSWORD}  (isolated realm)")
        print(f"       officer   : officer@example.com / {PASSWORD}")
        print("=" * 60)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
