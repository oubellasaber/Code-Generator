"""
Routes API pour le système de feedback.

Les endpoints restent accessibles sans token par défaut (compatibilité avec le
frontend actuel) mais acceptent un JWT optionnel et sont protégés par un
rate-limit. Mettre REQUIRE_AUTH_FOR_TOOLS=true pour les rendre obligatoires.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ai.validation_model import get_validation_model
from api.deps import require_tool_access
from core.ratelimit import rate_limit
from database import get_db
from models import User
from models_extra.feedback import (
    Annotation,
    FeedbackRequest,
    FeedbackResponse,
    ValidationRequest,
    ValidationResponse,
)
from repositories import feedback as feedback_repo
from repositories import validation as validation_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post(
    "/validate",
    response_model=ValidationResponse,
    dependencies=[Depends(rate_limit("validate", limit=30, window_seconds=60))],
)
async def validate_code(
    request: ValidationRequest,
    current_user: User | None = Depends(require_tool_access),
    db: Session = Depends(get_db),
) -> ValidationResponse:
    """Valide le code source avec le modèle IA."""
    try:
        validator = get_validation_model()
        result = validator.validate_code(request.code, request.language)
    except Exception:
        logger.exception("Code validation failed")
        raise HTTPException(
            status_code=500,
            detail="Code validation failed. Please try again later.",
        )

    # Persisting the validation must not break the response if the DB is down.
    try:
        validation_repo.save(
            db,
            user_id=current_user.id if current_user else None,
            language=result["language"],
            quality_score=result["quality_score"],
            total_issues=result["total_issues"],
        )
    except Exception:
        db.rollback()
        logger.warning("Could not persist validation result", exc_info=True)

    return ValidationResponse(
        valid=result["valid"],
        quality_score=result["quality_score"],
        annotations=[Annotation(**ann) for ann in result["annotations"]],
        total_issues=result["total_issues"],
        language=result["language"],
        model=result["model"],
    )


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    dependencies=[Depends(rate_limit("submit_feedback", limit=10, window_seconds=60))],
)
async def submit_feedback(
    request: FeedbackRequest,
    current_user: User | None = Depends(require_tool_access),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Soumet un feedback utilisateur et le persiste en base."""
    try:
        feedback = feedback_repo.create(
            db,
            user_id=current_user.id if current_user else None,
            code_id=request.code_id or "default",
            type_=request.type or "positive",
            comment=request.comment,
            rating=request.rating,
        )
    except Exception:
        db.rollback()
        logger.exception("Feedback submission failed")
        raise HTTPException(
            status_code=500,
            detail="Could not save the feedback. Please try again later.",
        )

    return FeedbackResponse(
        success=True,
        message="Feedback enregistré avec succès",
        feedback_id=str(feedback.id),
    )


@router.get(
    "/feedbacks/{code_id}",
    dependencies=[Depends(rate_limit("read_feedbacks", limit=60, window_seconds=60))],
)
async def get_feedbacks(code_id: str, db: Session = Depends(get_db)):
    """Récupère les feedbacks persistés pour un code donné."""
    feedbacks = feedback_repo.list_for_code(db, code_id)
    return {
        "code_id": code_id,
        "total": len(feedbacks),
        "feedbacks": [feedback_repo.serialize(item) for item in feedbacks],
    }


@router.get("/health")
async def health_check(db: Session = Depends(get_db)):
    """Vérification de santé du module feedback."""
    try:
        total = feedback_repo.count(db)
        database_ok = True
    except Exception:
        db.rollback()
        total = 0
        database_ok = False

    return {
        "status": "healthy" if database_ok else "degraded",
        "database": database_ok,
        "feedbacks_count": total,
    }
