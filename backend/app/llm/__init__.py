"""Swappable LLM providers, selected by environment variables.

LLM_PROVIDER = anthropic | openai | google   (default: anthropic)
LLM_MODEL    = model id (optional for anthropic, required otherwise)
"""

from __future__ import annotations

import os
from typing import Mapping

from app.llm.types import (
    LLMProvider,
    LLMResponse,
    Message,
    ProviderError,
    ToolCall,
    ToolSpec,
    Usage,
)

SUPPORTED_PROVIDERS = ("anthropic", "openai", "google")
_KEY_VARS = {
    "openai": ("OPENAI_API_KEY",),
    "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
}


class ConfigError(ValueError):
    """Raised when the provider environment is incomplete."""


def create_provider(env: Mapping[str, str] | None = None) -> LLMProvider:
    env = os.environ if env is None else env
    name = (env.get("LLM_PROVIDER") or "anthropic").strip().lower()
    model = (env.get("LLM_MODEL") or "").strip()

    if name not in SUPPORTED_PROVIDERS:
        raise ConfigError(
            f"LLM_PROVIDER must be one of {', '.join(SUPPORTED_PROVIDERS)}; got {name!r}"
        )
    if name != "anthropic" and not model:
        raise ConfigError(f"LLM_MODEL is required when LLM_PROVIDER={name}")
    # The Anthropic SDK can also authenticate from an `ant auth login`
    # profile, so a missing ANTHROPIC_API_KEY is not an error.
    key_vars = _KEY_VARS.get(name, ())
    api_key = next((env[k] for k in key_vars if env.get(k)), None)
    if key_vars and api_key is None:
        raise ConfigError(
            f"{' or '.join(key_vars)} must be set for LLM_PROVIDER={name}"
        )

    if name == "anthropic":
        from app.llm.anthropic_provider import DEFAULT_MODEL, AnthropicProvider

        return AnthropicProvider(model=model or DEFAULT_MODEL)
    if name == "openai":
        from app.llm.openai_provider import OpenAIProvider

        return OpenAIProvider(model=model, api_key=api_key)
    from app.llm.google_provider import GoogleProvider

    return GoogleProvider(model=model, api_key=api_key)


__all__ = [
    "ConfigError",
    "LLMProvider",
    "LLMResponse",
    "Message",
    "ProviderError",
    "SUPPORTED_PROVIDERS",
    "ToolCall",
    "ToolSpec",
    "Usage",
    "create_provider",
]
