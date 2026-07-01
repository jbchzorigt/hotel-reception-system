"""Authentication service: credential check and token issuance."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.rbac.roles import realm_for
from app.repositories import user as user_repo


def authenticate(db: Session, email: str, password: str) -> User | None:
    """Return the user if credentials are valid and the account is usable."""
    user = user_repo.get_by_email(db, email)
    if user is None:
        # Still run a hash verification to reduce user-enumeration timing signal.
        verify_password(password, _DUMMY_HASH)
        return None
    if not user.is_active:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def issue_access_token(user: User) -> tuple[str, int]:
    """Create an access token for a user. Returns (token, expires_in_seconds)."""
    claims = {
        "role": user.role.value,
        "realm": realm_for(user.role).value,
        "tenant_id": str(user.tenant_id) if user.tenant_id else None,
    }
    token, _jti, expires_in = create_access_token(str(user.id), claims=claims)
    return token, expires_in


def mark_logged_in(db: Session, user: User) -> None:
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()


# A valid argon2 hash of a throwaway value, used to equalize timing on the
# "user not found" path so it does not leak which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password-timing-equalizer")
