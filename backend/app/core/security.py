"""Password hashing and JWT helpers.
Uses bcrypt directly (passlib is deprecated and pins old bcrypt behavior).
Also provides Fernet encryption for sensitive data like API keys.
"""
from datetime import datetime, timedelta, timezone
from typing import Any
import os

import bcrypt
from jose import JWTError, jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

ALGORITHM = "HS256"

# Fernet key for encryption (should be set via environment variable in production)
# This must be a URL-safe base64-encoded 32-byte key
Fernet_KEY = os.environ.get("FERNET_KEY", Fernet.generate_key().decode())
_fernet = Fernet(Fernet_KEY.encode() if isinstance(Fernet_KEY, str) else Fernet_KEY)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": str(subject), "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT. Raises JWTError when invalid/expired."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])


def encrypt_value(value: str) -> str:
    """Encrypt a string value using Fernet encryption.

    Args:
        value: The plaintext string to encrypt

    Returns:
        URL-safe base64-encoded encrypted string
    """
    if not value:
        return ""
    encrypted = _fernet.encrypt(value.encode("utf-8"))
    return encrypted.decode("utf-8")


def decrypt_value(encrypted: str) -> str:
    """Decrypt a Fernet-encrypted string.

    Args:
        encrypted: The encrypted string (base64-encoded)

    Returns:
        The decrypted plaintext string

    Raises:
        ValueError: If decryption fails
    """
    if not encrypted:
        return ""
    try:
        decrypted = _fernet.decrypt(encrypted.encode("utf-8"))
        return decrypted.decode("utf-8")
    except InvalidToken as e:
        raise ValueError(f"Failed to decrypt value: {e}") from e