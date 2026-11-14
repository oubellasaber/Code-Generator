from fastapi import APIRouter
from models_extra.feedback import ValidationRequest
from services.llm import get_llm_provider

router = APIRouter(
    prefix="/correction",
    tags=["Correction"]
)

@router.post("/")
def correct_code(payload: ValidationRequest):
    llm = get_llm_provider()
    corrected = llm.correct_code(payload.code, payload.language)
    return {
        "original_code": payload.code,
        "corrected_code": corrected,
        "language": payload.language,
        "model": getattr(llm, "model", "NVIDIA NIM")
    }
