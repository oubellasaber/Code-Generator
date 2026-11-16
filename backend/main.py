# backend/main.py
"""FastAPI application entry point.

Configuration, security and logging live in ``core/`` and are injected through
``api/deps.py``. Endpoints are organised in ``routes/``; this module only wires
the application together.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.config import get_settings
from core.logging import RequestContextMiddleware, configure_logging
from database import create_tables, get_db
from routes.analysis import router as analysis_router
from routes.auth import router as auth_router
from routes.correction_routes import router as correction_router
from routes.feedback_routes import router as feedback_router
from routes.generate import router as generate_router
from routes.history import router as history_router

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

    if settings.auto_create_tables:
        try:
            create_tables()
        except Exception as exc:  # pragma: no cover - depends on the environment
            logger.error("Database initialization failed: %s", exc)
            logger.error(
                "The API will start, but database endpoints will fail until it is fixed."
            )
    else:
        logger.info("AUTO_CREATE_TABLES is disabled; skipping schema bootstrap")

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
    app.include_router(generate_router)
    app.include_router(history_router)
    app.include_router(analysis_router)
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

    return app


app = create_app()
