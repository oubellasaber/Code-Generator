"""Pydantic schemas for authentication endpoints."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class UserCreate(BaseModel):
    """Registration payload."""

    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=100)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("username")
    @classmethod
    def _validate_username(cls, value: str) -> str:
        value = value.strip()
        if not _USERNAME_RE.match(value):
            raise ValueError(
                "Username may only contain letters, digits, dots, dashes and underscores."
            )
        return value

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes.")
        return value


class UserResponse(BaseModel):
    """Public representation of a user."""

    id: int
    username: str
    email: str
    is_verified: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VerifyEmailRequest(BaseModel):
    """Payload to verify an email with a 6-digit code."""

    email: str = Field(min_length=5, max_length=100)
    code: str = Field(min_length=4, max_length=64)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        return value.strip()


class ResendVerificationRequest(BaseModel):
    """Payload to request a new verification code."""

    email: str = Field(min_length=5, max_length=100)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value


class VerifyEmailResponse(BaseModel):
    """Response returned upon email verification."""

    message: str
    verified: bool
    access_token: str | None = None
    token_type: str | None = None


class Token(BaseModel):
    """JWT response returned by the login endpoint."""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Decoded token payload used internally."""

    username: str | None = None
