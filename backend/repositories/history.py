"""Database access for code generation history."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import CodeHistory


def find_existing(
    db: Session, user_id: int, query: str, language: str
) -> CodeHistory | None:
    return (
        db.query(CodeHistory)
        .filter(
            CodeHistory.user_id == user_id,
            CodeHistory.query == query,
            CodeHistory.language == language,
        )
        .first()
    )


def save(db: Session, entry: CodeHistory) -> CodeHistory:
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_for_user(
    db: Session, user_id: int, limit: int = 200
) -> list[CodeHistory]:
    return (
        db.query(CodeHistory)
        .filter(CodeHistory.user_id == user_id)
        .order_by(CodeHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
