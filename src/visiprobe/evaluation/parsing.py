"""Response normalisation and deterministic scoring.

No model judges correctness: a prediction is correct only if its normalised
answer equals an acceptable answer (or it abstains when abstention is expected).
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

ABSTAIN = "ABSTAIN"
_ABSTAIN_PHRASES = ("cannot be determined", "can't be determined", "cannot determine", "can't determine", "not enough",
                    "insufficient", "unable to determine", "not visible", "cannot tell", "can't tell", "unknown",
                    "abstain", "n/a", "none of the above", "not determinable", "no tag")
_YES = {"yes", "y", "true", "correct", "affirmative"}
_NO = {"no", "n", "false", "incorrect", "negative"}
_WORD_NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "none": "0"}


def _norm(text: Any) -> str:
    s = str(text).strip().lower()
    s = s.replace("–", "-").replace("—", "-").replace("’", "'")
    s = re.sub(r"^(object|objects|tag|label|option|answer|the object|the tag)\s+", "", s)
    s = re.sub(r"[\"'`*.]+$", "", s)
    s = re.sub(r"^[\"'`*]+", "", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """First JSON object in a response, tolerating code fences and surrounding prose."""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE).replace("```", "")
    depth, start = 0, None
    for i, ch in enumerate(cleaned):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0 and start is not None:
                chunk = cleaned[start:i + 1]
                for candidate in (chunk, re.sub(r",\s*}", "}", chunk), chunk.replace("'", '"')):
                    try:
                        obj = json.loads(candidate)
                        if isinstance(obj, dict):
                            return obj
                    except Exception:
                        continue
                start = None
    return None


def match_option(raw: Any, options: List[str], answer_type: str) -> Optional[str]:
    """Map a free-form answer onto one of the task's options (None if it matches none or several)."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raw = "yes" if raw else "no"
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        raw = str(int(raw)) if float(raw).is_integer() else str(raw)
    s = _norm(raw)
    if not s:
        return None
    normed = {_norm(o): o for o in options}
    if s in normed:
        return normed[s]
    if "nothing" in normed and s in ("none", "no object", "nothing rests on it", "empty"):
        return normed["nothing"]
    if "the floor" in normed and s in ("floor", "ground", "the ground"):
        return normed["the floor"]
    if answer_type == "yesno":
        first = re.split(r"[\s,.;:]", s)[0]
        if first in _YES:
            return normed.get("yes")
        if first in _NO:
            return normed.get("no")
    if answer_type == "integer":
        tok = _WORD_NUM.get(s, s)
        m = re.fullmatch(r"(?:at least |>=\s*)?(\d+)\s*(?:\+|or more|or greater)?(?:\s*(?:objects?|items?|boxes))?", tok)
        if not m:
            # An option line echoed back with its number, e.g. "3) 2" for options 0,1,2,3,4. Accepted only when the
            # number and the text point at the same option, so the reading cannot be ambiguous. (Seen from a real
            # model on the development subset, 2026-11-21.)
            echo = re.fullmatch(r"(\d+)\)\s*(.+)", s)
            if echo and 1 <= int(echo.group(1)) <= len(options) and _norm(options[int(echo.group(1)) - 1]) == _norm(echo.group(2)):
                return options[int(echo.group(1)) - 1]
            return None
        if m.group(1) in normed:
            return normed[m.group(1)]
        for text, option in normed.items():           # an open-ended option such as "2 or more"
            top = re.fullmatch(r"(\d+) or more", text)
            if top and int(m.group(1)) >= int(top.group(1)):
                return option
        return None
    # "2", "2)", "option 2" -> the 2nd option (never for integer answers, where digits are the answer itself)
    m = re.fullmatch(r"(?:option\s*)?#?(\d+)[).:]?", s)
    if m and 1 <= int(m.group(1)) <= len(options):
        return options[int(m.group(1)) - 1]
    m = re.match(r"(\d+)[).:]\s*(.+)", s)
    if m and _norm(m.group(2)) in normed:
        return normed[_norm(m.group(2))]
    hits = [o for n, o in normed.items() if re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", s)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:      # e.g. "between A12 and B07": prefer the longest option that matches in full
        hits.sort(key=len, reverse=True)
        if all(_norm(h) in _norm(hits[0]) for h in hits[1:]):
            return hits[0]
    return None


def _confidence(value: Any) -> Optional[float]:
    try:
        if isinstance(value, str):
            value = value.strip().rstrip("%")
            v = float(value)
            if "%" in str(value) or v > 1.0:
                v = v / 100.0
        else:
            v = float(value)
            if v > 1.0:
                v = v / 100.0
    except Exception:
        return None
    return v if 0.0 <= v <= 1.0 else None


def parse_response(text: Optional[str], task: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise a raw model response into {answer, abstain, confidence, reasoning_summary, parse_status}."""
    out = {"answer": None, "answer_raw": None, "abstain": False, "confidence": None, "reasoning_summary": None,
           "parse_status": "ok"}
    if not text or not str(text).strip():
        out["parse_status"] = "empty"
        return out
    obj = extract_json(text)
    if obj is None:
        out["parse_status"] = "no_json"
        raw = text.strip()
        m = re.search(r"answer\s*[:=]\s*[\"']?([^\n\"']+)", raw, flags=re.IGNORECASE)
        raw_answer = m.group(1) if m else raw
    else:
        low = {str(k).lower(): v for k, v in obj.items()}
        raw_answer = low.get("answer")
        out["confidence"] = _confidence(low.get("confidence"))
        ab = low.get("abstain")
        out["abstain"] = ab is True or (isinstance(ab, str) and ab.strip().lower() in ("true", "yes", "1"))
        rs = low.get("reasoning_summary") or low.get("reasoning") or low.get("explanation")
        out["reasoning_summary"] = str(rs)[:500] if rs is not None else None
    out["answer_raw"] = None if raw_answer is None else str(raw_answer)[:300]
    answer = match_option(raw_answer, task["options"], task["answer_type"])
    if answer is None:
        text_answer = "" if raw_answer is None else _norm(raw_answer)
        if text_answer in ("", "null", "none"):
            # a null answer is the protocol's way of abstaining
            out["abstain"] = out["abstain"] or obj is not None
        elif any(p in text_answer for p in _ABSTAIN_PHRASES):
            out["abstain"] = True
    if out["abstain"]:
        out["answer"] = None
    else:
        out["answer"] = answer
        if answer is None and out["parse_status"] == "ok":
            out["parse_status"] = "unmatched_answer"
    return out


def score(task: Dict[str, Any], parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic outcome of one prediction."""
    should_abstain = task["expected_behavior"] == "abstain"
    if parsed["abstain"]:
        outcome = "correct_abstain" if should_abstain else "over_abstain"
    elif parsed["answer"] is None:
        outcome = "invalid"
    elif should_abstain:
        outcome = "hallucinated_answer"
    else:
        outcome = "correct_answer" if parsed["answer"] in task["acceptable_answers"] else "wrong_answer"
    return {"outcome": outcome, "correct": outcome in ("correct_answer", "correct_abstain")}
