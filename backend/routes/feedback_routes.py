"""
Routes API pour le système de feedback
"""
from fastapi import APIRouter, HTTPException
from typing import Dict
from models_extra.feedback import (
    ValidationRequest,
    ValidationResponse,
    FeedbackRequest,
    FeedbackResponse,
    Annotation
)
from ai.validation_model import get_validation_model
from datetime import datetime

# Créer le router
router = APIRouter(
    prefix="/feedback",
    tags=["feedback"]
)

# Stockage temporaire en mémoire (pour tests sans DB)
feedbacks_storage = []

@router.post("/validate", response_model=ValidationResponse)
async def validate_code(request: ValidationRequest):
    """
    Valide le code source avec le modèle IA
    
    Args:
        request: Requête contenant le code à valider
        
    Returns:
        ValidationResponse: Résultat de la validation
    """
    try:
        # Obtenir le modèle de validation
        validator = get_validation_model()
        
        # Valider le code
        result = validator.validate_code(request.code, request.language)
        
        # Convertir en réponse Pydantic
        response = ValidationResponse(
            valid=result["valid"],
            quality_score=result["quality_score"],
            annotations=[Annotation(**ann) for ann in result["annotations"]],
            total_issues=result["total_issues"],
            language=result["language"],
            model=result["model"]
        )
        
        return response
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la validation: {str(e)}"
        )

@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest):
    """
    Soumet un feedback utilisateur
    
    Args:
        request: Feedback de l'utilisateur
        
    Returns:
        FeedbackResponse: Confirmation de la soumission
    """
    try:
        # Pour l'instant, stocker en mémoire
        type_val = request.type.value if hasattr(request.type, "value") else str(request.type or "positive")
        feedback_data = {
            "id": len(feedbacks_storage) + 1,
            "code_id": request.code_id,
            "type": type_val,
            "comment": request.comment,
            "rating": request.rating,
            "timestamp": str(datetime.now())
        }
        
        feedbacks_storage.append(feedback_data)
        
        return FeedbackResponse(
            success=True,
            message="Feedback enregistré avec succès",
            feedback_id=str(feedback_data["id"])
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'enregistrement: {str(e)}"
        )

@router.get("/feedbacks/{code_id}")
async def get_feedbacks(code_id: str):
    """
    Récupère les feedbacks pour un code donné
    
    Args:
        code_id: ID du code
        
    Returns:
        Dict: Liste des feedbacks
    """
    # Filtrer les feedbacks pour ce code
    code_feedbacks = [
        fb for fb in feedbacks_storage 
        if fb["code_id"] == code_id
    ]
    
    return {
        "code_id": code_id,
        "total": len(code_feedbacks),
        "feedbacks": code_feedbacks
    }

@router.get("/health")
async def health_check():
    """Vérification de santé de l'API"""
    return {
        "status": "healthy",
        "model": "CodeBERT",
        "feedbacks_count": len(feedbacks_storage)
    }