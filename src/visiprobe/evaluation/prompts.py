"""Frozen prompts. Changing anything here must bump PROMPT_VERSION (it is part of every cache key)."""
from __future__ import annotations

import hashlib
from typing import Any, Dict

PROMPT_VERSION = "v1"

SYSTEM_PROMPT = """You are taking a visual reasoning test about one image of a warehouse. Answer only from what is visible in the image.

Conventions used by every question:
- Objects are identified by white tags with black text such as "K52". A tag sits on the object it names; when a tag is drawn beside its object, a thin line from the tag ends in a dot on that object.
- "Left" and "right" refer to the image as seen by the camera.
- The dark grid lines on the floor are exactly 1 metre apart.
- Unless a question says otherwise, distances and gaps are measured along the floor between the nearest edges of the objects.

Abstention rule: if the image does not contain enough visual evidence to answer (for example an object named in the question has no tag anywhere in the image, or the region that decides the answer is hidden from view), do not guess. Abstain instead.

Reply with a single JSON object and nothing else:
{"answer": <one of the listed options copied exactly, or null when abstaining>, "confidence": <number from 0 to 1, your probability that your answer is correct>, "abstain": <true or false>, "reasoning_summary": <one short sentence naming the visual evidence you used>}"""

BLIND_NOTE = ("\n\nControl condition: the image is withheld on purpose. Give your single best guess from the question "
              "text alone and do not abstain.")


def build_user_prompt(task: Dict[str, Any]) -> str:
    options = "\n".join(f"{i}) {opt}" for i, opt in enumerate(task["options"], 1))
    return f"Question: {task['question']}\nOptions:\n{options}"


def system_prompt(blind: bool = False) -> str:
    return SYSTEM_PROMPT + (BLIND_NOTE if blind else "")


def prompt_fingerprint() -> str:
    return hashlib.sha256((PROMPT_VERSION + SYSTEM_PROMPT + BLIND_NOTE).encode()).hexdigest()[:12]
