# backend/database.py
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

load_dotenv()

# ====================== DATABASE CONFIG ======================
import os
db_host = os.getenv("DB_HOST", "localhost")
db_port = os.getenv("DB_PORT", "3306")
db_user = os.getenv("DB_USER", "root")
db_pass = os.getenv("DB_PASSWORD", "admin")
db_name = os.getenv("DB_NAME", "codehistory")

DATABASE_URL = os.getenv("DATABASE_URL", f"mysql+pymysql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}")

engine = create_engine(
    DATABASE_URL,
    echo=True,              # set False in production
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    connect_args={"connect_timeout": 10}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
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
def check_database_connection():
    """
    Test database connection
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✅ Database connection successful")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


def create_tables():
    """
    Create ALL tables (yours + friend's)
    """
    import models
    import models_extra  # IMPORTANT: load all models

    print("🔄 Creating tables in database: codehistory")
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    print("✅ Tables created successfully:")
    for table in tables:
        print(f"   - {table}")

    return tables
