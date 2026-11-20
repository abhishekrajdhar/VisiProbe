"""Provider interface shared by every model backend."""
from __future__ import annotations

import base64
import hashlib
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class ModelSpec:
    name: str                       # run name, used for result files
    provider: str                   # anthropic | openai | gemini | openai_compatible | mock
    model: str                      # provider model identifier, frozen in the run manifest
    params: Dict[str, Any] = field(default_factory=dict)   # decoding / request parameters, frozen
    rpm: int = 60                   # requests per minute
    concurrency: int = 4
    enabled: bool = True
    api_key_env: Optional[str] = None
    base_url: Optional[str] = None


@dataclass
class ProviderResponse:
    text: str
    model_version: Optional[str] = None     # identifier reported back by the API
    usage: Dict[str, Any] = field(default_factory=dict)
    finish_reason: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)
    status: str = "ok"                      # ok | refusal | truncated


class ProviderError(Exception):
    def __init__(self, message: str, retryable: bool = False, status: Optional[int] = None,
                 retry_after: Optional[float] = None):
        super().__init__(message)
        self.retryable, self.status, self.retry_after = retryable, status, retry_after


class Provider:
    """One method to implement: `generate`. `simulated` marks backends that are not real models."""

    name = "base"
    simulated = False

    def __init__(self, spec: ModelSpec):
        self.spec = spec

    def available(self) -> Optional[str]:
        """None when usable, otherwise a human-readable reason (missing key, missing package)."""
        return None

    def check_model(self) -> Dict[str, Any]:
        """Ask the provider whether the configured model identifier exists (no generation, no cost).

        Returns {"ok": bool, "detail": ...}. Raises nothing: an unreachable endpoint is reported as not ok.
        """
        return {"ok": True, "detail": "no model registry for this provider"}

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        raise NotImplementedError


def image_b64(path: Path) -> str:
    return base64.standard_b64encode(Path(path).read_bytes()).decode("ascii")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def get_json(url: str, headers: Dict[str, str], timeout: float = 30.0) -> Dict[str, Any]:
    """JSON GET with the same typed errors as post_json."""
    return post_json(url, None, headers, timeout)


def post_json(url: str, body: Optional[Dict[str, Any]], headers: Dict[str, str], timeout: float = 120.0) -> Dict[str, Any]:
    """Minimal JSON POST (GET when `body` is None) with typed errors (standard library only, no SDK needed)."""
    if body is None:
        req = urllib.request.Request(url, headers=dict(headers), method="GET")
    else:
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        retry_after = exc.headers.get("retry-after") if exc.headers else None
        try:
            retry_after = float(retry_after) if retry_after else None
        except ValueError:
            retry_after = None
        raise ProviderError(f"HTTP {exc.code}: {detail}", retryable=exc.code in (408, 409, 429) or exc.code >= 500,
                            status=exc.code, retry_after=retry_after) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ProviderError(f"network error: {exc}", retryable=True) from None
