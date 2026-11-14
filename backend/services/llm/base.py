from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    """Abstract interface that all AI providers must follow."""

    @abstractmethod
    def generate_code(self, prompt: str, language: str = "python") -> str:
        """Generate code based on natural language prompt."""
        pass

    @abstractmethod
    def explain_code(self, code: str, level: str = "beginner") -> str:
        """Explain code for a given difficulty level."""
        pass

    @abstractmethod
    def generate_tests(self, code: str) -> str:
        """Generate unit tests for the code."""
        pass

    @abstractmethod
    def correct_code(self, code: str, language: str = "python") -> str:
        """Fix bugs and return corrected code."""
        pass

    @abstractmethod
    def review_code(self, code: str) -> str:
        """Review code quality and return feedback."""
        pass

    @abstractmethod
    def classify_intent(self, text: str) -> dict:
        """Classify the user's intent as {intent, confidence}."""
        pass
