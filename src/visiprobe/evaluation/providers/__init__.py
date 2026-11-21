"""Provider registry."""
from __future__ import annotations

from typing import Dict, Type

from .base import ModelSpec, Provider, ProviderError, ProviderResponse


def initialise_cuda() -> bool:
    """Make sure CUDA is initialised before the local-inference provider touches the GPU.

    `hf_local_provider.py` resets the GPU's peak-memory counter before it loads a model. On current torch that call
    fails with "Invalid device argument" unless CUDA has been initialised. With a quantized model it has been, as a
    side effect of importing bitsandbytes; with an unquantized model nothing had touched the GPU, and the model was
    reported as failing its check without a single weight being loaded (found with Gemma 3 4B IT on 2026-11-21).
    The provider file is pinned by frozen protocols, so the initialisation lives here. For quantized models this is
    a no-op: CUDA was being initialised anyway.
    """
    try:
        import torch
        if not torch.cuda.is_available():
            return False
        torch.cuda.init()
        return True
    except Exception:
        return False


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
        initialise_cuda()
        return HFLocalProvider(spec)
    raise ValueError(f"unknown provider '{spec.provider}' (expected anthropic, openai, gemini, openai_compatible, hf_local or mock)")


__all__ = ["ModelSpec", "Provider", "ProviderError", "ProviderResponse", "get_provider", "initialise_cuda"]
