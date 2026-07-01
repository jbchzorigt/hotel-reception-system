"""Audit log — an append-only record of sensitive actions.

Reusable across the platform (check-out today; police searches, permission
changes, etc. later). Written inside the same transaction as the action it
records, so an action and its audit entry commit atomically.
"""
from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel

# JSONB in Postgres (production); portable JSON in SQLite (tests).
_JSON_TYPE = JSONB().with_variant(JSON(), "sqlite")


class AuditLog(BaseModel):
    __tablename__ = "audit_logs"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    hotel_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    # Non-sensitive context only. Never store raw registry numbers or PII here.
    context: Mapped[dict | None] = mapped_column(_JSON_TYPE, nullable=True)
