"""Shared pytest configuration and fixtures.

Important: environment variables are set *before* importing the application so
that the settings singleton and the SQLAlchemy engine point at a temporary
SQLite database instead of the developer's MySQL instance.
"""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

TEST_DB = Path(tempfile.gettempdir()) / "codegen_pytest.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["APP_ENV"] = "testing"
os.environ["SECRET_KEY"] = "pytest-secret-key-that-is-long-enough-for-tests"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["RATE_LIMIT_ENABLED"] = "False"
os.environ["AUTO_CREATE_TABLES"] = "True"
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "False"
os.environ["VALIDATION_MODE"] = "static"
os.environ["NVIDIA_API_KEY"] = "test-key"
os.environ["LLM_PROVIDER"] = "nvidia"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.deps import get_llm  # noqa: E402
from database import create_tables, engine  # noqa: E402
from main import app  # noqa: E402
from services.llm.base import BaseLLMProvider  # noqa: E402


class FakeLLM(BaseLLMProvider):
    """Deterministic provider used to keep tests offline and fast."""

    model = "fake-model"

    def __init__(
        self,
        *,
        intent: str = "generate tests",
        confidence: float = 0.91,
        fail_intent: bool = False,
    ) -> None:
        self.intent = intent
        self.confidence = confidence
        self.fail_intent = fail_intent
        self.generate_calls = 0

    def generate_code(self, prompt: str, language: str = "python") -> str:
        self.generate_calls += 1
        return "def add(a, b):\n    return a + b\n"

    def explain_code(self, code: str, level: str = "beginner") -> str:
        return f"Explained for a {level}."

    def generate_tests(self, code: str) -> str:
        return "def test_add():\n    assert True\n"

    def correct_code(self, code: str, language: str = "python") -> str:
        return code.replace("return a - b", "return a + b")

    def review_code(self, code: str) -> str:
        return "Quality score: 8/10."

    def classify_intent(self, text: str) -> dict:
        if self.fail_intent:
            raise RuntimeError("provider is down")
        return {"intent": self.intent, "confidence": self.confidence}


@pytest.fixture(scope="session", autouse=True)
def _database_schema():
    create_tables()
    yield
    engine.dispose()
    TEST_DB.unlink(missing_ok=True)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def fake_llm():
    provider = FakeLLM()
    app.dependency_overrides[get_llm] = lambda: provider
    yield provider
    app.dependency_overrides.pop(get_llm, None)


@pytest.fixture
def fake_llm_down():
    provider = FakeLLM(fail_intent=True)
    app.dependency_overrides[get_llm] = lambda: provider
    yield provider
    app.dependency_overrides.pop(get_llm, None)


@pytest.fixture
def auth(client):
    suffix = uuid.uuid4().hex[:8]
    username = f"user_{suffix}"
    password = "SecurePass123"

    register = client.post(
        "/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": password,
        },
    )
    assert register.status_code == 201, register.text

    login = client.post(
        "/login", data={"username": username, "password": password}
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
