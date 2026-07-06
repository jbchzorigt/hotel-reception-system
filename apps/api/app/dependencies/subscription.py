"""Subscription gating for hotel operational actions.

Blocks operational endpoints when the tenant has no active (non-expired)
subscription. `tenant_id` comes from the authenticated user, never the request.
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import CurrentUser, require_hotel_realm
from app.modules.subscriptions import service


def require_active_subscription(
    user: CurrentUser = Depends(require_hotel_realm),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenant context",
        )
    subscription = service.get_status(db, user.tenant_id)
    if not service.is_subscription_active(subscription):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant subscription is not active",
        )
    return user
