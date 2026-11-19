"""Google Gemini provider (generateContent REST endpoint, standard library only).

The API key is sent in the `x-goog-api-key` header, never in the URL.
`params.generation_config` is forwarded verbatim as `generationConfig`
(e.g. `{temperature: 0, maxOutputTokens: 4000}`) and recorded in the run manifest.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, image_b64, post_json


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self.base_url = (spec.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.key_env = spec.api_key_env or ("GEMINI_API_KEY" if os.environ.get("GEMINI_API_KEY") else "GOOGLE_API_KEY")

    def available(self) -> Optional[str]:
        if not os.environ.get(self.key_env):
            return "neither GEMINI_API_KEY nor GOOGLE_API_KEY is set"
        return None

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        params = self.spec.params
        parts = []
        if image_path is not None:
            parts.append({"inline_data": {"mime_type": "image/png", "data": image_b64(image_path)}})
        parts.append({"text": prompt})
        body: Dict[str, Any] = {"system_instruction": {"parts": [{"text": system}]},
                                "contents": [{"role": "user", "parts": parts}]}
        if params.get("generation_config"):
            body["generationConfig"] = params["generation_config"]
        data = post_json(f"{self.base_url}/models/{self.spec.model}:generateContent", body,
                         {"x-goog-api-key": os.environ[self.key_env]}, float(params.get("timeout", 180.0)))
        candidates = data.get("candidates") or []
        if not candidates:
            block = (data.get("promptFeedback") or {}).get("blockReason")
            if block:
                return ProviderResponse(text="", model_version=data.get("modelVersion"), status="refusal",
                                        finish_reason=block, raw={"prompt_feedback": data.get("promptFeedback")})
            raise ProviderError(f"no candidates returned: {str(data)[:300]}", retryable=False)
        cand = candidates[0]
        text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []) if not p.get("thought"))
        finish = cand.get("finishReason")
        status = "truncated" if finish == "MAX_TOKENS" else "refusal" if finish in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST") else "ok"
        usage = data.get("usageMetadata") or {}
        return ProviderResponse(
            text=text, model_version=data.get("modelVersion"), finish_reason=finish, status=status,
            usage={"input_tokens": usage.get("promptTokenCount"), "output_tokens": usage.get("candidatesTokenCount"),
                   "thinking_tokens": usage.get("thoughtsTokenCount")},
            raw={"response_id": data.get("responseId")})
