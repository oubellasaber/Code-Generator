"""Shielded dependencies: database, current user and LLM provider."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import TokenError, decode_access_token
from database import get_db
from models import User
from services.llm import BaseLLMProvider, get_llm_provider
from services.auth import get_user_by_username

# auto_error=False lets us support both mandatory auth endpoints and
# "optional auth" tool endpoints without a custom header parser.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)


def _credentials_exception(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _user_from_token(token: str, db: Session) -> User:
    try:
        username = decode_access_token(token)
    except TokenError as exc:
        raise _credentials_exception("Invalid or expired token") from exc

    user = get_user_by_username(db, username)
    if user is None:
        raise _credentials_exception("User no longer exists")
    return user


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not token:
        raise _credentials_exception("Not authenticated")
    return _user_from_token(token, db)


def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Return the user when a valid token is sent, otherwise None."""
    if not token:
        return None
    return _user_from_token(token, db)


def require_tool_access(
    user: User | None = Depends(get_current_user_optional),
) -> User | None:
    """Allow anonymous access unless REQUIRE_AUTH_FOR_TOOLS=true.

    This keeps the existing frontend working while giving deployments a single
    switch to require a JWT for every LLM-backed endpoint.
    """
    if get_settings().require_auth_for_tools and user is None:
        raise _credentials_exception("Authentication is required for this endpoint")
    return user


def get_llm() -> BaseLLMProvider:
    """FastAPI dependency wrapper around the provider factory."""
    return get_llm_provider()
