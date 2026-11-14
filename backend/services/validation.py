"""Transparent static code validation.

The previous implementation derived a "quality score" from the variance of
CodeBERT embeddings, which was neither explainable nor reliable. This module
uses real syntax parsing (Python AST, delimiter checks for Java) plus a small,
documented rubric. CodeBERT remains available as an optional signal through
VALIDATION_MODE=codebert.
"""

from __future__ import annotations

import ast
import logging
import re
from typing import Any

from core.config import get_settings

logger = logging.getLogger(__name__)

SEVERITY_PENALTY = {
    "critical": 3.0,
    "high": 2.0,
    "medium": 0.75,
    "low": 0.25,
    "info": 0.0,
}

MAX_LINE_LENGTH = 120
MAX_ANNOTATIONS = 100

_SECRET_PATTERN = re.compile(
    r"(password|passwd|secret|api[_-]?key|token)\s*=\s*['\"][^'\"]{4,}['\"]",
    re.IGNORECASE,
)
_NONE_COMPARISON = re.compile(r"(!=|==)\s*None")


def _annotation(line: int, type_: str, severity: str, message: str) -> dict:
    return {
        "line": max(0, int(line or 0)),
        "type": type_,
        "severity": severity,
        "message": message,
    }


def _check_python_syntax(code: str) -> tuple[bool, list[dict]]:
    try:
        ast.parse(code)
        return True, []
    except SyntaxError as exc:
        return False, [
            _annotation(
                exc.lineno or 0,
                "error",
                "critical",
                f"Syntax error: {exc.msg}",
            )
        ]


def _strip_java_literals(code: str) -> str:
    """Remove strings, chars and comments before delimiter checks."""
    code = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
    code = re.sub(r"'(?:\\.|[^'\\])*'", "''", code)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    code = re.sub(r"//[^\n]*", "", code)
    return code


def _check_java_delimiters(code: str) -> tuple[bool, list[dict]]:
    cleaned = _strip_java_literals(code)
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    line = 1

    for index, char in enumerate(cleaned):
        if char == "\n":
            line += 1
        elif char in "([{":
            stack.append((char, line))
        elif char in ")]}":
            if not stack or stack[-1][0] != pairs[char]:
                return False, [
                    _annotation(
                        line,
                        "error",
                        "critical",
                        f"Unbalanced delimiter '{char}'.",
                    )
                ]
            stack.pop()

    if stack:
        opener, opener_line = stack[-1]
        return False, [
            _annotation(
                opener_line,
                "error",
                "critical",
                f"Unclosed delimiter '{opener}'.",
            )
        ]
    return True, []


def _check_common_style(code: str, language: str) -> list[dict]:
    annotations: list[dict] = []
    lines = code.splitlines()

    for line_number, line in enumerate(lines, start=1):
        if len(line) > MAX_LINE_LENGTH:
            annotations.append(
                _annotation(
                    line_number,
                    "warning",
                    "low",
                    f"Line too long ({len(line)} characters, recommended max "
                    f"{MAX_LINE_LENGTH}).",
                )
            )
        if line.rstrip() != line and line.strip():
            annotations.append(
                _annotation(
                    line_number,
                    "warning",
                    "low",
                    "Trailing whitespace.",
                )
            )
        if "TODO" in line.upper() or "FIXME" in line.upper():
            annotations.append(
                _annotation(
                    line_number,
                    "info",
                    "info",
                    "Incomplete code marker (TODO/FIXME).",
                )
            )
        if _NONE_COMPARISON.search(line):
            annotations.append(
                _annotation(
                    line_number,
                    "suggestion",
                    "low",
                    "Use 'is None' / 'is not None' instead of == / != None.",
                )
            )
        if _SECRET_PATTERN.search(line):
            annotations.append(
                _annotation(
                    line_number,
                    "error",
                    "high",
                    "Possible hardcoded secret. Move it to an environment variable.",
                )
            )

    if "\t" in code:
        annotations.append(
            _annotation(0, "warning", "low", "Tab characters found; prefer spaces.")
        )

    if language in {"python", "py"} and "def " in code:
        if not re.search(r"try\s*:", code):
            annotations.append(
                _annotation(
                    0,
                    "suggestion",
                    "low",
                    "No error handling (try/except) detected.",
                )
            )

    return annotations


def _check_python_structure(code: str) -> list[dict]:
    annotations: list[dict] = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return annotations

    function_count = 0
    complexity = 0

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_count += 1
            if not ast.get_docstring(node):
                annotations.append(
                    _annotation(
                        node.lineno,
                        "suggestion",
                        "low",
                        f"Function '{node.name}' has no docstring.",
                    )
                )

            defaults = list(node.args.defaults) + [
                default
                for default in node.args.kw_defaults
                if default is not None
            ]
            for default in defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    annotations.append(
                        _annotation(
                            node.lineno,
                            "warning",
                            "medium",
                            f"Mutable default argument in '{node.name}'.",
                        )
                    )

            end_line = getattr(node, "end_lineno", node.lineno)
            if end_line - node.lineno > 50:
                annotations.append(
                    _annotation(
                        node.lineno,
                        "suggestion",
                        "low",
                        f"Function '{node.name}' is longer than 50 lines.",
                    )
                )

        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            annotations.append(
                _annotation(
                    node.lineno,
                    "warning",
                    "high",
                    "Bare 'except:' hides errors; catch a specific exception.",
                )
            )
        elif isinstance(node, ast.Call):
            function_name = getattr(node.func, "id", "")
            if function_name in {"eval", "exec"}:
                annotations.append(
                    _annotation(
                        node.lineno,
                        "error",
                        "high",
                        f"Use of {function_name}() can execute untrusted code.",
                    )
                )
        elif isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.BoolOp)):
            complexity += 1

    if function_count == 0 and "def " in code:
        annotations.append(
            _annotation(0, "warning", "medium", "Could not parse function definitions.")
        )

    if complexity > 10:
        annotations.append(
            _annotation(
                0,
                "suggestion",
                "low",
                f"High cyclomatic complexity ({complexity} branches); consider refactoring.",
            )
        )

    return annotations


def _score(annotations: list[dict], syntax_ok: bool) -> float:
    if not syntax_ok:
        return 0.0
    penalty = sum(
        SEVERITY_PENALTY.get(annotation["severity"], 0.25)
        for annotation in annotations
    )
    return round(max(0.0, min(10.0, 10.0 - penalty)), 2)


def _codebert_quality(code: str) -> float | None:
    try:
        from services.codebert import get_codebert_scorer

        return get_codebert_scorer().score(code)
    except Exception:
        logger.warning("CodeBERT scoring unavailable", exc_info=True)
        return None


def validate_code(code: str, language: str = "python") -> dict[str, Any]:
    """Validate code and return an explainable quality report."""
    language = (language or "python").strip().lower()
    normalized_language = "python" if language in {"py", "python3"} else language

    if normalized_language == "python":
        syntax_ok, syntax_annotations = _check_python_syntax(code)
    elif normalized_language == "java":
        syntax_ok, syntax_annotations = _check_java_delimiters(code)
    else:
        syntax_ok, syntax_annotations = _check_java_delimiters(code)

    annotations = syntax_annotations + _check_common_style(code, normalized_language)
    if normalized_language == "python" and syntax_ok:
        annotations.extend(_check_python_structure(code))

    # Keep responses readable and bounded.
    annotations = annotations[:MAX_ANNOTATIONS]

    score = _score(annotations, syntax_ok)
    model_name = "static-analysis"

    settings = get_settings()
    if settings.validation_mode == "codebert" and syntax_ok:
        codebert_score = _codebert_quality(code)
        if codebert_score is not None:
            score = round((score * 0.7) + (codebert_score * 0.3), 2)
            model_name = "static-analysis + CodeBERT"

    valid = syntax_ok and not any(
        annotation["severity"] == "critical" for annotation in annotations
    )

    return {
        "valid": valid,
        "quality_score": score,
        "annotations": annotations,
        "total_issues": len(annotations),
        "language": normalized_language,
        "model": model_name,
    }
