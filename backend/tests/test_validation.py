from __future__ import annotations

from services.validation import validate_code

CLEAN_PYTHON = '''"""Utility module."""


def add(a, b):
    """Return the sum of two numbers."""
    try:
        return a + b
    except TypeError:
        return 0
'''


def test_clean_python_code_is_valid():
    result = validate_code(CLEAN_PYTHON)
    assert result["valid"] is True
    assert result["quality_score"] >= 9
    assert result["language"] == "python"
    assert result["model"] == "static-analysis"
    assert result["total_issues"] == len(result["annotations"])


def test_python_syntax_error_is_invalid_and_scores_zero():
    result = validate_code("def add(a, b)\n    return a + b\n")
    assert result["valid"] is False
    assert result["quality_score"] == 0.0
    assert result["annotations"][0]["severity"] == "critical"
    assert "Syntax error" in result["annotations"][0]["message"]


def test_java_unbalanced_delimiters_are_detected():
    broken = validate_code("class A { void f() { }", language="java")
    assert broken["valid"] is False
    assert "Unclosed delimiter" in broken["annotations"][0]["message"]

    balanced = validate_code("class A { void f() { } }", language="java")
    assert balanced["valid"] is True


def test_risky_python_patterns_are_flagged():
    result = validate_code(
        "def login(password):\n"
        "    password = 'supersecret'\n"
        "    return eval(password)\n"
    )
    messages = " ".join(item["message"].lower() for item in result["annotations"])
    assert "hardcoded secret" in messages
    assert "eval()" in messages
    assert result["quality_score"] < 10


def test_annotations_have_a_stable_shape():
    result = validate_code("def f(  ):\n    return 1   \n")
    for annotation in result["annotations"]:
        assert set(annotation) == {"line", "type", "severity", "message"}
        assert isinstance(annotation["line"], int)
        assert annotation["severity"] in {
            "critical",
            "high",
            "medium",
            "low",
            "info",
        }
