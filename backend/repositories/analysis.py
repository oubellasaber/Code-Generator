"""Database access for NLP/intent analysis runs."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import Analysis


def save(
    db: Session,
    *,
    user_id: int | None,
    input_text: str,
    language: str | None,
    intent: str,
    entities: dict | None = None,
    generated_code: str | None = None,
) -> Analysis:
    analysis = Analysis(
        user_id=user_id,
        input_text=input_text,
        language=language,
        intent=intent,
        entities=entities,
        generated_code=generated_code,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis
