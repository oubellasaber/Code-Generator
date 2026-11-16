from .base import BaseLLMProvider
from .nvidia_provider import NvidiaProvider

_provider_instance: BaseLLMProvider | None = None


def get_llm_provider() -> BaseLLMProvider:
    """Factory function that returns the configured LLM provider singleton."""
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance

    from core.config import get_settings

    settings = get_settings()
    provider_name = (settings.llm_provider or "nvidia").strip().lower()

    if provider_name == "nvidia":
        _provider_instance = NvidiaProvider()
    elif provider_name == "ollama":
        # Deferred for later offline fallback implementation
        raise NotImplementedError(
            "Ollama provider is planned for offline fallback and not yet enabled. "
            "Please set LLM_PROVIDER=nvidia in your .env file."
        )
    else:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{provider_name}'. "
            "Supported providers: ['nvidia', 'ollama (planned)']"
        )

    return _provider_instance
