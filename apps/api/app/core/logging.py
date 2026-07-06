"""Basic application logging configuration.

Console logging with a consistent format and configurable level. Sensitive data
(tokens, passwords, registry numbers, raw PII) must never be passed to the logger;
keep log messages free of those values (see docs/security.md).
"""
import logging
from logging.config import dictConfig

from app.core.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def configure_logging() -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {"format": LOG_FORMAT},
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                },
            },
            "root": {
                "level": settings.LOG_LEVEL,
                "handlers": ["console"],
            },
            "loggers": {
                # Quiet noisy access logs; we log requests ourselves in middleware.
                "uvicorn.access": {"level": "WARNING", "propagate": False},
            },
        }
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
