"""Application settings loaded from environment / .env.

All configuration is read here. Secrets (SECRET_KEY, FIELD_ENCRYPTION_KEY,
REGISTRY_HMAC_SECRET, QPay credentials) are loaded but never logged.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # ---- CORS (comma-separated origins) ----
    CORS_ORIGINS: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
