"""Local inference for open-weight vision-language models through Hugging Face transformers.

One model per process, on one GPU, one request at a time. The provider exists so that an open-weight model answers
exactly what a hosted model is asked: the same system prompt, the same question and options, the same PNG file, and
its reply goes through the same parser and scorer.

What this module is careful about:

* **No silent CPU fallback.** Unless `params.allow_cpu` is set, the provider refuses to run without CUDA, loads the
  whole model onto one GPU (`device_map={"": index}`; a model that does not fit raises out-of-memory, it is never
  offloaded to the CPU or disk), and the model check fails if any parameter ended up off the GPU.
* **The exact checkpoint is recorded.** The repository's commit hash is read from the Hub; `params.revision` pins it;
  every response reports `<repo>@<commit>` as its model version.
* **Hardware facts are measured, not assumed:** GPU name and memory, peak VRAM after loading and after generating,
  seconds per request, tokens per second, library versions, where the parameters live and in which precision.
* **The image goes in as stored.** The PNG is opened with PIL and handed to the checkpoint's own processor; whatever
  resizing the processor does is the model's documented preprocessing and is recorded with the run.

Settings (all under `params`):

    revision            commit hash, branch or tag to load (pin a commit hash for an evaluation)
    dtype               bfloat16 | float16 | float32, for everything that is not quantized (default bfloat16)
    quantization        null, or keyword arguments for transformers.BitsAndBytesConfig, for example
                        {load_in_4bit: true, bnb_4bit_quant_type: nf4, bnb_4bit_use_double_quant: true,
                         bnb_4bit_compute_dtype: bfloat16, llm_int8_skip_modules: [visual, lm_head]}
    model_class         transformers class to load with (default: AutoModelForImageTextToText)
    max_new_tokens      generation budget (default 512); generation is greedy (do_sample false)
    processor           extra keyword arguments for AutoProcessor.from_pretrained (e.g. min_pixels, max_pixels)
    processor_call      extra keyword arguments for the processor call (e.g. do_pan_and_scan)
    device              CUDA device index (default 0)
    allow_cpu           run without a GPU (tests only; far too slow for an evaluation)
    token_env           environment variable holding a Hub token for licence-gated repositories (default HF_TOKEN)

Time budget. If the environment variable VISIPROBE_LOCAL_DEADLINE holds a Unix time, requests after that moment are
refused locally and returned to the runner as failed calls. A session with a hard time limit can therefore end
cleanly: the run is recorded as incomplete with the exact number of tasks done, nothing is invented for the rest,
and a later run resumes with the missing tasks.

The transformers code path in `TransformersBackend` has only been executed on a GPU machine; the local test suite
replaces the backend and checks the logic around it.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import ModelSpec, Provider, ProviderError, ProviderResponse

DEFAULT_MAX_NEW_TOKENS = 512
_LOCK = threading.Lock()                 # one generation at a time: a single GPU, a single model
_BACKENDS: Dict[str, Any] = {}


def _versions() -> Dict[str, Optional[str]]:
    out: Dict[str, Optional[str]] = {}
    for name in ("torch", "transformers", "accelerate", "bitsandbytes", "huggingface_hub", "tokenizers", "PIL"):
        try:
            mod = __import__(name)
            out[name] = getattr(mod, "__version__", "unknown")
        except Exception:
            out[name] = None
    return out


def gpu_report() -> Dict[str, Any]:
    """What the GPU is, as torch sees it. Never raises."""
    try:
        import torch
    except Exception as exc:
        return {"cuda_available": False, "detail": f"torch is not importable: {exc}"}
    rep: Dict[str, Any] = {"cuda_available": bool(torch.cuda.is_available()), "torch": torch.__version__,
                           "cuda_runtime": getattr(torch.version, "cuda", None)}
    if not rep["cuda_available"]:
        return rep
    try:
        rep["device_count"] = torch.cuda.device_count()
        rep["devices"] = []
        for i in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(i)
            rep["devices"].append({"index": i, "name": props.name, "total_memory_mb": round(props.total_memory / 2 ** 20),
                                   "compute_capability": f"{props.major}.{props.minor}"})
        try:
            rep["bf16_supported_natively"] = bool(torch.cuda.is_bf16_supported(including_emulation=False))
        except TypeError:
            rep["bf16_supported_natively"] = None
        try:
            rep["bf16_usable"] = bool(torch.cuda.is_bf16_supported())
        except Exception:
            rep["bf16_usable"] = None
        # a GPU that torch can see but has no compiled kernels for fails only on first use: use it once
        x = torch.ones(8, device="cuda:0", dtype=torch.float16)
        rep["cuda_smoke"] = float((x * 2).sum().item()) == 16.0
    except Exception as exc:
        rep["cuda_smoke"] = False
        rep["cuda_error"] = str(exc)[:300]
    return rep


class TransformersBackend:
    """The part that touches torch and transformers. Replaced by a fake in the local tests."""

    def __init__(self, spec: ModelSpec):
        self.spec = spec
        self.params = spec.params
        self.model = None
        self.processor = None
        self.info: Dict[str, Any] = {}

    # ---- hub -----------------------------------------------------------------------------------
    def _token(self) -> Optional[str]:
        return os.environ.get(str(self.params.get("token_env", "HF_TOKEN"))) or None

    def hub_info(self) -> Dict[str, Any]:
        """Repository facts from the Hub, and whether its files can actually be downloaded with this token."""
        from huggingface_hub import HfApi, hf_hub_download
        from huggingface_hub.utils import GatedRepoError, HfHubHTTPError, RepositoryNotFoundError, RevisionNotFoundError
        repo, rev = self.spec.model, self.params.get("revision")
        try:
            meta = HfApi().model_info(repo, revision=rev, token=self._token())
        except GatedRepoError:
            raise ProviderError(f"'{repo}' is licence-gated and this token has no access to it", retryable=False, status=403) from None
        except RepositoryNotFoundError:
            raise ProviderError(f"repository '{repo}' was not found on the Hugging Face Hub (or is private)", retryable=False, status=404) from None
        except RevisionNotFoundError:
            raise ProviderError(f"revision '{rev}' does not exist in '{repo}'", retryable=False, status=404) from None
        except HfHubHTTPError as exc:
            raise ProviderError(f"Hub lookup failed for '{repo}': {str(exc)[:200]}", retryable=False) from None
        card = getattr(meta, "card_data", None)
        card = card.to_dict() if hasattr(card, "to_dict") else (card or {})
        info = {"repo_id": repo, "requested_revision": rev, "commit_sha": meta.sha, "gated": getattr(meta, "gated", None),
                "license": card.get("license"), "license_name": card.get("license_name"), "license_link": card.get("license_link"),
                "pipeline_tag": getattr(meta, "pipeline_tag", None), "library_name": getattr(meta, "library_name", None),
                "last_modified": str(getattr(meta, "last_modified", "") or ""), "token_supplied": bool(self._token())}
        try:
            hf_hub_download(repo, "config.json", revision=meta.sha, token=self._token())
            info["files_accessible"] = True
        except GatedRepoError:
            info["files_accessible"] = False
            raise ProviderError(
                f"'{repo}' is licence-gated (gated={info['gated']}) and its files are not accessible: accept the licence on "
                f"the model page with a Hugging Face account and supply that account's token in "
                f"{self.params.get('token_env', 'HF_TOKEN')}", retryable=False, status=403) from None
        except HfHubHTTPError as exc:
            raise ProviderError(f"cannot download from '{repo}': {str(exc)[:200]}", retryable=False) from None
        return info

    # ---- loading -------------------------------------------------------------------------------
    def load(self) -> Dict[str, Any]:
        if self.model is not None:
            return self.info
        import torch
        import transformers
        t0 = time.time()
        hub = self.hub_info()
        p = self.params
        allow_cpu = bool(p.get("allow_cpu"))
        use_cuda = torch.cuda.is_available()
        if not use_cuda and not allow_cpu:
            raise ProviderError("no CUDA GPU is available; refusing to run on the CPU", retryable=False)
        index = int(p.get("device", 0))
        dtype_name = str(p.get("dtype", "bfloat16"))
        dtype = getattr(torch, dtype_name)
        kwargs: Dict[str, Any] = {"revision": hub["commit_sha"], "token": self._token(),
                                  "device_map": {"": index} if use_cuda else "cpu", "low_cpu_mem_usage": True}
        if p.get("attn_implementation"):
            kwargs["attn_implementation"] = p["attn_implementation"]
        quant = p.get("quantization")
        if quant:
            q = dict(quant)
            if isinstance(q.get("bnb_4bit_compute_dtype"), str):
                q["bnb_4bit_compute_dtype"] = getattr(torch, q["bnb_4bit_compute_dtype"])
            kwargs["quantization_config"] = transformers.BitsAndBytesConfig(**q)
        cls_name = str(p.get("model_class") or "AutoModelForImageTextToText")
        cls = getattr(transformers, cls_name, None) or getattr(transformers, "AutoModelForImageTextToText", None) \
            or getattr(transformers, "AutoModelForMultimodalLM")
        torch.manual_seed(0)
        if use_cuda:
            torch.cuda.reset_peak_memory_stats(index)
        try:
            try:
                model = cls.from_pretrained(self.spec.model, torch_dtype=dtype, **kwargs)
                dtype_kwarg = "torch_dtype"
            except TypeError as exc:
                if "torch_dtype" not in str(exc):
                    raise
                model = cls.from_pretrained(self.spec.model, dtype=dtype, **kwargs)
                dtype_kwarg = "dtype"
        except ProviderError:
            raise
        except Exception as exc:
            if "out of memory" in str(exc).lower():
                raise ProviderError(f"CUDA out of memory while loading {self.spec.model} ({dtype_name}, quantization={bool(quant)}): "
                                    f"{str(exc)[:200]}", retryable=False) from None
            raise ProviderError(f"could not load {self.spec.model}: {type(exc).__name__}: {str(exc)[:400]}", retryable=False) from None
        model.eval()
        processor = transformers.AutoProcessor.from_pretrained(self.spec.model, revision=hub["commit_sha"], token=self._token(),
                                                               **dict(p.get("processor") or {}))
        self.model, self.processor = model, processor

        devices: Dict[str, int] = {}
        dtypes: Dict[str, int] = {}
        n_params = 0
        for prm in model.parameters():
            devices[str(prm.device)] = devices.get(str(prm.device), 0) + prm.numel()
            dtypes[str(prm.dtype).replace("torch.", "")] = dtypes.get(str(prm.dtype).replace("torch.", ""), 0) + prm.numel()
            n_params += prm.numel()
        quantized_layers = sum(1 for m in model.modules() if type(m).__name__ in ("Linear4bit", "Linear8bitLt"))
        ip = getattr(processor, "image_processor", None)
        ip_cfg = ip.to_dict() if hasattr(ip, "to_dict") else {}
        keep = ("image_processor_type", "size", "min_pixels", "max_pixels", "patch_size", "merge_size", "temporal_patch_size", "do_resize",
                "resample", "do_rescale", "rescale_factor", "do_normalize", "image_mean", "image_std", "do_convert_rgb", "do_pan_and_scan",
                "pan_and_scan_min_crop_size", "pan_and_scan_max_num_crops", "pan_and_scan_min_ratio_to_activate", "image_seq_length")
        template = getattr(processor, "chat_template", None) or getattr(getattr(processor, "tokenizer", None), "chat_template", None)
        gen_cfg = model.generation_config.to_dict() if getattr(model, "generation_config", None) is not None else {}
        gpu = gpu_report()
        self.info = {
            **hub, "model_version": f"{self.spec.model}@{hub['commit_sha']}", "model_class": type(model).__name__,
            "processor_class": type(processor).__name__, "dtype_requested": dtype_name, "dtype_keyword": dtype_kwarg,
            "quantization": quant or None, "quantized_linear_layers": quantized_layers,
            "parameters": n_params, "parameter_devices": devices, "parameter_dtypes": dtypes,
            "all_parameters_on_gpu": bool(use_cuda and all(d.startswith("cuda") for d in devices)),
            "hf_device_map": {str(k): str(v) for k, v in (getattr(model, "hf_device_map", None) or {}).items()},
            "device": f"cuda:{index}" if use_cuda else "cpu", "gpu": gpu,
            "gpu_name": (gpu.get("devices") or [{}])[index if use_cuda and index < len(gpu.get("devices") or []) else 0].get("name") if use_cuda else None,
            "load_seconds": round(time.time() - t0, 1),
            "vram_after_load_mb": round(torch.cuda.max_memory_allocated(index) / 2 ** 20) if use_cuda else None,
            "vram_reserved_after_load_mb": round(torch.cuda.max_memory_reserved(index) / 2 ** 20) if use_cuda else None,
            "image_preprocessing": {k: ip_cfg[k] for k in keep if k in ip_cfg},
            "processor_arguments": dict(p.get("processor") or {}), "processor_call_arguments": dict(p.get("processor_call") or {}),
            "chat_template_sha256": hashlib.sha256(str(template).encode()).hexdigest()[:16] if template else None,
            "generation": {"do_sample": False, "num_beams": 1, "max_new_tokens": int(p.get("max_new_tokens", DEFAULT_MAX_NEW_TOKENS)),
                           "checkpoint_defaults_still_in_effect": {k: gen_cfg[k] for k in ("repetition_penalty", "eos_token_id", "pad_token_id", "bos_token_id") if k in gen_cfg}},
            "versions": _versions(),
        }
        return self.info

    # ---- one request ---------------------------------------------------------------------------
    def generate(self, system: str, prompt: str, image_path: Optional[Path]) -> Dict[str, Any]:
        import torch
        from PIL import Image
        info = self.load()
        model, processor, p = self.model, self.processor, self.params
        max_new = int(p.get("max_new_tokens", DEFAULT_MAX_NEW_TOKENS))
        user: List[Dict[str, Any]] = []
        image = None
        if image_path is not None:
            image = Image.open(image_path).convert("RGB")
            user.append({"type": "image"})
        user.append({"type": "text", "text": prompt})
        messages = [{"role": "system", "content": [{"type": "text", "text": system}]}, {"role": "user", "content": user}]
        text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        call = dict(p.get("processor_call") or {})
        if image is not None:
            inputs = processor(text=[text], images=[image], return_tensors="pt", **call)
        else:
            inputs = processor(text=[text], return_tensors="pt")
        device = info["device"]
        try:
            inputs = inputs.to(device, dtype=model.dtype)
        except TypeError:
            inputs = inputs.to(device)
        input_len = int(inputs["input_ids"].shape[-1])
        index = int(p.get("device", 0))
        t0 = time.time()
        try:
            with torch.inference_mode():
                out = model.generate(**inputs, max_new_tokens=max_new, do_sample=False, num_beams=1)
        except Exception as exc:
            if "out of memory" in str(exc).lower():
                torch.cuda.empty_cache()
                raise ProviderError(f"CUDA out of memory during generation: {str(exc)[:200]}", retryable=False) from None
            raise ProviderError(f"generation failed: {type(exc).__name__}: {str(exc)[:300]}", retryable=False) from None
        seconds = time.time() - t0
        new_ids = out[0][input_len:]
        n_out = int(new_ids.shape[-1])
        eos = model.generation_config.eos_token_id if getattr(model, "generation_config", None) is not None else None
        eos_ids = set(eos if isinstance(eos, (list, tuple)) else [eos]) - {None}
        tok_eos = getattr(getattr(processor, "tokenizer", None), "eos_token_id", None)
        if tok_eos is not None:
            eos_ids.add(tok_eos)
        ended = n_out > 0 and int(new_ids[-1]) in eos_ids
        finish = "stop" if (ended or n_out < max_new) else "length"
        decoded = processor.decode(new_ids, skip_special_tokens=True)
        grid = inputs.get("image_grid_thw") if hasattr(inputs, "get") else None
        pix = inputs.get("pixel_values") if hasattr(inputs, "get") else None
        cuda = device.startswith("cuda")
        return {
            "text": decoded.strip(), "input_tokens": input_len, "output_tokens": n_out, "finish_reason": finish,
            "meta": {"generation_seconds": round(seconds, 3), "tokens_per_second": round(n_out / seconds, 2) if seconds > 0 else None,
                     "peak_vram_mb": round(torch.cuda.max_memory_allocated(index) / 2 ** 20) if cuda else None,
                     "peak_vram_reserved_mb": round(torch.cuda.max_memory_reserved(index) / 2 ** 20) if cuda else None,
                     "device": device, "image_size": list(image.size) if image is not None else None,
                     "image_grid_thw": grid.tolist() if grid is not None else None,
                     "pixel_values_shape": list(pix.shape) if pix is not None else None,
                     "prompt_sha256": hashlib.sha256(text.encode()).hexdigest()[:16]},
        }


BACKEND_FACTORY = TransformersBackend        # the local tests swap this for a fake


def _backend_key(spec: ModelSpec) -> str:
    return json.dumps([spec.model, spec.params], sort_keys=True, default=str)


def get_backend(spec: ModelSpec):
    key = _backend_key(spec)
    with _LOCK:
        if key not in _BACKENDS:
            if _BACKENDS and not spec.params.get("allow_cpu"):
                # a second model in the same process would share the GPU with the first: free it first
                for old in list(_BACKENDS):
                    backend = _BACKENDS.pop(old)
                    backend.model = backend.processor = None
                try:
                    import gc

                    import torch
                    gc.collect()
                    torch.cuda.empty_cache()
                except Exception:
                    pass
            _BACKENDS[key] = BACKEND_FACTORY(spec)
        return _BACKENDS[key]


def reset_backends() -> None:
    with _LOCK:
        _BACKENDS.clear()


class HFLocalProvider(Provider):
    name = "hf_local"

    def available(self) -> Optional[str]:
        if BACKEND_FACTORY is not TransformersBackend:
            return None                                              # a test backend brings its own environment
        try:
            import torch
            import transformers  # noqa: F401
        except Exception as exc:
            return f"local inference needs torch and transformers ({type(exc).__name__}: {str(exc)[:80]})"
        if self.spec.params.get("quantization"):
            try:
                import bitsandbytes  # noqa: F401
            except Exception:
                return "params.quantization is set but bitsandbytes is not installed"
        if not torch.cuda.is_available() and not self.spec.params.get("allow_cpu"):
            return "no CUDA GPU is available; local inference refuses to fall back to the CPU (params.allow_cpu overrides)"
        return None

    def check_model(self) -> Dict[str, Any]:
        """Loads the checkpoint and reports where it came from and what the hardware is doing with it."""
        try:
            info = get_backend(self.spec).load()
        except ProviderError as exc:
            return {"ok": False, "detail": str(exc)[:500]}
        except Exception as exc:                     # anything unforeseen in the loading code: report it, do not crash the check
            import traceback
            return {"ok": False, "detail": f"{type(exc).__name__}: {str(exc)[:300]} | " + " <- ".join(traceback.format_exc().strip().splitlines()[-6:])[:900]}
        problems = []
        if not info.get("all_parameters_on_gpu") and not self.spec.params.get("allow_cpu"):
            problems.append(f"parameters are not all on the GPU: {info.get('parameter_devices')}")
        pinned = self.spec.params.get("revision")
        if pinned and len(str(pinned)) == 40 and info.get("commit_sha") != pinned:
            problems.append(f"loaded commit {info.get('commit_sha')} differs from the pinned revision {pinned}")
        return {"ok": not problems, "detail": {**info, "problems": problems}}

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        deadline = os.environ.get("VISIPROBE_LOCAL_DEADLINE")
        if deadline and time.time() > float(deadline):
            raise ProviderError("not sent: the time budget for this session is used up (VISIPROBE_LOCAL_DEADLINE)", retryable=False)
        backend = get_backend(self.spec)
        try:
            with _LOCK:
                res = backend.generate(system, prompt, image_path)
        except ProviderError:
            raise
        except Exception as exc:                     # a failed local call is a logged failure like any other, never a crash
            import traceback
            raise ProviderError(f"local inference failed: {type(exc).__name__}: {str(exc)[:300]} | "
                                + " <- ".join(traceback.format_exc().strip().splitlines()[-5:])[:700], retryable=False) from None
        info = backend.info or {}
        return ProviderResponse(
            text=res["text"], model_version=info.get("model_version") or self.spec.model,
            finish_reason=res["finish_reason"], status="truncated" if res["finish_reason"] == "length" else "ok",
            usage={"input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"]},
            raw={**res.get("meta", {}), "gpu_name": info.get("gpu_name"), "quantized": bool(info.get("quantization")),
                 "dtype": info.get("dtype_requested")})
