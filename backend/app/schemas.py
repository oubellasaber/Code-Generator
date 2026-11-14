from pydantic import BaseModel, EmailStr, validator, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class LanguageType(str, Enum):
    PYTHON = "python"
    JAVA = "java"

class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Nom d'utilisateur")
    email: EmailStr = Field(..., description="Adresse email valide")

class UserCreate(UserBase):
    password: str = Field(..., min_length=6, description="Mot de passe (minimum 6 caractères)")

class UserLogin(BaseModel):
    username: str = Field(..., description="Nom d'utilisateur")
    password: str = Field(..., description="Mot de passe")

class UserResponse(UserBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class AnalysisBase(BaseModel):
    input_text: str = Field(..., min_length=5, max_length=1000, description="Description du code à générer")
    language: LanguageType = Field(default=LanguageType.PYTHON, description="Langage de programmation cible")
    
    @validator('language')
    def normalize_language(cls, v):
        # Normaliser la langue
        v_upper = v.upper()
        if v_upper in ["PYTHON", "JAVA"]:
            return v_upper
        # Valeur par défaut
        return "PYTHON"

class AnalysisCreate(AnalysisBase):
    pass

class AnalysisResponse(BaseModel):
    id: int
    user_id: int
    input_text: str
    language: str
    intent: str
    entities: Dict[str, Any]
    generated_code: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class NLPResult(BaseModel):
    intent: str = Field(..., description="Intention détectée (ex: create_function, define_class)")
    entities: Dict[str, Any] = Field(..., description="Entités extraites du texte")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confiance de la détection (0.0 à 1.0)")
    source_language: str = Field(..., description="Langue source détectée (french/english)")
    generated_code: str = Field(..., description="Code généré")
    target_language: str = Field(..., description="Langage de programmation cible")
    generation_method: str = Field(..., description="Méthode utilisée (template/pre_trained_model)")
    model_used: Optional[str] = Field(None, description="Nom du modèle utilisé")
    processing_time: Optional[float] = Field(None, description="Temps de traitement en secondes")
    user_id: Optional[int] = Field(None, description="ID de l'utilisateur")
    username: Optional[str] = Field(None, description="Nom d'utilisateur")
    
    class Config:
        from_attributes = True
        protected_namespaces = () 
        

class CodeGenerationRequest(BaseModel):
    description: str = Field(..., min_length=5, max_length=500, description="Description du code à générer")
    language: LanguageType = Field(default=LanguageType.PYTHON, description="Langage de programmation cible")
    use_model: bool = Field(default=True, description="Utiliser le modèle pré-entraîné si disponible")
    
    @validator('description')
    def validate_description(cls, v):
        if len(v.strip()) < 5:
            raise ValueError("La description doit contenir au moins 5 caractères")
        return v.strip()

class CodeGenerationResponse(BaseModel):
    generated_code: str = Field(..., description="Code généré")
    language: str = Field(..., description="Langage de programmation")
    generation_method: str = Field(..., description="Méthode de génération")
    processing_time: float = Field(..., description="Temps de traitement en secondes")
    tokens_generated: Optional[int] = Field(None, description="Nombre de tokens générés")
    model_used: Optional[str] = Field(None, description="Nom du modèle utilisé")
    intent: Optional[str] = Field(None, description="Intention détectée")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Confiance de la détection")
    
    class Config:
        from_attributes = True

# Pour le nouvel endpoint /generate
class GenerateCodeRequest(BaseModel):
    description: str = Field(..., min_length=5, max_length=500, description="Description du code à générer")
    language: LanguageType = Field(default=LanguageType.PYTHON, description="Langage de programmation cible")
    use_advanced: bool = Field(default=False, description="Forcer l'utilisation du modèle avancé")
    
    class Config:
        json_schema_extra = {
            "example": {
                "description": "Create a function that adds two numbers",
                "language": "python",
                "use_advanced": False
            }
        }

class GenerateCodeResponse(BaseModel):
    success: bool = Field(default=True, description="Succès de l'opération")
    intent: str = Field(..., description="Intention détectée")
    entities: Dict[str, Any] = Field(..., description="Entités extraites")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confiance de la détection")
    source_language: str = Field(..., description="Langue source détectée")
    generated_code: str = Field(..., description="Code généré")
    target_language: str = Field(..., description="Langage de programmation cible")
    generation_method: str = Field(..., description="Méthode de génération")
    model_used: str = Field(..., description="Nom du modèle utilisé")
    processing_time: float = Field(..., description="Temps de traitement en secondes")
    suggestions: Optional[List[str]] = Field(None, description="Suggestions d'amélioration")
    
    class Config:
        from_attributes = True

# Pour la réponse d'erreur standardisée
class ErrorResponse(BaseModel):
    error: str = Field(..., description="Message d'erreur")
    detail: Optional[str] = Field(None, description="Détails supplémentaires")
    suggestion: Optional[str] = Field(None, description="Suggestion pour résoudre l'erreur")
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "Invalid input",
                "detail": "The description must be at least 5 characters long",
                "suggestion": "Please provide a more detailed description"
            }
        }

# Pour les statistiques
class GenerationStats(BaseModel):
    total_generations: int = Field(..., description="Nombre total de générations")
    by_language: Dict[str, int] = Field(..., description="Générations par langage")
    by_intent: Dict[str, int] = Field(..., description="Générations par intention")
    avg_confidence: float = Field(..., description="Confiance moyenne")
    avg_processing_time: float = Field(..., description="Temps moyen de traitement")
    
    class Config:
        from_attributes = True

# Pour les entités détaillées
class EntityDetail(BaseModel):
    name: str = Field(..., description="Nom de l'entité")
    value: Any = Field(..., description="Valeur de l'entité")
    type: str = Field(..., description="Type de l'entité")
    confidence: Optional[float] = Field(None, description="Confiance de l'extraction")

class DetailedEntities(BaseModel):
    function_name: Optional[EntityDetail] = Field(None, description="Nom de la fonction")
    class_name: Optional[EntityDetail] = Field(None, description="Nom de la classe")
    parameters: List[EntityDetail] = Field(default_factory=list, description="Paramètres")
    return_type: Optional[EntityDetail] = Field(None, description="Type de retour")
    description: EntityDetail = Field(..., description="Description originale")

# Pour la validation de code
class CodeValidationRequest(BaseModel):
    code: str = Field(..., description="Code à valider")
    language: LanguageType = Field(..., description="Langage du code")

class CodeValidationResponse(BaseModel):
    valid: bool = Field(..., description="Validité du code")
    errors: Optional[List[str]] = Field(None, description="Erreurs trouvées")
    warnings: Optional[List[str]] = Field(None, description="Avertissements")
    suggestions: Optional[List[str]] = Field(None, description="Suggestions d'amélioration")
    
    class Config:
        from_attributes = True