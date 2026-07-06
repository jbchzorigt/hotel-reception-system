"""Reusable SQLAlchemy model mixins.

These are composable building blocks. Models inherit the convenience bases in
`app.models.base`, which combine these mixins. UUID primary keys are preferred.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UUIDPrimaryKeyMixin:
    """UUID v4 primary key, generated application-side (portable across engines)."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        sort_order=-100,  # keep `id` first in table DDL
    )


class TimestampMixin:
    """`created_at` / `updated_at`, defaulted by the database (server-side)."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        sort_order=100,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        sort_order=101,
    )


class SoftDeleteMixin:
    """Soft delete via a nullable `deleted_at` timestamp.

    A row is considered deleted when `deleted_at` is set. Queries that should
    exclude deleted rows must filter `deleted_at IS NULL` (a reusable query
    helper / default-filtered repository will live in the data-access layer).
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        sort_order=102,
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        self.deleted_at = _utcnow()

    def restore(self) -> None:
        self.deleted_at = None
