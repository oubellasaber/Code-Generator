from __future__ import annotations

import routes.correction_routes as correction_routes
from tests.conftest import FakeLLM


def test_correction_returns_corrected_code(client, monkeypatch):
    monkeypatch.setattr(
        correction_routes, "get_llm_provider", lambda: FakeLLM()
    )

    response = client.post(
        "/api/correction/",
        json={"code": "return a - b", "language": "python"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"original_code", "corrected_code", "language", "model"}
    assert body["corrected_code"] == "return a + b"
    assert body["model"] == "fake-model"
