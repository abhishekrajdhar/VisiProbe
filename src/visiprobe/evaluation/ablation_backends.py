"""Backends for the image ablation (Phase 5): the same models as the frozen protocols, able to take more than one image
and per-request image-processor arguments.

Nothing here changes the frozen providers. The local backend subclasses the pinned `TransformersBackend`, so the
checkpoint, revision, quantization, dtype and decoding settings are loaded by exactly the same code; only the request
is assembled here. The hosted backend sends the same request settings as the pinned Anthropic provider.

Interface used by `ablation.run_ablation`:

    generate_images(system, prompt, image_paths, processor_call) -> {"text", "finish_reason", "input_tokens",
                                                                      "output_tokens", "meta", "model_version"}
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .providers.base import ModelSpec, ProviderError, image_b64
from .providers.hf_local_provider import DEFAULT_MAX_NEW_TOKENS, TransformersBackend


class LocalImagesBackend(TransformersBackend):
    """Pinned local loader, with a request that may carry several images and extra processor arguments."""

    def generate_images(self, system: str, prompt: str, image_paths: List[Path], processor_call: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        import torch
        from PIL import Image
        info = self.load()
        model, processor, p = self.model, self.processor, self.params
        max_new = int(p.get("max_new_tokens", DEFAULT_MAX_NEW_TOKENS))
        images = [Image.open(q).convert("RGB") for q in image_paths]
        user: List[Dict[str, Any]] = [{"type": "image"} for _ in images] + [{"type": "text", "text": prompt}]
        messages = [{"role": "system", "content": [{"type": "text", "text": system}]}, {"role": "user", "content": user}]
        text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        call = {**dict(p.get("processor_call") or {}), **dict(processor_call or {})}
        form = "none"
        if not images:
            inputs = processor(text=[text], return_tensors="pt")
        elif len(images) == 1:
            inputs, form = processor(text=[text], images=images, return_tensors="pt", **call), "flat"       # exactly as the frozen backend does
        else:
            # one prompt with N images: processors differ in whether they want [[a, b]] or [a, b]; record which one was used
            try:
                inputs, form = processor(text=[text], images=[images], return_tensors="pt", **call), "nested"
            except Exception as first:
                try:
                    inputs, form = processor(text=[text], images=images, return_tensors="pt", **call), "flat"
                except Exception as second:
                    raise ProviderError(f"the processor rejected {len(images)} images with arguments {call}: nested form: {type(first).__name__}: {str(first)[:140]}; "
                                        f"flat form: {type(second).__name__}: {str(second)[:140]}", retryable=False) from None
        device = info["device"]
        try:
            inputs = inputs.to(device, dtype=model.dtype)
        except TypeError:
            inputs = inputs.to(device)
        input_len = int(inputs["input_ids"].shape[-1])
        index = int(p.get("device", 0))
        cuda = device.startswith("cuda")
        if cuda:
            torch.cuda.reset_peak_memory_stats(index)          # CUDA is initialised by now (the model is loaded), so this is safe
        t0 = time.time()
        try:
            with torch.inference_mode():
                out = model.generate(**inputs, max_new_tokens=max_new, do_sample=False, num_beams=1)
        except Exception as exc:
            if "out of memory" in str(exc).lower():
                torch.cuda.empty_cache()
                raise ProviderError(f"CUDA out of memory during generation ({len(images)} image(s), {input_len} input tokens): {str(exc)[:160]}", retryable=False) from None
            raise ProviderError(f"generation failed: {type(exc).__name__}: {str(exc)[:300]}", retryable=False) from None
        seconds = time.time() - t0
        new_ids = out[0][input_len:]
        n_out = int(new_ids.shape[-1])
        eos = model.generation_config.eos_token_id if getattr(model, "generation_config", None) is not None else None
        eos_ids = set(eos if isinstance(eos, (list, tuple)) else [eos]) - {None}
        tok_eos = getattr(getattr(processor, "tokenizer", None), "eos_token_id", None)
        if tok_eos is not None:
            eos_ids.add(tok_eos)
        finish = "stop" if ((n_out > 0 and int(new_ids[-1]) in eos_ids) or n_out < max_new) else "length"
        grid = inputs.get("image_grid_thw") if hasattr(inputs, "get") else None
        pix = inputs.get("pixel_values") if hasattr(inputs, "get") else None
        return {"text": processor.decode(new_ids, skip_special_tokens=True).strip(), "input_tokens": input_len, "output_tokens": n_out, "finish_reason": finish,
                "model_version": info.get("model_version"),
                "meta": {"generation_seconds": round(seconds, 3), "peak_vram_mb": round(torch.cuda.max_memory_allocated(index) / 2 ** 20) if cuda else None,
                         "device": device, "image_sizes": [list(i.size) for i in images], "images_argument_form": form, "processor_call": call,
                         "image_grid_thw": grid.tolist() if grid is not None else None, "pixel_values_shape": list(pix.shape) if pix is not None else None,
                         "prompt_sha256": hashlib.sha256(text.encode()).hexdigest()[:16], "gpu_name": info.get("gpu_name"),
                         "quantized": bool(info.get("quantization")), "dtype": info.get("dtype_requested")}}


class AnthropicImagesBackend:
    """Same request settings as the pinned Anthropic provider (no sampling parameters, effort pinned, no fallback model)."""

    def __init__(self, spec: ModelSpec):
        self.spec = spec
        self._client = None

    def generate_images(self, system: str, prompt: str, image_paths: List[Path], processor_call: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        import anthropic
        if self._client is None:
            self._client = anthropic.Anthropic(max_retries=0, timeout=float(self.spec.params.get("timeout", 180.0)))
        content: List[Dict[str, Any]] = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image_b64(q)}} for q in image_paths]
        content.append({"type": "text", "text": prompt})
        kwargs: Dict[str, Any] = {"model": self.spec.model, "max_tokens": int(self.spec.params.get("max_tokens", 16000)), "system": system,
                                  "messages": [{"role": "user", "content": content}]}
        if self.spec.params.get("effort"):
            kwargs["output_config"] = {"effort": self.spec.params["effort"]}
        try:
            response = self._client.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"HTTP {exc.status_code}: {exc.message}", retryable=False, status=exc.status_code) from None
        except anthropic.APIConnectionError as exc:
            raise ProviderError(f"network error: {exc}", retryable=False) from None
        if response.stop_reason == "refusal":
            raise ProviderError("the model declined the request (stop_reason: refusal)", retryable=False)
        return {"text": "".join(b.text for b in response.content if b.type == "text"), "finish_reason": response.stop_reason,
                "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens, "model_version": response.model,
                "meta": {"image_count": len(image_paths)}}


class RehearsalBackend:
    """No model at all: always abstains. Only for rehearsing the notebook's control flow (VISIPROBE_ABLATION_REHEARSAL=1).

    Its replies are marked `simulated` and must never be reported as results.
    """

    def __init__(self, spec: ModelSpec):
        self.spec = spec

    def generate_images(self, system: str, prompt: str, image_paths: List[Path], processor_call: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {"text": '{"answer": null, "confidence": 0.0, "abstain": true, "reasoning_summary": "rehearsal: no model was run"}', "finish_reason": "stop",
                "input_tokens": 100 * len(image_paths) + (100 if processor_call else 0), "output_tokens": 20, "model_version": "REHEARSAL (no model)",
                "meta": {"simulated": True, "peak_vram_mb": None, "pixel_values_shape": [len(image_paths), 3, 0, 0]}}


BACKENDS = {"hf_local": LocalImagesBackend, "anthropic": AnthropicImagesBackend}
FACTORY_OVERRIDE = None      # the local tests set this to a fake


def make_backend(spec: ModelSpec):
    if FACTORY_OVERRIDE is not None:
        return FACTORY_OVERRIDE(spec)
    import os
    if os.environ.get("VISIPROBE_ABLATION_REHEARSAL") == "1":
        return RehearsalBackend(spec)
    if spec.provider not in BACKENDS:
        raise ProviderError(f"the ablation has no backend for provider '{spec.provider}'", retryable=False)
    if spec.provider == "hf_local":
        from .providers import initialise_cuda
        initialise_cuda()
    return BACKENDS[spec.provider](spec)
