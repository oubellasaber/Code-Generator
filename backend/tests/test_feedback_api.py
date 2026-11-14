from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import CodeValidation, Feedback


def _code_id() -> str:
    return f"code-{uuid.uuid4().hex[:8]}"


def test_validate_returns_explainable_report(client, auth):
    response = client.post(
        "/api/feedback/validate",
        json={
            "code": '"""Module."""\n\n\ndef add(a, b):\n    """Add."""\n    return a + b\n',
            "language": "python",
        },
        headers=auth,
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "valid",
        "quality_score",
        "annotations",
        "total_issues",
        "language",
        "model",
    }
    assert body["valid"] is True
    assert body["model"] == "static-analysis"


def test_validate_syntax_error_marks_code_invalid(client):
    response = client.post(
        "/api/feedback/validate",
        json={"code": "def f(:\n    pass\n", "language": "python"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert body["quality_score"] == 0.0
    assert body["total_issues"] >= 1


def test_validation_is_persisted(client, auth):
    before = _count_validations()
    response = client.post(
        "/api/feedback/validate",
        json={"code": "x = 1\n", "language": "python"},
        headers=auth,
    )
    assert response.status_code == 200
    assert _count_validations() == before + 1


def _count_validations() -> int:
    db = SessionLocal()
    try:
        return db.query(CodeValidation).count()
    finally:
        db.close()


def test_feedback_is_persisted_and_survives_restart(client, auth):
    code_id = _code_id()

    created = client.post(
        "/api/feedback/feedback",
        json={
            "code_id": code_id,
            "type": "positive",
            "comment": "worked great",
            "rating": 5,
        },
        headers=auth,
    )
    assert created.status_code == 200
    body = created.json()
    assert body["success"] is True
    assert body["feedback_id"]

    stored = client.post(
        "/api/feedback/feedback",
        json={
            "code_id": code_id,
            "type": "suggestion",
            "comment": "anonymous note",
            "rating": 4,
        },
    )
    assert stored.status_code == 200

    # A brand new client simulates a server restart: rows come from the DB.
    with TestClient(app) as restarted:
        listing = restarted.get(f"/api/feedback/feedbacks/{code_id}")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] == 2
    assert {item["type"] for item in payload["feedbacks"]} == {
        "positive",
        "suggestion",
    }

    db = SessionLocal()
    try:
        rows = db.query(Feedback).filter(Feedback.code_id == code_id).all()
        user_ids = [row.user_id for row in rows]
        assert len(user_ids) == 2
        assert None in user_ids  # anonymous submission
        assert any(user_id is not None for user_id in user_ids)  # authenticated
    finally:
        db.close()


def test_feedback_health_counts_rows(client):
    response = client.get("/api/feedback/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] is True
    assert body["feedbacks_count"] >= 0
