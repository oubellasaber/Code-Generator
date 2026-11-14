from sqlalchemy.orm import Session
from . import models, schemas
from .auth import get_password_hash

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_analysis(db: Session, analysis: schemas.AnalysisCreate, user_id: int, nlp_result: dict):
    db_analysi.s = models.Analysis(
        user_id=user_id,
        input_text=analysis.input_text,
        language=analysis.language,  # Déjà en majuscule
        intent=nlp_result["intent"],
        entities=nlp_result["entities"],
        generated_code=nlp_result.get("generated_code", "")
    )
    db.add(db_analysis)
    db.commit()
    db.refresh(db_analysis)
    return db_analysis

def get_user_analyses(db: Session, user_id: int, skip: int = 0, limit: int = 50):
    return db.query(models.Analysis).filter(
        models.Analysis.user_id == user_id
    ).order_by(
        models.Analysis.created_at.desc()
    ).offset(skip).limit(limit).all()

def get_analysis_by_id(db: Session, analysis_id: int):
    return db.query(models.Analysis).filter(models.Analysis.id == analysis_id).first()