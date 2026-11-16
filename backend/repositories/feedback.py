"""Database access for user feedback."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import Feedback


def create(
    db: Session,
    *,
    user_id: int | None,
    code_id: str,
    type_: str,
    comment: str | None,
    rating: int | None,
) -> Feedback:
    feedback = Feedback(
        user_id=user_id,
        code_id=code_id,
        type=type_,
        comment=comment,
        rating=rating,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback


def list_for_code(db: Session, code_id: str) -> list[Feedback]:
    return (
        db.query(Feedback)
        .filter(Feedback.code_id == code_id)
        .order_by(Feedback.created_at.desc())
        .all()
    )


def count(db: Session) -> int:
    return db.query(Feedback).count()


def serialize(feedback: Feedback) -> dict:
    return {
        "id": feedback.id,
        "code_id": feedback.code_id,
        "type": feedback.type,
        "comment": feedback.comment,
        "rating": feedback.rating,
        "timestamp": (
            feedback.created_at.isoformat() if feedback.created_at else None
        ),
    }
