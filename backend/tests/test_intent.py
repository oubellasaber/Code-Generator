from __future__ import annotations

import pytest

from services.intent import LABELS, classify_with_keywords


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Please explain this function", "explain code"),
        ("I want to understand what does this do", "explain code"),
        ("Write unit tests with pytest", "generate tests"),
        ("Review my code and give feedback", "give feedback"),
        ("How do I center a div?", "general question"),
    ],
)
def test_keyword_fallback_labels(text, expected):
    result = classify_with_keywords(text)
    assert result["intent"] == expected
    assert result["intent"] in LABELS
    assert 0.0 <= result["confidence"] <= 1.0


def test_unknown_text_falls_back_to_general_question():
    assert classify_with_keywords("")["intent"] == "general question"
