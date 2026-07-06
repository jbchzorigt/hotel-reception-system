"""Status / type enum patterns and a reusable enum column helper.

`BaseEnum` is the string-valued base for all status/type/role columns so values
serialize predictably. Enum columns are stored as portable VARCHAR + CHECK
(non-native enum) and persist the enum VALUE (e.g. 'active'), not the NAME.
"""
from __future__ import annotations

from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import mapped_column

from app.core.enums import BaseEnum  # re-exported for convenience


def enum_column(
    enum_cls: type[BaseEnum],
    *,
    default: BaseEnum | None = None,
    nullable: bool = False,
    length: int = 64,
    **kwargs,
):
    """Build a portable (non-native) enum column with a DB CHECK constraint.

    Stores the enum value (lowercase) and enforces allowed values at the DB.
    """
    server_default = default.value if default is not None else None
    return mapped_column(
        SAEnum(
            enum_cls,
            native_enum=False,
            length=length,
            validate_strings=True,
            create_constraint=True,
            values_callable=lambda e: [member.value for member in e],
        ),
        nullable=nullable,
        default=default,
        server_default=server_default,
        **kwargs,
    )


class RecordStatus(BaseEnum):
    """Generic lifecycle status for the opt-in `StatusMixin`."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


def status_column(enum_cls: type[BaseEnum], default: BaseEnum, *, length: int = 32):
    """Lifecycle status column (kept for back-compat; wraps `enum_column`)."""
    return enum_column(enum_cls, default=default, nullable=False, length=length, sort_order=50)


class StatusMixin:
    """Opt-in lifecycle status (active / inactive / archived), defaults to active."""

    status = status_column(RecordStatus, RecordStatus.ACTIVE)
