"""Base enum type, kept dependency-free so any layer can import it."""
from __future__ import annotations

import enum


class BaseEnum(str, enum.Enum):
    """String-valued enum base for status/type/role fields."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)
