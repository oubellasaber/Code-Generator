"""Deterministic intent classification fallback.

Used when the LLM provider is unavailable or returns an unexpected answer, so
the /analyze endpoint always responds even during an outage.
"""

from __future__ import annotations

LABELS = ("explain code", "generate tests", "give feedback", "general question")

_RULES = (
    ("explain code", ("explain", "understand", "what does", "comment", "explique")),
    ("generate tests", ("test", "unit test", "pytest", "unittest", "teste")),
    ("give feedback", ("feedback", "review", "critique", "improve", "améliore")),
)


def classify_with_keywords(text: str) -> dict:
    text_value = (text or "").lower()
    for intent, keywords in _RULES:
        if any(keyword in text_value for keyword in keywords):
            return {"intent": intent, "confidence": 0.65}
    return {"intent": "general question", "confidence": 0.45}
