"""Generation history routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
from core.ratelimit import rate_limit
from database import get_db
from models import User
from repositories import history as history_repo

router = APIRouter(tags=["History"])


@router.get(
    "/history",
    response_model=None,
    dependencies=[Depends(rate_limit("history", limit=60, window_seconds=60))],
)
def get_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    """Return the authenticated user's generation history, newest first."""
    return history_repo.list_for_user(db, current_user.id)
