"""Authentication endpoints: login, me, logout."""
from __future__ import annotations

import time

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token
from app.core.token_denylist import token_denylist
from app.dependencies.auth import CurrentUser, get_current_user
from app.dependencies.database import DbSession
from app.modules.audit import service as audit_service
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    TokenResponse,
    UserOut,
)
from app.services import auth as auth_service
from app.services import password_reset as password_reset_service

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = auth_service.authenticate(db, payload.email, payload.password)
    if user is None:
        # Audit the failed attempt for monitoring (email is the attempted
        # identifier, not registry/police PII).
        audit_service.record(
            db, action="auth.login_failed",
            entity_type="user", context={"email": payload.email.lower()},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token, expires_in = auth_service.issue_access_token(user)
    audit_service.record(
        db, action="auth.login", actor_user_id=user.id,
        tenant_id=user.tenant_id, entity_type="user", entity_id=user.id,
    )
    auth_service.mark_logged_in(db, user)  # commits (audit row included)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/password-reset/request", response_model=MessageResponse)
def password_reset_request(payload: PasswordResetRequest, db: DbSession) -> MessageResponse:
    """Email a 6-digit verification code. Always 200 — never reveals whether
    the email exists."""
    password_reset_service.request_reset(db, payload.email)
    return MessageResponse(detail="If that email exists, a verification code was sent.")


@router.post("/password-reset/confirm", response_model=MessageResponse)
def password_reset_confirm(payload: PasswordResetConfirm, db: DbSession) -> MessageResponse:
    password_reset_service.confirm_reset(db, payload.email, payload.code, payload.new_password)
    return MessageResponse(detail="Password updated. You can sign in now.")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        realm=user.realm,
        tenant_id=user.tenant_id,
        permissions=sorted(p.value for p in user.permissions),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    db: DbSession,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    user: CurrentUser = Depends(get_current_user),
) -> MessageResponse:
    """Revoke the presented access token (adds its jti to the denylist)."""
    if creds and creds.credentials:
        try:
            payload = decode_token(creds.credentials)
        except jwt.PyJWTError:
            payload = {}
        jti = payload.get("jti")
        if jti:
            # Revoke only for the token's remaining lifetime, so the entry
            # self-cleans (Redis SETEX / in-memory expiry) once the JWT is dead.
            now = int(time.time())
            ttl = max(int(payload.get("exp", now)) - now, 1)
            token_denylist.revoke(jti, ttl)
    audit_service.record(
        db, action="auth.logout", actor_user_id=user.id,
        tenant_id=user.tenant_id, entity_type="user", entity_id=user.id,
    )
    db.commit()
    return MessageResponse(detail="Logged out")
