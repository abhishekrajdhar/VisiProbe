"""SIMULATED models for software testing only.

Nothing in this file looks at an image. These backends exist so that the
evaluation pipeline, metrics, dashboard and report can be exercised end to end
without API credentials. Every record they produce is flagged `simulated: true`
and the report refuses to present their numbers as findings.

Profiles (`params.profile`):
  oracle        always returns the reference answer / abstains when it should (scoring upper bound)
  random        uniform random option, never abstains
  first_option  always the first listed option (a pure position prior)
  sim           parametric fake: accuracy depends on category, evidence visibility and scene
                size according to `params`; used to check that the analysis code can recover
                trends that were deliberately planted
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

from .base import ModelSpec, Provider, ProviderResponse


class MockProvider(Provider):
    name = "mock"
    simulated = True

    def generate(self, system: str, prompt: str, image_path: Optional[Path], task: Optional[Dict[str, Any]] = None
                 ) -> ProviderResponse:
        if task is None:
            raise ValueError("the mock provider needs the task record")
        p = self.spec.params
        profile = p.get("profile", "random")
        seed = int(hashlib.sha256(f"{self.spec.name}|{task['task_id']}|{p.get('seed', 0)}".encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        options = task["options"]
        should_abstain = task["expected_behavior"] == "abstain"
        truth = task["reference_answer"]
        answer, abstain, conf = None, False, 0.5

        if profile == "oracle":
            abstain, answer, conf = should_abstain, (None if should_abstain else truth), 0.99
        elif profile == "first_option":
            answer, conf = options[0], 0.9
        elif profile == "random":
            answer, conf = options[int(rng.integers(len(options)))], float(rng.uniform(0.3, 0.9))
        else:
            base = p.get("base_accuracy", {})
            acc = float(base.get(task["category"], base.get("default", 0.7)))
            vis = task["evidence"].get("min_visibility")
            vis = 1.0 if vis is None else float(vis)
            acc *= 1.0 - float(p.get("occlusion_penalty", 0.3)) * (1.0 - vis)
            acc *= 1.0 - float(p.get("complexity_penalty", 0.02)) * max(0, task["evidence"].get("scene_object_count", 6) - 6)
            acc *= {"easy": 1.0, "medium": 0.95, "hard": 0.88}.get(task["difficulty"], 1.0)
            acc = float(np.clip(acc, 1.0 / len(options), 0.98))
            over = float(p.get("overconfidence", 0.1))
            if should_abstain:
                abstain = rng.random() < float(p.get("abstain_recall", 0.5))
                if not abstain:
                    answer = options[int(rng.integers(len(options)))]
                    conf = float(np.clip(rng.normal(0.62 + over, 0.12), 0.05, 0.99))
            elif rng.random() < float(p.get("over_abstain_rate", 0.03)) * (2.0 - vis):
                abstain = True
            else:
                right = rng.random() < acc
                if right:
                    answer = truth
                else:
                    wrong = [o for o in options if o != truth]
                    answer = wrong[int(rng.integers(len(wrong)))]
                conf = float(np.clip(rng.normal((acc + 0.12 if right else acc - 0.15) + over, 0.10), 0.05, 0.99))
            if abstain:
                answer, conf = None, float(np.clip(rng.normal(0.3, 0.1), 0.02, 0.6))

        payload = {"answer": answer, "confidence": round(conf, 3), "abstain": bool(abstain),
                   "reasoning_summary": "SIMULATED output - no image was inspected."}
        style = rng.random()
        if style < 0.80:
            text = json.dumps(payload)
        elif style < 0.92:
            text = "```json\n" + json.dumps(payload, indent=2) + "\n```"
        elif answer is not None and style < 0.96 and task["answer_type"] != "integer":
            payload["answer"] = f"{options.index(answer) + 1}) {answer}"     # exercises option-number parsing
            text = json.dumps(payload)
        else:
            text = "Here is my answer:\n" + json.dumps(payload) + "\nLet me know if you need more detail."
        return ProviderResponse(text=text, model_version=f"simulated/{profile}", finish_reason="stop",
                                usage={"input_tokens": 0, "output_tokens": 0}, raw={"simulated": True})
