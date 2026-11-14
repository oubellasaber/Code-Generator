"""
Routes API pour le système de feedback.

Les endpoints restent accessibles sans token par défaut (compatibilité avec le
frontend actuel) mais acceptent un JWT optionnel et sont protégés par un
rate-limit. Mettre REQUIRE_AUTH_FOR_TOOLS=true pour les rendre obligatoires.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from ai.validation_model import get_validation_model
from api.deps import require_tool_access
from core.ratelimit import rate_limit
from models import User
from models_extra.feedback import (
    Annotation,
    FeedbackRequest,
    FeedbackResponse,
    ValidationRequest,
    ValidationResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/feedback", tags=["Feedback"])

# Stockage temporaire en mémoire (sera remplacé par la base en Phase B).
feedbacks_storage: list[dict] = []


@router.post(
    "/validate",
    response_model=ValidationResponse,
    dependencies=[Depends(rate_limit("validate", limit=30, window_seconds=60))],
)
async def validate_code(
    request: ValidationRequest,
    current_user: User | None = Depends(require_tool_access),
) -> ValidationResponse:
    """Valide le code source avec le modèle IA."""
    try:
        validator = get_validation_model()
        result = validator.validate_code(request.code, request.language)

        return ValidationResponse(
            valid=result["valid"],
            quality_score=result["quality_score"],
            annotations=[Annotation(**ann) for ann in result["annotations"]],
            total_issues=result["total_issues"],
            language=result["language"],
            model=result["model"],
        )
    except Exception:
        logger.exception("Code validation failed")
        raise HTTPException(
            status_code=500,
            detail="Code validation failed. Please try again later.",
        )


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    dependencies=[Depends(rate_limit("submit_feedback", limit=10, window_seconds=60))],
)
async def submit_feedback(
    request: FeedbackRequest,
    current_user: User | None = Depends(require_tool_access),
) -> FeedbackResponse:
    """Soumet un feedback utilisateur."""
    try:
        feedback_data = {
            "id": len(feedbacks_storage) + 1,
            "code_id": request.code_id,
            "type": request.type or "positive",
            "comment": request.comment,
            "rating": request.rating,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        feedbacks_storage.append(feedback_data)

        return FeedbackResponse(
            success=True,
            message="Feedback enregistré avec succès",
            feedback_id=str(feedback_data["id"]),
        )
    except Exception:
        logger.exception("Feedback submission failed")
        raise HTTPException(
            status_code=500,
            detail="Could not save the feedback. Please try again later.",
        )


@router.get(
    "/feedbacks/{code_id}",
    dependencies=[Depends(rate_limit("read_feedbacks", limit=60, window_seconds=60))],
)
async def get_feedbacks(code_id: str):
    """Récupère les feedbacks pour un code donné."""
    code_feedbacks = [fb for fb in feedbacks_storage if fb["code_id"] == code_id]
    return {
        "code_id": code_id,
        "total": len(code_feedbacks),
        "feedbacks": code_feedbacks,
    }


@router.get("/health")
async def health_check():
    """Vérification de santé du module feedback."""
    return {
        "status": "healthy",
        "feedbacks_count": len(feedbacks_storage),
    }
