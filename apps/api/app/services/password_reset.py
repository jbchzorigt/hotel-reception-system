"""Password reset with an emailed verification code.

- `request_reset` always succeeds from the caller's perspective (no user
  enumeration); when the account exists, a 6-digit code is emailed.
- `confirm_reset` verifies the code (HMAC-compared, 10-minute TTL, max 5
  attempts, single-use) and sets the new password. Audited.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email import send_email
from app.core.security import hash_password
from app.models.password_reset import PasswordResetCode
from app.modules.audit import service as audit_service
from app.repositories import user as user_repo

CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5

_SUBJECT = "Your Hotel Platform verification code"
_BODY = """Your password reset verification code:

    {code}

It expires in 10 minutes. If you didn't request this, ignore this email.

— Hotel Platform
"""


def _hash_code(code: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"), code.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def request_reset(db: Session, email: str) -> None:
    user = user_repo.get_by_email(db, email.lower())
    if user is None or not user.is_active:
        return  # silent: never reveal whether an email exists

    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        PasswordResetCode(
            user_id=user.id,
            code_hash=_hash_code(code),
            expires_at=_utcnow() + CODE_TTL,
        )
    )
    db.commit()
    send_email(to=user.email, subject=_SUBJECT, body=_BODY.format(code=code))


def confirm_reset(db: Session, email: str, code: str, new_password: str) -> None:
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code"
    )
    user = user_repo.get_by_email(db, email.lower())
    if user is None or not user.is_active:
        raise invalid

    row = db.execute(
        select(PasswordResetCode)
        .where(
            PasswordResetCode.user_id == user.id,
            PasswordResetCode.used_at.is_(None),
        )
        .order_by(PasswordResetCode.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    now = _utcnow()
    if row is None:
        raise invalid
    expires_at = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now or row.attempts >= MAX_ATTEMPTS:
        raise invalid
    if not hmac.compare_digest(row.code_hash, _hash_code(code)):
        row.attempts += 1
        db.commit()
        raise invalid

    row.used_at = now
    user.hashed_password = hash_password(new_password)
    audit_service.record(
        db, action="auth.password_reset", actor_user_id=user.id,
        tenant_id=user.tenant_id, entity_type="user", entity_id=user.id,
    )
    db.commit()
