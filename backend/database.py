# backend/database.py
"""Database engine, session factory and schema bootstrap helpers."""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from core.config import get_settings

settings = get_settings()
DATABASE_URL = settings.sqlalchemy_url

_engine_kwargs: dict = {
    "echo": settings.db_echo,
    "pool_pre_ping": True,
}

if DATABASE_URL.startswith("sqlite"):
    # SQLite does not support server-side pool sizing in the same way.
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs.update(
        pool_size=5,
        max_overflow=10,
        connect_args={"connect_timeout": 10},
    )

engine = create_engine(DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# ====================== BASE ======================
Base = declarative_base()


# ====================== DEPENDENCY ======================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ====================== DATABASE TOOLS ======================
def check_database_connection() -> bool:
    """Test the database connection."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✅ Database connection successful")
        return True
    except Exception as exc:  # pragma: no cover - environment dependent
        print(f"❌ Database connection failed: {exc}")
        return False


def create_tables():
    """Create all tables (main models + feedback models)."""
    import models
    import models_extra  # noqa: F401 - ensure all models are registered

    # One-time compatibility: the legacy code_validations table predates the
    # user_id column and was never written to, so recreating it is safe.
    inspector = inspect(engine)
    if "code_validations" in inspector.get_table_names():
        columns = {
            column["name"]
            for column in inspector.get_columns("code_validations")
        }
        if "user_id" not in columns:
            print(
                "⚠️ Legacy code_validations table found without user_id; "
                "recreating it."
            )
            models.CodeValidation.__table__.drop(bind=engine, checkfirst=True)

    print(f"🔄 Creating tables in database: {settings.db_name}")
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    print("✅ Tables created successfully:")
    for table in tables:
        print(f"   - {table}")

    return tables
