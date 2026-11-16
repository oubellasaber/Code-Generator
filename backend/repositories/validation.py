"""Database access for code validation runs."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import CodeValidation


def save(
    db: Session,
    *,
    user_id: int | None,
    language: str,
    quality_score: float,
    total_issues: int,
) -> CodeValidation:
    validation = CodeValidation(
        user_id=user_id,
        language=language,
        quality_score=quality_score,
        total_issues=total_issues,
    )
    db.add(validation)
    db.commit()
    db.refresh(validation)
    return validation
