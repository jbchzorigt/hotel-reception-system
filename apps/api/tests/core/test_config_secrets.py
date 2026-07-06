"""C1 — production must refuse to start with default/weak secrets."""
from __future__ import annotations

import pytest

from app.core.config import Settings

# A strong (>= 32 char) value that is not one of the shipped defaults.
STRONG = "x" * 40
STRONG_DB = "postgresql+psycopg://hotel:" + STRONG + "@db:5432/hotel_platform"

# Every secret overridden with a strong value — the "good production" baseline.
GOOD_PROD = dict(
    APP_ENV="production",
    SECRET_KEY=STRONG,
    FIELD_ENCRYPTION_KEY=STRONG,
    REGISTRY_HMAC_SECRET=STRONG,
    DATABASE_URL=STRONG_DB,
    CORS_ORIGINS="https://app.example.com",
)


def _settings(**overrides) -> Settings:
    # `_env_file=None` isolates the test from the repo's real .env file.
    return Settings(_env_file=None, **overrides)


def test_production_rejects_default_secrets():
    with pytest.raises(ValueError):
        _settings(APP_ENV="production")


def test_production_rejects_changeme_database_url():
    bad = {**GOOD_PROD, "DATABASE_URL": "postgresql+psycopg://hotel:changeme@db/hp"}
    with pytest.raises(ValueError):
        _settings(**bad)


def test_production_rejects_short_secret():
    bad = {**GOOD_PROD, "SECRET_KEY": "too-short"}
    with pytest.raises(ValueError):
        _settings(**bad)


def test_production_rejects_wildcard_cors():
    bad = {**GOOD_PROD, "CORS_ORIGINS": "*"}
    with pytest.raises(ValueError):
        _settings(**bad)


def test_production_with_strong_secrets_constructs():
    settings = _settings(**GOOD_PROD)
    assert settings.is_production


def test_development_allows_defaults():
    # Dev convenience is preserved: defaults are fine outside production.
    settings = _settings(APP_ENV="development")
    assert not settings.is_production
