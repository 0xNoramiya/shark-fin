"""Symmetric encryption for secrets that must be recoverable.

Webhook signing secrets cannot be hashed: we need the original value to compute
an HMAC over each outgoing payload, so a one-way digest would make signing
impossible. They are therefore encrypted at rest rather than stored plaintext.

The key lives in WEBHOOK_SECRET_KEY (Fernet, base64). Generate one with:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Rotating the key invalidates every stored secret — subscribers must re-register.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

logger = logging.getLogger(__name__)


class SecretKeyMissing(RuntimeError):
    """Raised when a secret must be stored but no encryption key is set."""


@lru_cache(maxsize=1)
def _cipher() -> Fernet:
    key = settings.WEBHOOK_SECRET_KEY
    if not key:
        raise SecretKeyMissing(
            "WEBHOOK_SECRET_KEY is not set, so webhook secrets cannot be stored "
            "safely. Generate one with: python -c \"from cryptography.fernet "
            "import Fernet; print(Fernet.generate_key().decode())\""
        )
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(plaintext: str) -> str:
    """Encrypt a secret for storage. Raises SecretKeyMissing if unconfigured.

    Failing loudly is deliberate: silently falling back to plaintext would
    reintroduce exactly the exposure this exists to remove, and would do it
    invisibly.
    """
    return _cipher().encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str | None:
    """Decrypt a stored secret. Returns None if it cannot be read.

    A None here means the row is unusable — most likely the encryption key was
    rotated — so the caller should skip it rather than dispatch unsigned.
    """
    try:
        return _cipher().decrypt(ciphertext.encode()).decode()
    except (InvalidToken, SecretKeyMissing, ValueError):
        return None
