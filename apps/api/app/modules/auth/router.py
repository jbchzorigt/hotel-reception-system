"""Authentication endpoints: login, me, logout."""
from __future__ import annotations

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token
from app.core.token_denylist import token_denylist
from app.dependencies.auth import CurrentUser, get_current_user
from app.dependencies.database import DbSession
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    TokenResponse,
    UserOut,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = auth_service.authenticate(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token, expires_in = auth_service.issue_access_token(user)
    auth_service.mark_logged_in(db, user)
    return TokenResponse(access_token=token, expires_in=expires_in)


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
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    _user: CurrentUser = Depends(get_current_user),
) -> MessageResponse:
    """Revoke the presented access token (adds its jti to the denylist)."""
    if creds and creds.credentials:
        try:
            payload = decode_token(creds.credentials)
        except jwt.PyJWTError:
            payload = {}
        jti = payload.get("jti")
        if jti:
            token_denylist.revoke(jti)
    return MessageResponse(detail="Logged out")
