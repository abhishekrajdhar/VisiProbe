"""Provider registry."""
from __future__ import annotations

from typing import Dict, Type

from .base import ModelSpec, Provider, ProviderError, ProviderResponse


def get_provider(spec: ModelSpec) -> Provider:
    if spec.provider == "mock":
        from .mock import MockProvider
        return MockProvider(spec)
    if spec.provider == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider(spec)
    if spec.provider in ("openai", "openai_compatible"):
        from .openai_provider import OpenAIProvider
        return OpenAIProvider(spec)
    if spec.provider == "gemini":
        from .gemini_provider import GeminiProvider
        return GeminiProvider(spec)
    if spec.provider == "hf_local":
        from .hf_local_provider import HFLocalProvider
        return HFLocalProvider(spec)
    raise ValueError(f"unknown provider '{spec.provider}' (expected anthropic, openai, gemini, openai_compatible, hf_local or mock)")


__all__ = ["ModelSpec", "Provider", "ProviderError", "ProviderResponse", "get_provider"]
