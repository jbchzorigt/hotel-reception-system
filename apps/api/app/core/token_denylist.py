"""Access-token revocation (denylist) for logout.

A revoked token's `jti` is stored until its own expiry, after which it self-cleans
(the JWT is invalid anyway). Two backends implement the same `TokenDenylist`
protocol:

- `InMemoryTokenDenylist`: a per-process dict. Fine for a single-process dev/test
  setup, but a token revoked on one worker still validates on the others.
- `RedisTokenDenylist`: shared across workers/instances via `SETEX jti <ttl>`, so
  logout revokes everywhere. This is the production shape (see docs/security-review.md M2).

The backend is chosen by config: Redis when `TOKEN_DENYLIST_BACKEND=redis`
(default in production), in-memory otherwise.
"""
from __future__ import annotations

import time
from typing import Protocol

from app.core.config import settings


class TokenDenylist(Protocol):
    def revoke(self, jti: str, ttl_seconds: int) -> None:
        """Revoke `jti` for at least `ttl_seconds` (its remaining token lifetime)."""
        ...

    def is_revoked(self, jti: str) -> bool:
        ...


class InMemoryTokenDenylist:
    """Per-process denylist. Tracks expiry so entries self-clean like the Redis one."""

    def __init__(self) -> None:
        self._revoked: dict[str, float] = {}

    def revoke(self, jti: str, ttl_seconds: int = 0) -> None:
        self._revoked[jti] = time.monotonic() + max(ttl_seconds, 0)

    def is_revoked(self, jti: str) -> bool:
        expires_at = self._revoked.get(jti)
        if expires_at is None:
            return False
        # ttl_seconds <= 0 means "no positive TTL given" — treat as still revoked
        # (the JWT's own exp is the backstop) rather than immediately expiring it.
        if expires_at <= time.monotonic() and expires_at != 0:
            self._revoked.pop(jti, None)
            return False
        return True


class RedisTokenDenylist:
    """Shared denylist backed by Redis, keyed by `jti` with a TTL."""

    _PREFIX = "denylist:jti:"

    def __init__(self, redis_url: str) -> None:
        import redis  # imported lazily so dev/test don't need a running Redis

        self._client = redis.Redis.from_url(redis_url)

    def revoke(self, jti: str, ttl_seconds: int) -> None:
        # SETEX self-cleans at expiry. Guard against a non-positive TTL, which
        # Redis rejects; a 1s floor still revokes an already-expiring token.
        self._client.setex(self._PREFIX + jti, max(ttl_seconds, 1), "1")

    def is_revoked(self, jti: str) -> bool:
        return bool(self._client.exists(self._PREFIX + jti))


def _build_denylist() -> TokenDenylist:
    backend = getattr(settings, "TOKEN_DENYLIST_BACKEND", "memory").lower()
    if backend == "redis":
        return RedisTokenDenylist(settings.REDIS_URL)
    return InMemoryTokenDenylist()


token_denylist: TokenDenylist = _build_denylist()
