"""
Modèle de données pour les feedbacks
(Pour l'instant, sans base de données - juste structure)
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

from core.config import get_settings

_settings = get_settings()

class FeedbackType(str, Enum):
    """Types de feedback"""
    POSITIVE = "positive"
    NEGATIVE = "negative"
    SUGGESTION = "suggestion"

class SeverityLevel(str, Enum):
    """Niveaux de sévérité"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

class Annotation(BaseModel):
    """Modèle pour une annotation de code"""
    line: int = Field(default=0, description="Numéro de ligne")
    type: str = Field(..., description="Type d'annotation")
    severity: str = Field(default="info", description="Niveau de sévérité")
    message: str = Field(..., description="Message de l'annotation")

class ValidationRequest(BaseModel):
    """Requête de validation de code"""
    code: str = Field(
        ...,
        min_length=1,
        max_length=_settings.max_code_chars,
        description="Code source à valider",
    )
    language: str = Field(
        default="python", max_length=20, description="Langage de programmation"
    )
    code_id: Optional[str] = Field(
        None, max_length=100, description="ID du code (optionnel)"
    )

class ValidationResponse(BaseModel):
    """Réponse de validation"""
    valid: bool = Field(..., description="Code valide ou non")
    quality_score: float = Field(..., description="Score de qualité (0-10)")
    annotations: List[Annotation] = Field(default=[], description="Liste des annotations")
    total_issues: int = Field(..., description="Nombre total de problèmes")
    language: str = Field(..., description="Langage")
    model: str = Field(..., description="Modèle utilisé")

class FeedbackRequest(BaseModel):
    """Requête pour soumettre un feedback"""
    code_id: Optional[str] = Field("default", max_length=100, description="ID du code")
    type: Optional[str] = Field("positive", max_length=20, description="Type de feedback")
    comment: Optional[str] = Field(None, max_length=2000, description="Commentaire")
    rating: Optional[int] = Field(5, ge=0, le=5, description="Note de 1 à 5")

class FeedbackResponse(BaseModel):
    """Réponse après soumission de feedback"""
    success: bool = Field(..., description="Succès de l'opération")
    message: str = Field(..., description="Message de confirmation")
    feedback_id: Optional[str] = Field(None, description="ID du feedback créé")