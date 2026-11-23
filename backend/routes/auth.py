"""Authentication routes: register, login and current profile."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from api.deps import get_current_user
from core.config import get_settings
from core.ratelimit import rate_limit
from core.security import create_access_token
from database import get_db
from models import User
from schemas.auth import (
    ResendVerificationRequest,
    Token,
    UserCreate,
    UserResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from services.auth import (
    authenticate_user,
    create_user,
    get_user_by_email,
    get_user_by_username,
    resend_verification_code,
    verify_user_email,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("register", limit=5, window_seconds=60))],
)
def register(user: UserCreate, db: Session = Depends(get_db)) -> User:
    if get_user_by_username(db, user.username):
        raise HTTPException(status_code=400, detail="Username already registered")
    if get_user_by_email(db, user.email):
        raise HTTPException(status_code=400, detail="Email already registered")

    db_user = create_user(db, user)
    logger.info("New user registered: %s", db_user.username)
    return db_user


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(rate_limit("login", limit=10, window_seconds=60))],
)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> dict:
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    settings = get_settings()
    if settings.require_email_verification and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please verify your email before logging in.",
            headers={
                "X-Email-Verified": "false",
                "X-User-Email": user.email,
            },
        )

    access_token = create_access_token(user.username)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    dependencies=[Depends(rate_limit("verify_email", limit=10, window_seconds=60))],
)
def verify_email(
    payload: VerifyEmailRequest,
    db: Session = Depends(get_db),
) -> dict:
    success, message, user = verify_user_email(db, payload.email, payload.code)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    access_token = create_access_token(user.username) if user else None
    return {
        "message": message,
        "verified": True,
        "access_token": access_token,
        "token_type": "bearer" if access_token else None,
    }


@router.post(
    "/resend-verification",
    dependencies=[Depends(rate_limit("resend_email", limit=5, window_seconds=60))],
)
def resend_verification(
    payload: ResendVerificationRequest,
    db: Session = Depends(get_db),
) -> dict:
    success, message = resend_verification_code(db, payload.email)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
    return {"message": message}


@router.get("/users/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
