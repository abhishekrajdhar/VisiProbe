"""Anthropic Claude provider (official `anthropic` SDK).

Credentials are resolved by the SDK from the environment (ANTHROPIC_API_KEY,
ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile); nothing is read from disk
by this file and no key is ever written to results.

Frozen request settings for current Claude models:
  * sampling parameters (temperature / top_p / top_k) are not accepted, so they are never sent;
  * thinking is left at the model default and its depth is pinned with `output_config.effort`
    (set explicitly, because the default differs between models);
  * server-side refusal fallbacks are OFF by default: a benchmark must not let a
    different model answer on behalf of the one being measured. Set
    `params.refusal_fallback: true` to enable them; such responses are then flagged
    (`served_by_fallback`) and excluded from the model's metrics.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse, image_b64


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        self._client = None
        self._import_error: Optional[str] = None
        try:
            import anthropic  # noqa: F401
        except Exception as exc:  # pragma: no cover - depends on the environment
            self._import_error = f"the 'anthropic' package is not installed ({exc})"

    def _get_client(self):
        if self._client is None:
            import anthropic
            # retries are handled (and logged) by the VisiProbe runner
            self._client = anthropic.Anthropic(max_retries=0, timeout=float(self.spec.params.get("timeout", 180.0)))
        return self._client

    def available(self) -> Optional[str]:
        if self._import_error:
            return self._import_error
        # The SDK resolves credentials lazily (API key, auth token, an `ant auth login` profile, or workload
        # identity), so constructing a client proves nothing. Look for a credential source explicitly.
        import os
        sources = [os.environ.get("ANTHROPIC_API_KEY"), os.environ.get("ANTHROPIC_AUTH_TOKEN"),
                   os.environ.get("ANTHROPIC_IDENTITY_TOKEN_FILE") or os.environ.get("ANTHROPIC_IDENTITY_TOKEN")]
        profile_dir = Path.home() / ".config" / "anthropic"
        has_profile = profile_dir.is_dir() and any(profile_dir.iterdir())
        if not any(sources) and not has_profile:
            return "no Anthropic credentials found (set ANTHROPIC_API_KEY, or run `ant auth login`)"
        try:
            self._get_client()
        except Exception as exc:
            return f"Anthropic client could not be created ({type(exc).__name__}: {exc})"[:300]
        return None

    def check_model(self) -> Dict[str, Any]:
        try:
            info = self._get_client().models.retrieve(self.spec.model)
            return {"ok": True, "detail": {"id": info.id, "display_name": getattr(info, "display_name", None)}}
        except Exception as exc:
            return {"ok": False, "detail": f"{type(exc).__name__}: {exc}"[:300]}

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        import anthropic
        params = self.spec.params
        content = []
        if image_path is not None:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                        "data": image_b64(image_path)}})
        content.append({"type": "text", "text": prompt})
        kwargs: Dict[str, Any] = {
            "model": self.spec.model,
            "max_tokens": int(params.get("max_tokens", 16000)),
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        if params.get("effort"):
            kwargs["output_config"] = {"effort": params["effort"]}
        client = self._get_client()
        try:
            if params.get("refusal_fallback"):
                response = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                                       fallbacks="default", **kwargs)
            else:
                response = client.messages.create(**kwargs)
        except anthropic.RateLimitError as exc:
            retry_after = None
            try:
                retry_after = float(exc.response.headers.get("retry-after", ""))
            except Exception:
                pass
            raise ProviderError(f"rate limited: {exc.message}", retryable=True, status=429, retry_after=retry_after) from None
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"HTTP {exc.status_code}: {exc.message}", retryable=exc.status_code >= 500
                                or exc.status_code in (408, 409), status=exc.status_code) from None
        except anthropic.APIConnectionError as exc:
            raise ProviderError(f"network error: {exc}", retryable=True) from None

        text = "".join(block.text for block in response.content if block.type == "text")
        usage = response.usage
        info = {"request_id": getattr(response, "_request_id", None), "stop_reason": response.stop_reason,
                "served_by_fallback": any(block.type == "fallback" for block in response.content)
                or response.model != self.spec.model and bool(params.get("refusal_fallback"))}
        status = "ok"
        if response.stop_reason == "refusal":
            status = "refusal"
            details = getattr(response, "stop_details", None)
            info["refusal_category"] = getattr(details, "category", None) if details else None
        elif response.stop_reason == "max_tokens":
            status = "truncated"
        return ProviderResponse(
            text=text, model_version=response.model,
            usage={"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
            finish_reason=response.stop_reason, raw=info, status=status)
