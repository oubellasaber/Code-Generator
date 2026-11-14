# backend/main.py
"""FastAPI application entry point.

Configuration, security and logging live in ``core/`` and are injected through
``api/deps.py``. Route modules are registered below.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_llm
from core.config import get_settings
from core.logging import RequestContextMiddleware, configure_logging
from core.ratelimit import rate_limit
from database import create_tables, get_db
from models import CodeHistory, User
from routes.auth import router as auth_router
from routes.correction_routes import router as correction_router
from routes.feedback_routes import router as feedback_router
from schemas.ai_schemas import AnalyzeRequest, CodeRequest, CodeResponse, InputText
from services.llm.base import BaseLLMProvider
from repositories import analysis as analysis_repo
from repositories import history as history_repo

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(debug=settings.debug)
    logger.info(
        "Starting %s v%s (environment=%s)",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    logger.info("LLM provider configured: %s", settings.llm_provider)
    try:
        create_tables()
    except Exception as exc:  # pragma: no cover - depends on the environment
        logger.error("Database initialization failed: %s", exc)
        logger.error("The API will start, but database endpoints will fail until it is fixed.")
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-powered code generation, explanation, validation and correction. "
            "Interactive documentation is available at /docs."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(RequestContextMiddleware)

    origins = settings.cors_origins_list
    wildcard = "*" in origins
    if wildcard:
        logger.warning(
            "CORS is configured with a wildcard origin. Credentials are disabled "
            "and this is not recommended for production."
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=not wildcard,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        request_id = getattr(request.state, "request_id", "-")
        logger.exception(
            "Unhandled exception [%s] on %s %s",
            request_id,
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "Internal server error",
                "request_id": request_id,
            },
        )

    # -------------------------------
    # Routers
    # -------------------------------
    app.include_router(auth_router)
    app.include_router(feedback_router, prefix="/api")
    app.include_router(correction_router, prefix="/api")

    # -------------------------------
    # Operational endpoints
    # -------------------------------
    @app.get("/", tags=["Operations"])
    def root():
        return {"status": "API is running 🚀", "version": settings.app_version}

    @app.get("/health", tags=["Operations"])
    def health(db: Session = Depends(get_db)):
        database_ok = True
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            database_ok = False

        return {
            "status": "ok" if database_ok else "degraded",
            "database": database_ok,
            "provider": settings.llm_provider,
            "version": settings.app_version,
            "environment": settings.app_env,
        }

    @app.get("/prompts", tags=["Generation"])
    def get_prompts():
        return [
            "Create a calculator in Python",
            "Reverse a string in Python",
            "Find the maximum number in a list",
        ]

    # -------------------------------
    # Generation
    # -------------------------------
    @app.post(
        "/generate",
        response_model=CodeResponse,
        tags=["Generation"],
        dependencies=[Depends(rate_limit("generate", limit=20, window_seconds=60))],
    )
    def generate(
        payload: InputText,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
        llm: BaseLLMProvider = Depends(get_llm),
    ) -> CodeResponse:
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
            )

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
            )
        return CodeResponse(
            generated_code=code,
            explanation="",
            language=payload.language,
        )

    # -------------------------------
    # History
    # -------------------------------
    @app.get("/history", tags=["History"])
    def get_history(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        return history_repo.list_for_user(db, current_user.id)

    # -------------------------------
    # Analysis helpers
    # -------------------------------
    @app.post(
        "/analyze",
        tags=["Analysis"],
        dependencies=[Depends(rate_limit("analyze", limit=30, window_seconds=60))],
    )
    def analyze(
        req: AnalyzeRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        # Deterministic fallback until the provider-backed classifier lands.
        text_value = req.text.lower()
        if any(
            keyword in text_value
            for keyword in ["explain", "understand", "what does", "comment"]
        ):
            intent = "explain code"
        elif any(
            keyword in text_value for keyword in ["test", "unit test", "pytest"]
        ):
            intent = "generate tests"
        elif any(
            keyword in text_value
            for keyword in ["feedback", "review", "critique", "improve"]
        ):
            intent = "give feedback"
        else:
            intent = "general question"

        try:
            analysis_repo.save(
                db,
                user_id=current_user.id,
                input_text=req.text,
                language=req.language,
                intent=intent,
            )
        except Exception:
            db.rollback()
            logger.warning("Could not persist analysis result", exc_info=True)

        return {"intent": [{"label": intent, "score": 0.95}], "score": 0.95}

    @app.post(
        "/code/explain",
        tags=["Analysis"],
        dependencies=[Depends(rate_limit("explain", limit=20, window_seconds=60))],
    )
    def explain(
        req: CodeRequest,
        current_user: User = Depends(get_current_user),
        llm: BaseLLMProvider = Depends(get_llm),
    ):
        try:
            return {"explanation": llm.explain_code(req.code, req.level or "beginner")}
        except Exception:
            logger.exception("Code explanation failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Code explanation failed. Please try again later.",
            )

    @app.post(
        "/code/feedback",
        tags=["Analysis"],
        dependencies=[Depends(rate_limit("feedback", limit=20, window_seconds=60))],
    )
    def feedback(
        req: CodeRequest,
        current_user: User = Depends(get_current_user),
        llm: BaseLLMProvider = Depends(get_llm),
    ):
        try:
            return {"feedback": llm.review_code(req.code)}
        except Exception:
            logger.exception("Code review failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Code review failed. Please try again later.",
            )

    @app.post(
        "/code/tests",
        tags=["Analysis"],
        dependencies=[Depends(rate_limit("tests", limit=20, window_seconds=60))],
    )
    def tests(
        req: CodeRequest,
        current_user: User = Depends(get_current_user),
        llm: BaseLLMProvider = Depends(get_llm),
    ):
        try:
            return {"tests": llm.generate_tests(req.code)}
        except Exception:
            logger.exception("Unit test generation failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unit test generation failed. Please try again later.",
            )

    return app


app = create_app()
