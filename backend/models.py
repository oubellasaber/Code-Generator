# backend/models.py
from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base

# ==========================================================
# ====================== YOUR TABLES =======================
# ==========================================================

# ---------------------- USER ----------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True)
    email = Column(String(100), unique=True, index=True)
    hashed_password = Column(String(255))
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_code = Column(String(64), nullable=True)
    verification_code_expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    analyses = relationship(
        "Analysis",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    code_histories = relationship(
        "CodeHistory",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    feedbacks = relationship(
        "Feedback",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    validations = relationship(
        "CodeValidation",
        back_populates="user",
    )

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', email='{self.email}')>"


# ---------------------- ANALYSIS ----------------------
class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    input_text = Column(Text)
    language = Column(String(20))
    intent = Column(String(255))
    entities = Column(JSON)
    generated_code = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="analyses")

    def __repr__(self):
        return (
            f"<Analysis(id={self.id}, user_id={self.user_id}, "
            f"language='{self.language}', intent='{self.intent}')>"
        )


# ---------------------- CODE HISTORY ----------------------
class CodeHistory(Base):
    __tablename__ = "code_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    query = Column(Text, nullable=False)
    generated_code = Column(Text, nullable=False)
    explanation = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    language = Column(String(50), nullable=True)

    user = relationship("User", back_populates="code_histories")

    def __repr__(self):
        return f"<CodeHistory(id={self.id}, user_id={self.user_id}, language='{self.language}')>"


# ==========================================================
# ==================== FRIEND'S TABLE ======================
# ==========================================================

# ---------------------- CODE VALIDATION ----------------------
class CodeValidation(Base):
    __tablename__ = "code_validations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    language = Column(String(20))
    quality_score = Column(Float)
    total_issues = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="validations")

    def __repr__(self):
        return (
            f"<CodeValidation(id={self.id}, language='{self.language}', "
            f"quality_score={self.quality_score})>"
        )


# ---------------------- FEEDBACK ----------------------
class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    code_id = Column(String(100), nullable=False, index=True)
    type = Column(String(20), nullable=False, default="positive")
    comment = Column(Text, nullable=True)
    rating = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="feedbacks")

    def __repr__(self):
        return (
            f"<Feedback(id={self.id}, code_id='{self.code_id}', "
            f"type='{self.type}', rating={self.rating})>"
        )


# ==========================================================
# ====================== HELPERS ===========================
# ==========================================================

def get_all_models():
    """
    Return all model classes
    """
    return [
        User,
        Analysis,
        CodeHistory,
        CodeValidation,
        Feedback
    ]


def get_table_names():
    """
    Return all table names
    """
    return [model.__tablename__ for model in get_all_models()]


def get_model_by_table_name(table_name):
    """
    Get model class by table name
    """
    for model in get_all_models():
        if model.__tablename__ == table_name:
            return model
    return None


def print_model_info():
    """
    Debug helper: print model structure
    """
    print("=" * 60)
    print("DATABASE MODELS INFORMATION - codehistory")
    print("=" * 60)

    for model in get_all_models():
        print(f"\n📋 Table: {model.__tablename__}")
        print(f"   Class: {model.__name__}")
        print("   Columns:")
        for column in model.__table__.columns:
            nullable = "NULL" if column.nullable else "NOT NULL"
            print(f"     - {column.name}: {column.type} ({nullable})")

    print(f"\n✅ Total tables: {len(get_all_models())}")
    print("=" * 60)
