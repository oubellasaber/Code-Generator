from __future__ import annotations

from datetime import timedelta

import pytest

from core.security import (
    BCRYPT_MAX_BYTES,
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("SecurePass123")
    assert hashed != "SecurePass123"
    assert verify_password("SecurePass123", hashed)
    assert not verify_password("wrong-password", hashed)


def test_password_longer_than_bcrypt_limit_is_rejected():
    too_long = "a" * (BCRYPT_MAX_BYTES + 1)
    with pytest.raises(ValueError):
        hash_password(too_long)
    assert not verify_password(too_long, hash_password("SecurePass123"))


def test_token_roundtrip_returns_subject():
    token = create_access_token("alice")
    assert decode_access_token(token) == "alice"


def test_tampered_token_is_rejected():
    token = create_access_token("alice")
    with pytest.raises(TokenError):
        decode_access_token(token + "tampered")


def test_expired_token_is_rejected():
    token = create_access_token("alice", expires_delta=timedelta(seconds=-1))
    with pytest.raises(TokenError):
        decode_access_token(token)
