"""OpenAI Chat Completions provider, also used for any OpenAI-compatible endpoint.

Plain HTTPS (standard library), so no SDK is required. With `provider:
openai_compatible` plus `base_url`, the same code talks to vLLM, Ollama,
OpenRouter, Together and similar servers, which is how open-weight
vision-language models can be benchmarked on a Kaggle T4 with identical prompts.

Every entry of `params` other than the keys listed in `_LOCAL_KEYS` is sent
verbatim in the request body, so the run manifest records exactly what was asked
(e.g. `temperature: 0`, `seed`, `max_completion_tokens`, `reasoning_effort`).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, image_b64, post_json

_LOCAL_KEYS = {"timeout", "image_detail"}


class OpenAIProvider(Provider):
    name = "openai"
    default_base = "https://api.openai.com/v1"
    default_key_env = "OPENAI_API_KEY"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self.base_url = (spec.base_url or os.environ.get("OPENAI_BASE_URL") or self.default_base).rstrip("/")
        self.key_env = spec.api_key_env or self.default_key_env

    def available(self) -> Optional[str]:
        if self.spec.provider == "openai_compatible" and not self.spec.base_url:
            return "openai_compatible needs `base_url` in the model entry"
        if not os.environ.get(self.key_env) and self.spec.provider == "openai":
            return f"environment variable {self.key_env} is not set"
        return None

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        params = self.spec.params
        user_content = [{"type": "text", "text": prompt}]
        if image_path is not None:
            user_content.append({"type": "image_url", "image_url": {
                "url": "data:image/png;base64," + image_b64(image_path), "detail": params.get("image_detail", "high")}})
        body: Dict[str, Any] = {"model": self.spec.model,
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": user_content}]}
        body.update({k: v for k, v in params.items() if k not in _LOCAL_KEYS})
        headers = {}
        key = os.environ.get(self.key_env)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        data = post_json(f"{self.base_url}/chat/completions", body, headers, float(params.get("timeout", 180.0)))
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError):
            raise ProviderError(f"unexpected response shape: {str(data)[:300]}", retryable=False) from None
        text = message.get("content") or ""
        if isinstance(text, list):     # some compatible servers return content parts
            text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
        finish = choice.get("finish_reason")
        status = "refusal" if message.get("refusal") or finish == "content_filter" else \
            "truncated" if finish == "length" else "ok"
        usage = data.get("usage") or {}
        return ProviderResponse(
            text=text, model_version=data.get("model"), finish_reason=finish, status=status,
            usage={"input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens")},
            raw={"id": data.get("id"), "system_fingerprint": data.get("system_fingerprint"),
                 "refusal": message.get("refusal")})
