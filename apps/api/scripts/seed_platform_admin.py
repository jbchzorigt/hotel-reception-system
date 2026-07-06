"""Seed an initial PLATFORM_ADMIN user. Idempotent.

Usage (from apps/api, with the app's .env configured):

    SEED_PLATFORM_ADMIN_EMAIL=admin@example.com \
    SEED_PLATFORM_ADMIN_PASSWORD='strong-secret' \
    python scripts/seed_platform_admin.py

If no password is provided, a strong one is generated and printed once.
Never commit real credentials; prefer setting them via environment.
"""
from __future__ import annotations

import os
import secrets
import sys

# Make the apps/api root importable when run as a standalone script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import User  # noqa: E402
from app.rbac.roles import Role  # noqa: E402
from app.repositories import user as user_repo  # noqa: E402


def main() -> int:
    email = os.environ.get("SEED_PLATFORM_ADMIN_EMAIL", "platform-admin@example.com").lower()
    password = os.environ.get("SEED_PLATFORM_ADMIN_PASSWORD")
    generated = password is None
    if generated:
        password = secrets.token_urlsafe(18)

    db = SessionLocal()
    try:
        if user_repo.get_by_email(db, email) is not None:
            print(f"[seed] User '{email}' already exists; nothing to do.")
            return 0

        admin = User(
            email=email,
            full_name="Platform Admin",
            hashed_password=hash_password(password),
            role=Role.PLATFORM_ADMIN,
            tenant_id=None,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"[seed] Created PLATFORM_ADMIN: {email}")
        if generated:
            print("[seed] Generated password (store it now, shown once):")
            print(f"       {password}")
        else:
            print("[seed] Used SEED_PLATFORM_ADMIN_PASSWORD from environment.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
