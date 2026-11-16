"""Analysis routes: intent classification, explanation, review and tests."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_llm
from core.ratelimit import rate_limit
from database import get_db
from models import User
from repositories import analysis as analysis_repo
from schemas.ai_schemas import AnalyzeRequest, CodeRequest
from services.intent import LABELS, classify_with_keywords
from services.llm.base import BaseLLMProvider

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Analysis"])


def _classify_intent(llm: BaseLLMProvider, text: str) -> tuple[str, float, str]:
    """Classify with the LLM, falling back to deterministic keywords.

    Returns (intent, confidence, source). The endpoint must never fail just
    because the provider is down or returns an unexpected label.
    """
    try:
        result = llm.classify_intent(text)
        intent = str(result.get("intent", "")).strip().lower()
        if intent in LABELS:
            confidence = float(result.get("confidence", 0.7))
            return intent, max(0.0, min(confidence, 1.0)), "llm"
        logger.warning("Provider returned unknown intent label: %r", intent)
    except Exception:
        logger.warning("LLM intent classification failed", exc_info=True)

    fallback = classify_with_keywords(text)
    return fallback["intent"], fallback["confidence"], "keyword"


@router.post(
    "/analyze",
    dependencies=[Depends(rate_limit("analyze", limit=30, window_seconds=60))],
)
def analyze(
    req: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: BaseLLMProvider = Depends(get_llm),
) -> dict:
    """Classify the user's request and persist the analysis."""
    intent, confidence, source = _classify_intent(llm, req.text)

    try:
        analysis_repo.save(
            db,
            user_id=current_user.id,
            input_text=req.text,
            language=req.language,
            intent=intent,
            entities={"confidence": confidence, "source": source},
        )
    except Exception:
        db.rollback()
        logger.warning("Could not persist analysis result", exc_info=True)

    return {"intent": [{"label": intent, "score": confidence}], "score": confidence}


@router.post(
    "/code/explain",
    dependencies=[Depends(rate_limit("explain", limit=20, window_seconds=60))],
)
def explain(
    req: CodeRequest,
    current_user: User = Depends(get_current_user),
    llm: BaseLLMProvider = Depends(get_llm),
) -> dict:
    """Explain a code snippet at the requested level."""
    try:
        return {"explanation": llm.explain_code(req.code, req.level or "beginner")}
    except Exception:
        logger.exception("Code explanation failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Code explanation failed. Please try again later.",
        ) from None


@router.post(
    "/code/feedback",
    dependencies=[Depends(rate_limit("feedback", limit=20, window_seconds=60))],
)
def feedback(
    req: CodeRequest,
    current_user: User = Depends(get_current_user),
    llm: BaseLLMProvider = Depends(get_llm),
) -> dict:
    """Review a code snippet and return qualitative feedback."""
    try:
        return {"feedback": llm.review_code(req.code)}
    except Exception:
        logger.exception("Code review failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Code review failed. Please try again later.",
        ) from None


@router.post(
    "/code/tests",
    dependencies=[Depends(rate_limit("tests", limit=20, window_seconds=60))],
)
def tests(
    req: CodeRequest,
    current_user: User = Depends(get_current_user),
    llm: BaseLLMProvider = Depends(get_llm),
) -> dict:
    """Generate unit tests for a code snippet."""
    try:
        return {"tests": llm.generate_tests(req.code)}
    except Exception:
        logger.exception("Unit test generation failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unit test generation failed. Please try again later.",
        ) from None
