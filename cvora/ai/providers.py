"""Provider factory. 'offline' means no external AI: CVora uses its built-in
deterministic analyzer and tailor (returned as None)."""
from __future__ import annotations

from .base import AIProvider

PROVIDERS = {
    "offline": {"label": "Offline (built-in, nothing leaves your computer)", "external": False},
    "anthropic": {"label": "Anthropic Claude", "external": True, "default_model": "claude-opus-5-5",
                  "models": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]},
}


def make_provider(name: str | None, model: str | None = None) -> tuple[AIProvider | None, str]:
    """Returns (provider or None for offline, error message)."""
    name = name or "offline"
    if name == "offline":
        return None, ""
    if name == "anthropic":
        from .. import secrets_store
        key = secrets_store.get_api_key("anthropic")
        if not key:
            return None, "No Anthropic API key saved. CVora is using offline mode."
        try:
            from .anthropic_provider import AnthropicProvider
        except ImportError as e:
            return None, f"Anthropic support is not installed ({e.name})."
        return AnthropicProvider(api_key=key, model=model or PROVIDERS["anthropic"]["default_model"]), ""
    return None, f"Unknown AI provider '{name}'. Using offline mode."
