from pydantic import BaseModel, Field

from core.config import get_settings

_settings = get_settings()


class InputText(BaseModel):
    text: str = Field(min_length=1, max_length=_settings.max_prompt_chars)
    language: str = Field(default="python", min_length=1, max_length=20)
    force: bool = Field(
        default=False,
        description="Bypass the cached result and call the provider again.",
    )


class CodeResponse(BaseModel):
    generated_code: str
    explanation: str
    language: str
    success: bool = True


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=_settings.max_prompt_chars)
    language: str | None = Field(default=None, max_length=20)


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=_settings.max_code_chars)
    level: str | None = Field(default="beginner", max_length=20)
