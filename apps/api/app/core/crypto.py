"""Field-level encryption, registry normalization, HMAC matching, and masking.

- Sensitive PII (registry number, phone, names) is encrypted at rest with Fernet
  (authenticated symmetric encryption). The configured FIELD_ENCRYPTION_KEY is
  treated as a passphrase and deterministically stretched into a valid Fernet key,
  so any string works in dev while a real 32-byte key is used in production.
- The registry number is normalized (trim, strip invisible characters, uppercase,
  remove all whitespace) then hashed with HMAC-SHA256 keyed by REGISTRY_HMAC_SECRET.
  The hash is the deterministic matching key used for police matching and for
  de-duplicating a returning guest within a tenant. The raw number is NEVER stored
  in plain text and is only ever exposed to hotel users in masked form.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import unicodedata

from cryptography.fernet import Fernet

from app.core.config import settings


def _fernet() -> Fernet:
    # Deterministically derive a urlsafe-base64 32-byte Fernet key from the
    # configured passphrase. In production, set FIELD_ENCRYPTION_KEY to a strong,
    # secret value; rotating it requires re-encrypting stored ciphertext.
    digest = hashlib.sha256(settings.FIELD_ENCRYPTION_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode("ascii")).decode("utf-8")


def encrypt_optional(value: str | None) -> str | None:
    return None if value is None or value == "" else encrypt(value)


def decrypt_optional(token: str | None) -> str | None:
    return None if token is None else decrypt(token)


def normalize_registry(raw: str) -> str:
    """Normalize a registry number for stable hashing/matching.

    Strips invisible/format characters and all whitespace, then uppercases.
    Both the hotel side and the police side must normalize identically for
    exact-match matching to work.
    """
    # Drop Unicode "format" chars (e.g. zero-width space/joiner) and whitespace.
    cleaned = "".join(
        ch
        for ch in unicodedata.normalize("NFKC", raw)
        if not unicodedata.category(ch).startswith("C") and not ch.isspace()
    )
    return cleaned.upper()


def registry_hash(normalized: str) -> str:
    """HMAC-SHA256(secret, normalized_registry) as hex."""
    return hmac.new(
        settings.REGISTRY_HMAC_SECRET.encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def mask_registry(normalized: str) -> str:
    """Masked display form — keeps at most the last 4 characters visible."""
    n = len(normalized)
    if n == 0:
        return ""
    visible = 4 if n > 4 else 1
    return "•" * (n - visible) + normalized[-visible:]
