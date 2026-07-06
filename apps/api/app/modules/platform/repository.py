"""Data access for owners and tenant accounts."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.platform.models import Owner


def get_owner(db: Session, owner_id: uuid.UUID) -> Owner | None:
    stmt = (
        select(Owner)
        .where(Owner.id == owner_id, Owner.deleted_at.is_(None))
        .options(
            selectinload(Owner.tenant_account),
            selectinload(Owner.contacts),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def list_owners(db: Session, *, limit: int, offset: int) -> tuple[list[Owner], int]:
    base = select(Owner).where(Owner.deleted_at.is_(None))
    total = db.execute(
        select(func.count()).select_from(base.subquery())
    ).scalar_one()
    stmt = (
        base.options(
            selectinload(Owner.tenant_account), selectinload(Owner.contacts)
        )
        .order_by(Owner.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.execute(stmt).scalars().all()), int(total)


def add(db: Session, owner: Owner) -> None:
    db.add(owner)
