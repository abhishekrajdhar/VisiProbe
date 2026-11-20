"""Google Gemini provider (plain HTTPS, standard library only).

Two request shapes, selected with `params.api`:

  generate_content   POST /v1beta/models/{model}:generateContent     default
  interactions       POST /v1beta/interactions                        the API Google's docs now recommend

Status of each, as of the API reference read on 2026-11-21 (aistudio.google.com/api-reference):

* generate_content: the method, `Part.inlineData {mimeType, data}`, `finishReason`, `usageMetadata` and
  `modelVersion` are documented. The request-level fields `systemInstruction` and `generationConfig` could not be
  read from the reference and are written from prior knowledge of the API.
* interactions: `system_instruction`, `max_output_tokens`, `generation_config.thinking_level`, content items
  `{"type": "text"}` / `{"type": "image", "data", "mime_type"}`, the `Api-Revision` header, and the response paths
  `steps[].content[].text` and `usage.total_*_tokens` are documented, but no complete request example was read,
  so the nesting of `input` below is a best reading of fragments.

Neither shape has been exercised against the live service from this repository. `visiprobe check-providers` is the
test; until it passes for a model, treat this provider as unverified.

The API key is sent in the `x-goog-api-key` header, never in the URL.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, get_json, image_b64, post_json

API_REVISION = "2026-05-20"


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self.base_url = (spec.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.key_env = spec.api_key_env or ("GEMINI_API_KEY" if os.environ.get("GEMINI_API_KEY") else "GOOGLE_API_KEY")
        self.api = str(spec.params.get("api", "generate_content"))

    def _headers(self) -> Dict[str, str]:
        return {"x-goog-api-key": os.environ.get(self.key_env, "")}

    def available(self) -> Optional[str]:
        if not os.environ.get(self.key_env):
            return "neither GEMINI_API_KEY nor GOOGLE_API_KEY is set"
        if self.api not in ("generate_content", "interactions"):
            return f"params.api must be 'generate_content' or 'interactions', not '{self.api}'"
        return None

    def check_model(self) -> Dict[str, Any]:
        try:
            info = get_json(f"{self.base_url}/models/{self.spec.model}", self._headers())
            name = str(info.get("name", ""))
            return {"ok": name.endswith(self.spec.model), "detail": {k: info.get(k) for k in ("name", "displayName", "version")}}
        except ProviderError as exc:
            return {"ok": False, "detail": str(exc)[:300]}

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        if self.api == "interactions":
            return self._interactions(system, prompt, image_path)
        return self._generate_content(system, prompt, image_path)

    # ---- generateContent -------------------------------------------------------------------
    def _generate_content(self, system: str, prompt: str, image_path: Optional[Path]) -> ProviderResponse:
        params = self.spec.params
        parts = []
        if image_path is not None:
            parts.append({"inlineData": {"mimeType": "image/png", "data": image_b64(image_path)}})
        parts.append({"text": prompt})
        body: Dict[str, Any] = {"systemInstruction": {"parts": [{"text": system}]},
                                "contents": [{"role": "user", "parts": parts}]}
        if params.get("generation_config"):
            body["generationConfig"] = params["generation_config"]
        data = post_json(f"{self.base_url}/models/{self.spec.model}:generateContent", body, self._headers(),
                         float(params.get("timeout", 180.0)))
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
        status = "truncated" if finish == "MAX_TOKENS" else \
            "refusal" if finish in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "RECITATION") else "ok"
        usage = data.get("usageMetadata") or {}
        return ProviderResponse(
            text=text, model_version=data.get("modelVersion"), finish_reason=finish, status=status,
            usage={"input_tokens": usage.get("promptTokenCount"), "output_tokens": usage.get("candidatesTokenCount"),
                   "reasoning_tokens": usage.get("thoughtsTokenCount")},
            raw={"response_id": data.get("responseId"), "api": "generate_content"})

    # ---- interactions ----------------------------------------------------------------------
    def _interactions(self, system: str, prompt: str, image_path: Optional[Path]) -> ProviderResponse:
        params = self.spec.params
        items = [{"type": "text", "text": prompt}]
        if image_path is not None:
            items.append({"type": "image", "data": image_b64(image_path), "mime_type": "image/png"})
        body: Dict[str, Any] = {"model": self.spec.model, "system_instruction": system, "input": items}
        if params.get("max_output_tokens"):
            body["max_output_tokens"] = int(params["max_output_tokens"])
        if params.get("generation_config"):
            body["generation_config"] = params["generation_config"]
        headers = {**self._headers(), "Api-Revision": str(params.get("api_revision", API_REVISION))}
        data = post_json(f"{self.base_url}/interactions", body, headers, float(params.get("timeout", 180.0)))
        steps = data.get("steps")
        if not isinstance(steps, list):
            raise ProviderError(f"unexpected response shape: {str(data)[:300]}", retryable=False)
        text = "".join(part.get("text", "") for step in steps if step.get("type") == "model_output"
                       for part in step.get("content") or [] if part.get("type") == "text")
        state = str(data.get("status") or "")
        status = "truncated" if "max" in state.lower() or "incomplete" in state.lower() else \
            "refusal" if "block" in state.lower() or "safety" in state.lower() else "ok"
        usage = data.get("usage") or {}
        return ProviderResponse(
            text=text, model_version=data.get("model"), finish_reason=state or None, status=status,
            usage={"input_tokens": usage.get("total_input_tokens"), "output_tokens": usage.get("total_output_tokens"),
                   "reasoning_tokens": usage.get("total_thought_tokens")},
            raw={"id": data.get("id"), "api": "interactions"})
