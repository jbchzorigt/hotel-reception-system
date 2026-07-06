"""ХУР (state information exchange) provider factory."""
from __future__ import annotations

from app.core.config import settings
from app.integrations.hur.base import CitizenInfo, HurProvider
from app.integrations.hur.mock import MockHurProvider

__all__ = ["CitizenInfo", "HurProvider", "get_hur_provider"]


def get_hur_provider() -> HurProvider:
    """Return the configured provider. Only the mock is implemented so far —
    the real ХУР client will be constructed here from HUR_* settings when the
    API service details are provided."""
    provider = settings.HUR_PROVIDER.lower()
    if provider == "mock":
        return MockHurProvider()
    raise NotImplementedError(
        f"ХУР provider '{provider}' is not implemented; set HUR_PROVIDER=mock"
    )
