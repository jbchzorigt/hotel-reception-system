"""Access-token revocation (denylist) for logout.

In-memory implementation suitable for a single-process dev/test setup. In
production, back this with Redis keyed by `jti` and an expiry equal to the
token's remaining lifetime, so revocation is shared across workers and
self-cleans. The interface is intentionally minimal so it can be swapped.
"""
from __future__ import annotations


class InMemoryTokenDenylist:
    def __init__(self) -> None:
        self._revoked: set[str] = set()

    def revoke(self, jti: str) -> None:
        self._revoked.add(jti)

    def is_revoked(self, jti: str) -> bool:
        return jti in self._revoked


token_denylist = InMemoryTokenDenylist()
