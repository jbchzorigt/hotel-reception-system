"""ХУР citizen-lookup provider interface.

The application depends on this interface, never on a concrete client. The mock
provider is used until the real ХУР API service is wired. Credentials
(HUR_AUTH_TOKEN / certificates) live in the environment only and are never
returned to callers or the frontend.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CitizenInfo:
    registry_number: str
    last_name: str  # овог
    first_name: str  # нэр


class HurProvider(Protocol):
    def lookup(self, registry_number: str) -> CitizenInfo | None:
        """Look up a citizen by (normalized) registry number.
        Returns None when the registry number is not found."""
        ...
