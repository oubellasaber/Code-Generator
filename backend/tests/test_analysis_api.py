from __future__ import annotations

import uuid

from database import SessionLocal
from models import Analysis


def test_analyze_uses_provider_when_available(client, auth, fake_llm):
    response = client.post(
        "/analyze", json={"text": "write unit tests", "language": "en"}, headers=auth
    )
    assert response.status_code == 200
    assert response.json() == {
        "intent": [{"label": "generate tests", "score": 0.91}],
        "score": 0.91,
    }


def test_analyze_falls_back_when_provider_fails(client, auth, fake_llm_down):
    response = client.post(
        "/analyze",
        json={"text": "please explain this function", "language": "fr"},
        headers=auth,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"][0]["label"] == "explain code"
    assert body["score"] == 0.65


def test_analyze_persists_result_and_fallback_source(client, auth, fake_llm_down):
    text = f"please explain unique analysis {uuid.uuid4().hex}"
    response = client.post(
        "/analyze", json={"text": text, "language": "en"}, headers=auth
    )
    assert response.status_code == 200

    db = SessionLocal()
    try:
        row = db.query(Analysis).filter(Analysis.input_text == text).one()
        assert row.intent == "explain code"
        assert row.entities == {"confidence": 0.65, "source": "keyword"}
    finally:
        db.close()


def test_code_tool_endpoints_use_provider(client, auth, fake_llm):
    code = {"code": "def add(a, b):\n    return a + b\n"}

    explain = client.post("/code/explain", json=code, headers=auth)
    assert explain.status_code == 200
    assert "explanation" in explain.json()

    feedback = client.post("/code/feedback", json=code, headers=auth)
    assert feedback.status_code == 200
    assert "feedback" in feedback.json()

    tests = client.post("/code/tests", json=code, headers=auth)
    assert tests.status_code == 200
    assert "tests" in tests.json()
