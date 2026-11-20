"""OpenAI provider (plain HTTPS, standard library only) and any OpenAI-compatible server.

Two request shapes, selected with `params.api`:

  responses          POST /v1/responses           default for `provider: openai`
  chat_completions   POST /v1/chat/completions    default for `provider: openai_compatible` (vLLM, Ollama, OpenRouter...)

Field names follow the API reference as read on 2026-11-21 (developers.openai.com/api/reference): `instructions`,
`input[].content[]` parts of type `input_text` / `input_image`, `max_output_tokens`, `reasoning.effort` for Responses;
`image_url` parts and `max_completion_tokens` for Chat Completions. The response-side fields used for Responses
(`output[].content[].text`, `status`, `incomplete_details`, `usage`) were not visible in the part of the reference
that could be read and come from prior knowledge of the API, so this provider counts as verified only after
`visiprobe check-providers` has passed against the live endpoint.

Every entry of `params` other than the keys in `_LOCAL_KEYS` is sent verbatim in the request body, so the run
manifest records exactly what was asked.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, get_json, image_b64, post_json

_LOCAL_KEYS = {"timeout", "image_detail", "api"}


class OpenAIProvider(Provider):
    name = "openai"
    default_base = "https://api.openai.com/v1"
    default_key_env = "OPENAI_API_KEY"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self.base_url = (spec.base_url or os.environ.get("OPENAI_BASE_URL") or self.default_base).rstrip("/")
        self.key_env = spec.api_key_env or self.default_key_env
        default_api = "responses" if spec.provider == "openai" else "chat_completions"
        self.api = str(spec.params.get("api", default_api))

    def _headers(self) -> Dict[str, str]:
        key = os.environ.get(self.key_env)
        return {"Authorization": f"Bearer {key}"} if key else {}

    def available(self) -> Optional[str]:
        if self.spec.provider == "openai_compatible" and not self.spec.base_url:
            return "openai_compatible needs `base_url` in the model entry"
        if not os.environ.get(self.key_env) and self.spec.provider == "openai":
            return f"environment variable {self.key_env} is not set"
        if self.api not in ("responses", "chat_completions"):
            return f"params.api must be 'responses' or 'chat_completions', not '{self.api}'"
        return None

    def check_model(self) -> Dict[str, Any]:
        try:
            info = get_json(f"{self.base_url}/models/{self.spec.model}", self._headers())
            return {"ok": info.get("id") == self.spec.model, "detail": {k: info.get(k) for k in ("id", "owned_by", "created")}}
        except ProviderError as exc:
            return {"ok": False, "detail": str(exc)[:300]}

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        if self.api == "responses":
            return self._responses(system, prompt, image_path)
        return self._chat(system, prompt, image_path)

    # ---- Responses API ---------------------------------------------------------------------
    def _responses(self, system: str, prompt: str, image_path: Optional[Path]) -> ProviderResponse:
        params = self.spec.params
        content = [{"type": "input_text", "text": prompt}]
        if image_path is not None:
            content.append({"type": "input_image", "image_url": "data:image/png;base64," + image_b64(image_path),
                            "detail": params.get("image_detail", "high")})
        body: Dict[str, Any] = {"model": self.spec.model, "instructions": system,
                                "input": [{"role": "user", "content": content}]}
        body.update({k: v for k, v in params.items() if k not in _LOCAL_KEYS})
        data = post_json(f"{self.base_url}/responses", body, self._headers(), float(params.get("timeout", 180.0)))
        if not isinstance(data.get("output"), list):
            raise ProviderError(f"unexpected response shape: {str(data)[:300]}", retryable=False)
        text, refusal = "", None
        for item in data["output"]:
            if item.get("type") != "message":
                continue
            for part in item.get("content") or []:
                if part.get("type") == "output_text":
                    text += part.get("text", "")
                elif part.get("type") == "refusal":
                    refusal = part.get("refusal") or "refused"
        reason = (data.get("incomplete_details") or {}).get("reason")
        status = "refusal" if (refusal or reason == "content_filter") else \
            "truncated" if (data.get("status") == "incomplete" or reason == "max_output_tokens") else "ok"
        usage = data.get("usage") or {}
        return ProviderResponse(
            text=text, model_version=data.get("model"), finish_reason=reason or data.get("status"), status=status,
            usage={"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
                   "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens")},
            raw={"id": data.get("id"), "status": data.get("status"), "refusal": refusal, "api": "responses"})

    # ---- Chat Completions ------------------------------------------------------------------
    def _chat(self, system: str, prompt: str, image_path: Optional[Path]) -> ProviderResponse:
        params = self.spec.params
        user_content = [{"type": "text", "text": prompt}]
        if image_path is not None:
            user_content.append({"type": "image_url", "image_url": {
                "url": "data:image/png;base64," + image_b64(image_path), "detail": params.get("image_detail", "high")}})
        body: Dict[str, Any] = {"model": self.spec.model,
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": user_content}]}
        body.update({k: v for k, v in params.items() if k not in _LOCAL_KEYS})
        data = post_json(f"{self.base_url}/chat/completions", body, self._headers(), float(params.get("timeout", 180.0)))
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError):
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
            usage={"input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
                   "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")},
            raw={"id": data.get("id"), "system_fingerprint": data.get("system_fingerprint"),
                 "refusal": message.get("refusal"), "api": "chat_completions"})
