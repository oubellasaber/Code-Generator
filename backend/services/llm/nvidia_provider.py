import os
import re
import requests
from .base import BaseLLMProvider

class NvidiaProvider(BaseLLMProvider):
    """NVIDIA NIM Cloud Provider implementing BaseLLMProvider."""

    def __init__(self):
        self.api_key = os.getenv("NVIDIA_API_KEY", "").strip()
        self.url = "https://integrate.api.nvidia.com/v1/chat/completions"
        self.model = os.getenv("NVIDIA_MODEL", "minimaxai/minimax-m3.1-flash")
        
        if not self.api_key:
            print("⚠️ WARNING: NVIDIA_API_KEY is not set in environment or .env file.")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int = 800, temperature: float = 0.2) -> str:
        import time
        active_model = os.getenv("NVIDIA_MODEL", self.model)
        models_to_try = [active_model]
        if "google/gemma-4-31b-it" not in models_to_try:
            models_to_try.append("google/gemma-4-31b-it")

        last_error = None
        for current_model in models_to_try:
            payload = {
                "model": current_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": temperature,
                "max_tokens": max_tokens
            }

            for attempt in range(2):
                try:
                    response = requests.post(self.url, headers=self.headers, json=payload, timeout=25)
                    if response.status_code == 429:
                        retry_after = float(response.headers.get("Retry-After", 2.5 * (attempt + 1)))
                        time.sleep(retry_after)
                        continue
                    elif response.status_code in (503, 504) and attempt < 1:
                        time.sleep(1.5)
                        continue

                    response.raise_for_status()
                    data = response.json()
                    choice = data["choices"][0]["message"]
                    content = choice.get("content") or choice.get("reasoning_content") or ""
                    if content.strip():
                        return content.strip()
                except requests.exceptions.Timeout:
                    last_error = RuntimeError(f"Timeout on model {current_model}")
                    break  # Move to next fallback model immediately!
                except requests.exceptions.HTTPError as e:
                    error_detail = response.text if response else str(e)
                    last_error = RuntimeError(f"NVIDIA API Error ({response.status_code}): {error_detail}")
                    if response.status_code in (404, 410):
                        break  # Model deprecated, switch model immediately
                except Exception as e:
                    last_error = RuntimeError(f"Failed to communicate with NVIDIA API: {str(e)}")

        raise last_error

    def _clean_code_block(self, text: str) -> str:
        """Strip markdown fences ```python ... ``` if the model wraps it."""
        text = text.strip()
        match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", text)
        if match:
            return match.group(1).strip()
        return text

    def generate_code(self, prompt: str, language: str = "python") -> str:
        system = (
            f"You are an expert {language} developer. Generate clean, efficient, production-ready {language} code. "
            f"Return ONLY valid {language} code without conversational introductory or concluding text."
        )
        raw = self._call(system, prompt)
        return self._clean_code_block(raw)

    def explain_code(self, code: str, level: str = "beginner") -> str:
        system = (
            f"You are a computer science professor explaining code to a {level} programmer. "
            f"Break down what the code does step-by-step, explain key algorithms/structures, "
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
            f"You are a senior code reviewer and debugger. Analyze the provided {language} code, identify any bugs, "
            f"syntax errors, performance bottlenecks, or security flaws, and provide the fully corrected, working code."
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
