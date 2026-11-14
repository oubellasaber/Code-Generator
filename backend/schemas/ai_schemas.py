from pydantic import BaseModel

class InputText(BaseModel):
    text: str
    language: str = "python"

class CodeResponse(BaseModel):
    generated_code: str
    explanation: str
    language: str
    success: bool = True
