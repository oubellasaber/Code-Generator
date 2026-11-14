# endpoints.py - VERSION COMPLÈTE AVEC TOUS LES ENDPOINTS

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import logging
import time
from . import schemas, crud, auth
from .database import get_db
from .nlp_processor import code_generator

logger = logging.getLogger(__name__)
router = APIRouter()

# ====================== AUTHENTIFICATION ======================

@router.post("/register", response_model=schemas.UserResponse)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """
    Inscription d'un nouvel utilisateur
    """
    db_user = crud.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    db_user_email = crud.get_user_by_email(db, email=user.email)
    if db_user_email:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    return crud.create_user(db=db, user=user)

@router.post("/login", response_model=schemas.Token)
def login(form_data: schemas.UserLogin, db: Session = Depends(get_db)):
    """
    Connexion utilisateur et récupération du token JWT
    """
    user = auth.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = auth.create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

# ====================== NOUVEL ENDPOINT: GÉNÉRATION DIRECTE ======================

@router.post("/generate", response_model=schemas.NLPResult)
def generate_code(
    request: schemas.CodeGenerationRequest,
    current_user: schemas.UserResponse = Depends(auth.get_current_user)
):
    """
    Génère du code à partir d'une description (sans sauvegarde en base)
    
    Exemple de requête:
    {
        "description": "Create a function that adds two numbers",
        "language": "python"
    }
    """
    try:
        logger.info(f"Génération de code demandée par {current_user.username}")
        start_time = time.time()
        
        # Traitement NLP
        result = code_generator.process(
            text=request.description,
            target_language=request.language.value
        )
        
        processing_time = time.time() - start_time
        
        # Ajouter le temps de traitement et l'utilisateur
        result["processing_time"] = processing_time
        result["user_id"] = current_user.id
        result["username"] = current_user.username
        
        logger.info(f"✅ Code généré en {processing_time:.2f}s - Méthode: {result['generation_method']}")
        logger.info(f"📊 Détails: Langue={result['target_language']}, Confiance={result['confidence']:.2f}")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ Erreur génération code: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": str(e),
                "message": "Erreur lors de la génération du code",
                "suggestion": "Essayez avec une description plus simple"
            }
        )

# ====================== ANALYSE AVEC SAUVEGARDE ======================

@router.post("/analyze", response_model=schemas.AnalysisResponse)
def analyze_text(
    analysis: schemas.AnalysisCreate,
    current_user: schemas.UserResponse = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Analyse du texte et génération de code avec sauvegarde en base de données
    """
    try:
        start_time = time.time()
        
        # Normaliser la langue
        target_lang = analysis.language.value.lower() if hasattr(analysis.language, 'value') else analysis.language.lower()
        
        nlp_result = code_generator.process(
            text=analysis.input_text,
            target_language=target_lang
        )
        
        processing_time = time.time() - start_time
        logger.info(f"Analysis completed in {processing_time:.2f}s using {nlp_result['generation_method']}")
        
        # Sauvegarder l'analyse en base de données
        db_analysis = crud.create_analysis(
            db=db,
            analysis=analysis,
            user_id=current_user.id,
            nlp_result=nlp_result
        )
        
        return db_analysis
        
    except Exception as e:
        logger.error(f"Error in analyze_text: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ====================== ENDPOINTS EXISTANTS ======================

@router.get("/analyses", response_model=List[schemas.AnalysisResponse])
def get_analyses(
    skip: int = 0,
    limit: int = 50,
    current_user: schemas.UserResponse = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupère les analyses de l'utilisateur connecté
    """
    analyses = crud.get_user_analyses(
        db=db,
        user_id=current_user.id,
        skip=skip,
        limit=limit
    )
    return analyses

@router.post("/analyze/direct", response_model=schemas.NLPResult)
def analyze_direct(analysis: schemas.AnalysisCreate):
    """
    Analyse sans sauvegarde en base (pour tests)
    """
    try:
        start_time = time.time()
        
        # Convertir en minuscule pour le NLP processor
        target_lang = analysis.language.lower()
        
        nlp_result = code_generator.process(
            text=analysis.input_text,
            target_language=target_lang
        )
        
        processing_time = time.time() - start_time
        nlp_result["processing_time"] = processing_time
        
        return schemas.NLPResult(**nlp_result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate-code", response_model=schemas.CodeGenerationResponse)
def generate_code_direct(
    request: schemas.CodeGenerationRequest,
    current_user: schemas.UserResponse = Depends(auth.get_current_user)
):
    """
    Générer du code directement (ancienne méthode)
    """
    try:
        start_time = time.time()
        
        # Convertir en minuscule pour le NLP processor
        target_lang = request.language.lower()
        
        if request.use_model and code_generator.model_loaded:
            intent, _ = code_generator.extract_intent(request.description)
            generated_code = code_generator.generate_with_model(
                request.description,
                target_lang,
                intent
            )
            method = "pre_trained_model"
        else:
            intent, _ = code_generator.extract_intent(request.description)
            generated_code = code_generator.generate_with_template(
                request.description,
                target_lang,
                intent
            )
            method = "template"
        
        processing_time = time.time() - start_time
        
        return schemas.CodeGenerationResponse(
            generated_code=generated_code,
            language=request.language,
            generation_method=method,
            processing_time=processing_time,
            model_used=code_generator.model_name if code_generator.model_loaded else "template"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
def health_check():
    """
    Vérification de l'état de l'API
    """
    return {
        "status": "healthy",
        "service": "nlp-analyzer",
        "version": "2.0.0",
        "model_loaded": code_generator.model_loaded,
        "model_name": code_generator.model_name if hasattr(code_generator, 'model_name') else "template",
        "endpoints_active": [
            "/api/register",
            "/api/login", 
            "/api/analyze",
            "/api/generate",
            "/api/analyses",
            "/api/analyze/direct",
            "/api/generate-code",
            "/api/health",
            "/api/me"
        ]
    }

@router.get("/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: schemas.UserResponse = Depends(auth.get_current_user)):
    """
    Récupère les informations de l'utilisateur connecté
    """
    return current_user

@router.get("/model-status")
def model_status():
    """
    Vérifie l'état du modèle de génération de code
    """
    return {
        "model_loaded": code_generator.model_loaded,
        "model_name": code_generator.model_name if hasattr(code_generator, 'model_name') else "N/A",
        "device": code_generator.device if hasattr(code_generator, 'device') else "cpu",
        "generation_methods": ["template", "pre_trained_model"],
        "supported_languages": ["python", "java"],
        "supported_intents": list(code_generator.intent_patterns.keys()) if hasattr(code_generator, 'intent_patterns') else []
    }