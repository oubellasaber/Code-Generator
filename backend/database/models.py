from sqlalchemy import Column, Integer, String, Float, Text, DateTime
from datetime import datetime
from database.database import Base

class CodeValidation(Base):
    __tablename__ = "code_validations"

    id = Column(Integer, primary_key=True)
    language = Column(String(20))
    quality_score = Column(Float)
    total_issues = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)