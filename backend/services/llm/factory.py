import os
from .base import BaseLLMProvider
from .nvidia_provider import NvidiaProvider

_provider_instance: BaseLLMProvider = None

def _load_env_fallback():
    """Ensure .env is loaded even if python-dotenv is not installed."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.abspath(os.path.join(current_dir, "..", ".."))
    env_file = os.path.join(backend_dir, ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.split("#")[0].strip()
                    if key not in os.environ:
                        os.environ[key] = val

def get_llm_provider() -> BaseLLMProvider:
    """Factory function that returns the configured LLM provider singleton."""
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance

    _load_env_fallback()
    provider_name = os.getenv("LLM_PROVIDER", "nvidia").strip().lower()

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
            f"Unsupported LLM_PROVIDER '{provider_name}'. Supported providers: ['nvidia', 'ollama (planned)']"
        )

    return _provider_instance
