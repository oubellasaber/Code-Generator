"""Code generation routes."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_llm
from core.ratelimit import rate_limit
from database import get_db
from models import CodeHistory, User
from repositories import history as history_repo
from schemas.ai_schemas import CodeResponse, InputText
from services.llm.base import BaseLLMProvider

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Generation"])

_STARTER_PROMPTS = (
    "Create a calculator in Python",
    "Reverse a string in Python",
    "Find the maximum number in a list",
)


@router.get("/prompts")
def get_prompts() -> list[str]:
    """Return example prompts shown by the frontend."""
    return list(_STARTER_PROMPTS)


@router.post(
    "/generate",
    response_model=CodeResponse,
    dependencies=[Depends(rate_limit("generate", limit=20, window_seconds=60))],
)
def generate(
    payload: InputText,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: BaseLLMProvider = Depends(get_llm),
) -> CodeResponse:
    """Generate code for a prompt, reusing a previous identical result.

    ``force`` lets the Regenerate button bypass the cache while keeping the
    endpoint backward compatible for existing clients.
    """
    if not payload.force:
        existing = history_repo.find_existing(
            db, current_user.id, payload.text, payload.language
        )
        if existing:
            return CodeResponse(
                generated_code=existing.generated_code,
                explanation=existing.explanation or "",
                language=payload.language,
            )

    try:
        code = llm.generate_code(payload.text, payload.language)
    except Exception:
        logger.exception(
            "Code generation failed for user %s", current_user.username
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Code generation failed. Please try again later.",
        ) from None

    entry = CodeHistory(
        user_id=current_user.id,
        query=payload.text,
        generated_code=code,
        explanation="",
        language=payload.language,
        timestamp=datetime.now(timezone.utc),
    )
    try:
        history_repo.save(db, entry)
    except Exception:
        db.rollback()
        logger.exception("Could not save generation history")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save the generated code.",
        ) from None

    return CodeResponse(
        generated_code=code,
        explanation="",
        language=payload.language,
    )
