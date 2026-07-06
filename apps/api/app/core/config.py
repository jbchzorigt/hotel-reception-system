"""Application settings loaded from environment / .env.

All configuration is read here. Secrets (SECRET_KEY, FIELD_ENCRYPTION_KEY,
REGISTRY_HMAC_SECRET, QPay credentials) are loaded but never logged.
"""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Placeholder values shipped as defaults. Fine for local dev; a hard error if any
# of them survive into a production deployment (see the validator below).
_DEFAULT_SECRETS = {
    "SECRET_KEY": "change-me",
    "FIELD_ENCRYPTION_KEY": "change-me-32-byte-base64",
    "REGISTRY_HMAC_SECRET": "change-me",
}
# Minimum length required of each secret in production (entropy floor).
_MIN_SECRET_LEN = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ---- App ----
    APP_ENV: str = "development"
    APP_NAME: str = "Hotel Platform API"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    SQL_ECHO: bool = False  # echo SQL statements (verbose); keep off by default

    # ---- Database / cache ----
    DATABASE_URL: str = "postgresql+psycopg://hotel:changeme@localhost:5432/hotel_platform"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Token revocation backend: "memory" (single-process dev/test) or "redis"
    # (shared across workers — required for multi-worker/instance production).
    TOKEN_DENYLIST_BACKEND: str = "memory"

    # Postgres Row-Level Security (defense-in-depth). When enabled, every request
    # sets the `app.tenant_id` GUC so DB policies confine tenant-scoped tables even
    # if an app-layer query forgets its tenant filter. Requires the RLS migration
    # AND connecting as a non-superuser role (superusers/owners bypass RLS). Off by
    # default so it can be rolled out deliberately (see docs/security-review.md M1).
    DB_RLS_ENABLED: bool = False

    # ---- Auth ----
    SECRET_KEY: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ---- Crypto (platform-wide; see docs/security.md) ----
    FIELD_ENCRYPTION_KEY: str = "change-me-32-byte-base64"
    REGISTRY_HMAC_SECRET: str = "change-me"

    # ---- QPay ----
    QPAY_BASE_URL: str = ""
    QPAY_CLIENT_ID: str = ""
    QPAY_CLIENT_SECRET: str = ""
    QPAY_INVOICE_CODE: str = ""
    QPAY_PROVIDER: str = "mock"  # "mock" until real QPay is wired
    QPAY_CURRENCY: str = "MNT"

    # ---- ХУР (state information exchange: citizen lookup by registry) ----
    # "mock" until the real ХУР API service is provided; then implement the
    # provider in app/integrations/hur and switch this to it.
    HUR_PROVIDER: str = "mock"
    HUR_BASE_URL: str = ""
    HUR_AUTH_TOKEN: str = ""

    # ---- Email (credential delivery, password-reset codes) ----
    # "console" logs the email and keeps it in an in-memory outbox (dev/tests);
    # "smtp" sends for real using the SMTP_* settings below.
    EMAIL_BACKEND: str = "console"
    EMAIL_FROM: str = "no-reply@hotelplatform.local"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = True
    # Public URL of the web app — used in emails (login link).
    PUBLIC_WEB_URL: str = "http://localhost:3000"

    # ---- CORS (comma-separated origins) ----
    CORS_ORIGINS: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() in {"production", "prod"}

    @model_validator(mode="after")
    def _forbid_weak_secrets_in_prod(self) -> "Settings":
        """Fail fast in production if any secret is left at its default or is too
        short. Dev/test keep the convenient defaults. A forged JWT, decryptable PII,
        or a defeated registry HMAC all trace back to a weak secret, so this is the
        single highest-leverage guard (see docs/security-review.md C1)."""
        if not self.is_production:
            return self

        problems: list[str] = []
        for key, default in _DEFAULT_SECRETS.items():
            value = getattr(self, key)
            if value == default:
                problems.append(f"{key} is set to its insecure default")
            elif len(value) < _MIN_SECRET_LEN:
                problems.append(f"{key} is shorter than {_MIN_SECRET_LEN} characters")
        if "changeme" in self.DATABASE_URL:
            problems.append("DATABASE_URL still contains the default 'changeme' password")
        # allow_credentials=True with a wildcard origin is forbidden by the spec
        # (and unsafe): a wildcard would let any site make credentialed requests.
        if "*" in self.cors_origins_list:
            problems.append("CORS_ORIGINS must not contain '*' when credentials are allowed")

        if problems:
            raise ValueError(
                "Refusing to start in production with insecure configuration: "
                + "; ".join(problems)
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
