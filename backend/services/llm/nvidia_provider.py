import json
import logging
import random
import re
import time

import requests

from core.config import get_settings

from .base import BaseLLMProvider

logger = logging.getLogger(__name__)


class NvidiaProvider(BaseLLMProvider):
    """NVIDIA NIM cloud provider implementing BaseLLMProvider."""

    API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"

    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = (settings.nvidia_api_key or "").strip()
        self.model = settings.nvidia_model
        self.fallback_models = settings.nvidia_fallback_models_list
        self.timeout = settings.nvidia_timeout_seconds
        self.max_retries = 2

        if not self.api_key:
            logger.warning("NVIDIA_API_KEY is not set in environment or .env file.")

        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
        )

    # ------------------------------------------------------------------
    # HTTP layer
    # ------------------------------------------------------------------
    def _models_to_try(self) -> list[str]:
        models = [self.model, *self.fallback_models]
        return list(dict.fromkeys(model for model in models if model))

    def _retry_after(self, response: requests.Response, attempt: int) -> float:
        try:
            return max(1.0, float(response.headers.get("Retry-After", 0)))
        except (TypeError, ValueError):
            pass
        # Exponential backoff with jitter, capped at 15 seconds.
        return min(2.5 * (2**attempt) + random.uniform(0.0, 0.5), 15.0)

    def _call(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        last_error: Exception | None = None

        for current_model in self._models_to_try():
            payload = {
                "model": current_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }

            for attempt in range(self.max_retries):
                try:
                    response = self.session.post(
                        self.API_URL, json=payload, timeout=self.timeout
                    )
                except requests.exceptions.Timeout:
                    last_error = RuntimeError(
                        f"Timeout while calling model {current_model}"
                    )
                    break  # try the next fallback model immediately
                except requests.exceptions.RequestException as exc:
                    last_error = RuntimeError(
                        f"Failed to communicate with NVIDIA API: {exc}"
                    )
                    break

                status_code = response.status_code

                if status_code == 429:
                    retry_after = self._retry_after(response, attempt)
                    last_error = RuntimeError(
                        f"Rate limited by NVIDIA API (model {current_model})"
                    )
                    logger.warning(
                        "NVIDIA rate limit hit for %s, retrying in %.1fs",
                        current_model,
                        retry_after,
                    )
                    time.sleep(retry_after)
                    continue

                if status_code in (500, 502, 503, 504):
                    last_error = RuntimeError(
                        f"NVIDIA API unavailable ({status_code}) for model {current_model}"
                    )
                    if attempt < self.max_retries - 1:
                        time.sleep(min(1.5 * (attempt + 1), 5.0))
                        continue
                    break

                if status_code in (401, 403):
                    raise RuntimeError(
                        "NVIDIA API authentication failed. Check NVIDIA_API_KEY."
                    )

                if status_code in (404, 410):
                    last_error = RuntimeError(
                        f"Model {current_model} is unavailable ({status_code})"
                    )
                    break  # switch model immediately

                try:
                    response.raise_for_status()
                except requests.exceptions.HTTPError as exc:
                    last_error = RuntimeError(
                        f"NVIDIA API error ({status_code}): {response.text[:300]}"
                    )
                    logger.error("NVIDIA API HTTP error: %s", exc)
                    break

                try:
                    data = response.json()
                    choice = data["choices"][0]["message"]
                    content = (
                        choice.get("content")
                        or choice.get("reasoning_content")
                        or ""
                    )
                except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
                    last_error = RuntimeError(
                        f"Unexpected response from NVIDIA API: {exc}"
                    )
                    break

                if content.strip():
                    return content.strip()

                last_error = RuntimeError(
                    f"Empty response from model {current_model}"
                )
                break

        raise last_error or RuntimeError("NVIDIA API call failed without a specific error")

    # ------------------------------------------------------------------
    # Prompting
    # ------------------------------------------------------------------
    def _clean_code_block(self, text: str) -> str:
        """Strip markdown fences ```python ... ``` if the model wraps it."""
        text = text.strip()
        match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", text)
        if match:
            return match.group(1).strip()
        return text

    def generate_code(self, prompt: str, language: str = "python") -> str:
        system = (
            f"You are an expert {language} developer. Generate clean, efficient, "
            f"production-ready {language} code. Return ONLY valid {language} code "
            "without conversational introductory or concluding text."
        )
        raw = self._call(system, prompt)
        return self._clean_code_block(raw)

    def explain_code(self, code: str, level: str = "beginner") -> str:
        system = (
            f"You are a computer science professor explaining code to a {level} programmer. "
            "Break down what the code does step-by-step, explain key algorithms/structures, "
            f"and adapt your vocabulary to the {level} level."
        )
        return self._call(system, f"Please explain this code:\n\n```\n{code}\n```")

    def generate_tests(self, code: str) -> str:
        system = (
            "You are a QA automation engineer. Write comprehensive unit tests for the provided code. "
            "Cover standard cases, edge cases, and error handling. Include necessary assertions and test runner setup."
        )
        raw = self._call(system, f"Write unit tests for this code:\n\n```\n{code}\n```")
        return self._clean_code_block(raw)

    def correct_code(self, code: str, language: str = "python") -> str:
        system = (
            f"You are a senior code reviewer and debugger. Analyze the provided {language} code, "
            "identify any bugs, syntax errors, performance bottlenecks, or security flaws, and "
            "provide the fully corrected, working code."
        )
        raw = self._call(system, f"Find and fix all bugs in this {language} code:\n\n```\n{code}\n```")
        return self._clean_code_block(raw)

    def review_code(self, code: str) -> str:
        system = (
            "You are a principal engineer conducting a code review. "
            "Provide: 1) A quality score from 0 to 10 with rationale, 2) Critical issues or potential bugs, "
            "3) Suggestions for optimization and best practices."
        )
        return self._call(system, f"Perform a code review for this code:\n\n```\n{code}\n```")

    def classify_intent(self, text: str) -> dict:
        labels = "explain code, generate tests, give feedback, general question"
        system = (
            "You classify user requests for a code assistant. "
            f"Choose exactly one label from: {labels}. "
            'Reply with ONLY JSON: {"intent": "<label>", '
            '"confidence": <number between 0 and 1>}'
        )
        raw = self._call(system, text, max_tokens=80, temperature=0.0)
        data = self._parse_json(raw)

        intent = str(data.get("intent", "")).strip().lower()
        aliases = {
            "explain": "explain code",
            "explanation": "explain code",
            "tests": "generate tests",
            "test": "generate tests",
            "feedback": "give feedback",
            "review": "give feedback",
            "general": "general question",
        }
        intent = aliases.get(intent, intent)
        if intent not in {
            "explain code",
            "generate tests",
            "give feedback",
            "general question",
        }:
            raise ValueError(f"Unexpected intent label: {data.get('intent')!r}")

        try:
            confidence = float(data.get("confidence", 0.7))
        except (TypeError, ValueError):
            confidence = 0.7

        return {
            "intent": intent,
            "confidence": max(0.0, min(confidence, 1.0)),
        }

    def _parse_json(self, raw: str) -> dict:
        text = self._clean_code_block(raw)
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("Model did not return a JSON object")
        return json.loads(text[start : end + 1])
