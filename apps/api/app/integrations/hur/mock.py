"""Mock ХУР provider for development and tests.

Returns a deterministic name derived from the registry number, so the same
registry always resolves to the same person. Registry numbers ending in "00"
resolve to *not found* — useful for exercising the manual-entry fallback.
"""
from __future__ import annotations

import hashlib

from app.integrations.hur.base import CitizenInfo

_LAST_NAMES = [
    "Бат", "Болд", "Дорж", "Ганбаатар", "Түвшин", "Отгон", "Сүхбаатар", "Наран",
]
_FIRST_NAMES = [
    "Тэмүүлэн", "Ану", "Хулан", "Билгүүн", "Мишээл", "Тэргэл", "Сараа", "Ганзориг",
]


class MockHurProvider:
    name = "mock"

    def lookup(self, registry_number: str) -> CitizenInfo | None:
        if registry_number.endswith("00"):
            return None  # simulate "not registered in ХУР"
        digest = hashlib.sha256(registry_number.encode("utf-8")).digest()
        return CitizenInfo(
            registry_number=registry_number,
            last_name=_LAST_NAMES[digest[0] % len(_LAST_NAMES)],
            first_name=_FIRST_NAMES[digest[1] % len(_FIRST_NAMES)],
        )
