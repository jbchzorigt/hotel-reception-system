"""Convenience declarative base classes composed from the mixins.

- `BaseModel`        : UUID id + created_at/updated_at
- `SoftDeleteModel`  : BaseModel + soft delete

Both are abstract (no table of their own). Business models will inherit from one
of these. Add `StatusMixin` (from app.models.enums) where a lifecycle status fits.
"""
from __future__ import annotations

from app.core.database import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class BaseModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __abstract__ = True


class SoftDeleteModel(SoftDeleteMixin, BaseModel):
    __abstract__ = True
