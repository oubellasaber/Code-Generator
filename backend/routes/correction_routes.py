from fastapi import APIRouter
from models_extra.feedback import ValidationRequest
from ai.correction_model import get_correction_model

router = APIRouter(
    prefix="/correction",
    tags=["Correction"]
)

@router.post("/")
def correct_code(payload: ValidationRequest):
    model = get_correction_model()
    result = model.correct_code(payload.code, payload.language)
    return result