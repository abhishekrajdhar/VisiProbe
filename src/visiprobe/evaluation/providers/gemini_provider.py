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

Live status (2026-11-21): the model registry lookup works. `generateContent` reached the service and was rejected
with HTTP 429 because the project's free tier has no quota for the configured model, so no successful reply has been
seen yet. `visiprobe check-providers` is the test; until it passes for a model, treat this provider as unverified.

Quota handling. The service answers every kind of limit with HTTP 429 `RESOURCE_EXHAUSTED`; what differs is the
`QuotaFailure` detail. This client reads it and reacts in three ways:

  no quota for the model (limit 0)   not retried; every later request for that model is refused locally, unsent
  daily quota used up                not retried; later requests are refused locally until the process restarts
  per-minute limit                   retried after the delay the service asks for

A locally refused request is still returned to the runner as a failed call, so it is logged and reported as
"no response". Nothing is dropped, no other model is substituted, and a later run resumes with the missing tasks.

The API key is sent in the `x-goog-api-key` header, never in the URL.
"""
from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, get_json, image_b64

API_REVISION = "2026-05-20"
REFUSAL_REASONS = ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "IMAGE_SAFETY",
                   "IMAGE_PROHIBITED_CONTENT", "IMAGE_RECITATION")
TRUNCATION_REASONS = ("MAX_TOKENS", "CONTINUATION")      # CONTINUATION: per-request token limit reached mid-answer

_QUOTA_STOP: Dict[str, str] = {}          # "<base_url>|<model>" -> why no further request is sent in this process
_QUOTA_LOCK = threading.Lock()


def reset_quota_state() -> None:
    with _QUOTA_LOCK:
        _QUOTA_STOP.clear()


def _seconds(value: Any) -> Optional[float]:
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)s\s*", str(value or ""))
    return float(m.group(1)) if m else None


def classify_quota_error(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Reads a 429 body. kind: no_quota (limit 0), daily, per_minute or unknown."""
    err = payload.get("error") if isinstance(payload, dict) else None
    err = err if isinstance(err, dict) else {}
    message = str(err.get("message", ""))
    violations, delay = [], None
    for d in err.get("details") or []:
        kind = str(d.get("@type", ""))
        if kind.endswith("QuotaFailure"):
            violations += d.get("violations") or []
        elif kind.endswith("RetryInfo"):
            delay = _seconds(d.get("retryDelay"))
    ids = [str(v.get("quotaId", "")) for v in violations]
    text = message.lower() + " " + " ".join(str(v.get("description", "")).lower() for v in violations)
    if re.search(r"limit:\s*0(?![\d.])", message):
        kind = "no_quota"
    elif any("PerDay" in i for i in ids) or "per day" in text:
        kind = "daily"
    elif any("PerMinute" in i for i in ids) or "per minute" in text:
        kind = "per_minute"
    else:
        kind = "unknown"
    return {"kind": kind, "retry_delay_s": delay, "quota_ids": ids, "status": err.get("status"), "message": message[:400]}


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self.base_url = (spec.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.key_env = spec.api_key_env or ("GEMINI_API_KEY" if os.environ.get("GEMINI_API_KEY") else "GOOGLE_API_KEY")
        self.api = str(spec.params.get("api", "generate_content"))

    def _headers(self) -> Dict[str, str]:
        return {"x-goog-api-key": os.environ.get(self.key_env, "")}

    @property
    def _stop_key(self) -> str:
        return f"{self.base_url}|{self.spec.model}"

    def quota_stop_reason(self) -> Optional[str]:
        return _QUOTA_STOP.get(self._stop_key)

    def _post(self, url: str, body: Dict[str, Any], headers: Dict[str, str], timeout: float) -> Dict[str, Any]:
        stopped = self.quota_stop_reason()
        if stopped:
            raise ProviderError(f"not sent: {stopped}", retryable=False, status=429)
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", **headers}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            if exc.code == 429:
                try:
                    info = classify_quota_error(json.loads(raw))
                except Exception:
                    info = {"kind": "unknown", "retry_delay_s": None, "quota_ids": [], "message": raw[:400]}
                if info["kind"] in ("no_quota", "daily"):
                    reason = (f"this project has no quota for {self.spec.model} on its current tier (limit 0)"
                              if info["kind"] == "no_quota" else
                              f"daily quota for {self.spec.model} is used up"
                              + (f"; the service asks to retry in {info['retry_delay_s'] / 3600:.1f} h" if info["retry_delay_s"] else ""))
                    with _QUOTA_LOCK:
                        _QUOTA_STOP.setdefault(self._stop_key, reason)
                    raise ProviderError(f"HTTP 429 quota ({info['kind']}): {reason}. Quota ids: {', '.join(info['quota_ids']) or 'n/a'}. "
                                        f"{info['message'][:260]}", retryable=False, status=429) from None
                delay = info["retry_delay_s"]
                raise ProviderError(f"HTTP 429 rate limit ({info['kind']}): {info['message'][:300]}", retryable=True, status=429,
                                    retry_after=min(delay + 1.0, 120.0) if delay is not None else None) from None
            raise ProviderError(f"HTTP {exc.code}: {raw[:600]}", retryable=exc.code in (408, 409) or exc.code >= 500,
                                status=exc.code) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ProviderError(f"network error: {exc}", retryable=True) from None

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
        data = self._post(f"{self.base_url}/models/{self.spec.model}:generateContent", body, self._headers(),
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
        status = "truncated" if finish in TRUNCATION_REASONS else "refusal" if finish in REFUSAL_REASONS else "ok"
        if status == "ok" and not text.strip() and finish not in (None, "STOP"):
            # an abnormal stop with no answer (OTHER, MALFORMED_RESPONSE, ...) is a failed call, not a wrong answer
            raise ProviderError(f"no answer text; finishReason={finish}", retryable=True)
        usage = data.get("usageMetadata") or {}
        return ProviderResponse(
            text=text, model_version=data.get("modelVersion"), finish_reason=finish, status=status,
            usage={"input_tokens": usage.get("promptTokenCount"), "output_tokens": usage.get("candidatesTokenCount"),
                   "reasoning_tokens": usage.get("thoughtsTokenCount")},
            raw={"response_id": data.get("responseId"), "api": "generate_content", "finish_reason": finish,
                 "total_tokens": usage.get("totalTokenCount"), "service_tier": usage.get("serviceTier")})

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
        data = self._post(f"{self.base_url}/interactions", body, headers, float(params.get("timeout", 180.0)))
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
