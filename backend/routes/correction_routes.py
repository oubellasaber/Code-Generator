from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from api.deps import require_tool_access
from core.ratelimit import rate_limit
from models import User
from models_extra.feedback import ValidationRequest
from services.llm import get_llm_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/correction", tags=["Correction"])


@router.post(
    "/",
    dependencies=[Depends(rate_limit("correction", limit=10, window_seconds=60))],
)
def correct_code(
    payload: ValidationRequest,
    current_user: User | None = Depends(require_tool_access),
):
    try:
        llm = get_llm_provider()
        corrected = llm.correct_code(payload.code, payload.language)
    except Exception:
        logger.exception("Code correction failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Code correction failed. Please try again later.",
        ) from None

    return {
        "original_code": payload.code,
        "corrected_code": corrected,
        "language": payload.language,
        "model": getattr(llm, "model", "NVIDIA NIM"),
    }
