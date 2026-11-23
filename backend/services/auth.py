"""User persistence and authentication helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import hash_password, verify_password
from models import User
from schemas.auth import UserCreate
from services.email import generate_verification_code, send_verification_email


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.query(User).filter(User.username == username).first()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    user = get_user_by_username(db, username)
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_user(db: Session, payload: UserCreate) -> User:
    settings = get_settings()
    code = generate_verification_code()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.email_verification_expire_minutes
    )
    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        is_verified=not settings.require_email_verification,
        verification_code=code,
        verification_code_expires_at=expires_at,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if settings.require_email_verification:
        send_verification_email(user.email, user.username, code)
    return user


def verify_user_email(
    db: Session, email: str, code: str
) -> tuple[bool, str, User | None]:
    user = get_user_by_email(db, email.strip().lower())
    if not user:
        return False, "User with this email does not exist.", None

    if user.is_verified:
        return True, "Email is already verified.", user

    if not user.verification_code:
        return False, "No active verification code. Please request a new one.", None

    now = datetime.now(timezone.utc)
    code_expiry = user.verification_code_expires_at
    if code_expiry is not None and code_expiry.tzinfo is None:
        code_expiry = code_expiry.replace(tzinfo=timezone.utc)

    if code_expiry is not None and now > code_expiry:
        return False, "Verification code has expired. Please request a new code.", None

    if user.verification_code.strip() != code.strip():
        return False, "Invalid verification code. Please check and try again.", None

    user.is_verified = True
    user.verification_code = None
    user.verification_code_expires_at = None
    db.commit()
    db.refresh(user)
    return True, "Email verified successfully!", user


def resend_verification_code(db: Session, email: str) -> tuple[bool, str]:
    settings = get_settings()
    user = get_user_by_email(db, email.strip().lower())
    if not user:
        return False, "User with this email does not exist."

    if user.is_verified:
        return False, "Email is already verified."

    code = generate_verification_code()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.email_verification_expire_minutes
    )
    user.verification_code = code
    user.verification_code_expires_at = expires_at
    db.commit()

    send_verification_email(user.email, user.username, code)
    return True, "A new verification code has been sent to your email."

