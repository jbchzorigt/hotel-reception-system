"""M2 — token denylist backends and cross-instance revocation."""
from __future__ import annotations

from app.core.token_denylist import InMemoryTokenDenylist, RedisTokenDenylist


class _FakeRedis:
    """Minimal stand-in for a shared Redis: setex/exists over an in-proc dict."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def setex(self, key: str, ttl: int, value: str) -> None:
        assert ttl >= 1  # Redis rejects a non-positive TTL
        self.store[key] = value

    def exists(self, key: str) -> int:
        return 1 if key in self.store else 0


def test_in_memory_revoke_and_check():
    dl = InMemoryTokenDenylist()
    assert not dl.is_revoked("jti-1")
    dl.revoke("jti-1", ttl_seconds=60)
    assert dl.is_revoked("jti-1")


def test_redis_backend_revocation_is_shared_across_instances():
    # Two denylist instances (as two workers would have) sharing one Redis:
    # a token revoked via one is seen revoked by the other.
    shared = _FakeRedis()
    worker_a = RedisTokenDenylist.__new__(RedisTokenDenylist)
    worker_a._client = shared
    worker_b = RedisTokenDenylist.__new__(RedisTokenDenylist)
    worker_b._client = shared

    assert not worker_b.is_revoked("jti-x")
    worker_a.revoke("jti-x", ttl_seconds=120)
    assert worker_b.is_revoked("jti-x")


def test_redis_backend_floors_nonpositive_ttl():
    shared = _FakeRedis()
    dl = RedisTokenDenylist.__new__(RedisTokenDenylist)
    dl._client = shared
    dl.revoke("jti-y", ttl_seconds=0)  # must not raise; floored to 1s
    assert dl.is_revoked("jti-y")
