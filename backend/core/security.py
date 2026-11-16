"""Password hashing and JWT helpers.

Passwords are hashed with bcrypt. bcrypt only uses the first 72 bytes of a
password, so instead of silently truncating (the previous behaviour) we reject
passwords that are too long.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from core.config import get_settings

BCRYPT_MAX_BYTES = 72
TOKEN_ISSUER = "codegen-api"


class TokenError(Exception):
    """Raised when a JWT is missing, malformed, expired or invalid."""


def _password_bytes(password: str) -> bytes:
    encoded = (password or "").encode("utf-8")
    if len(encoded) > BCRYPT_MAX_BYTES:
        raise ValueError(
            f"Password must not exceed {BCRYPT_MAX_BYTES} bytes (bcrypt limit)."
        )
    return encoded


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True when the password matches the stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            _password_bytes(plain_password),
            (hashed_password or "").encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str, expires_delta: timedelta | None = None
) -> str:
    """Create a signed JWT for the given subject (username)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload = {
        "sub": subject,
        "iat": now,
        "exp": expires_at,
        "iss": TOKEN_ISSUER,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> str:
    """Validate a JWT and return its subject, or raise TokenError."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            issuer=TOKEN_ISSUER,
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired token") from exc

    subject = payload.get("sub")
    if not subject:
        raise TokenError("Token subject is missing")
    return str(subject)
