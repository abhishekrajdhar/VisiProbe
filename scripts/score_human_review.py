"""Score blinded human reviews of the geometric tasks against the sealed key (Phase 5).

Reads the response files reviewers downloaded from the kit, checks each against the key's hash, and reports

  * per reviewer and pooled: agreement with the reference on answerable items, "cannot be determined" on answerable
    and on unobservable items;
  * agreement between reviewers (pairwise agreement and Fleiss' kappa over items every reviewer answered);
  * per item: the majority human answer, and whether it matches the reference;
  * only then, model replies: whether the items people find undecidable are the ones the evaluated systems miss.

It never edits the dataset or any result. Imports nothing from the `visiprobe` package.

Usage: python scripts/score_human_review.py experiments/phase5_validation/human_review/responses/*.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT = A.ROOT
CANNOT = "CANNOT_DETERMINE"


def norm(v):
    return str(v).strip().lower()


def human_outcome(answer, key_item):
    """-> agrees | disagrees | cannot (answerable items); abstains | answers (unobservable items)."""
    if key_item["expected_behavior"] == "abstain":
        return "abstains" if answer == CANNOT else "answers"
    if answer == CANNOT:
        return "cannot"
    return "agrees" if norm(answer) in {norm(a) for a in key_item["acceptable_answers"]} else "disagrees"


def fleiss_kappa(table):
    """table: list of per-item Counters over categories, the same number of ratings per item."""
    if not table:
        return None
    n = sum(table[0].values())
    if n < 2 or any(sum(c.values()) != n for c in table):
        return None
    cats = sorted({k for c in table for k in c})
    p_j = {k: sum(c[k] for c in table) / (len(table) * n) for k in cats}
    p_i = [(sum(v * v for v in c.values()) - n) / (n * (n - 1)) for c in table]
    p_bar, p_e = sum(p_i) / len(p_i), sum(v * v for v in p_j.values())
    return None if p_e == 1 else (p_bar - p_e) / (1 - p_e)


def score(response_paths, key_path, with_models=True):
    key_text = Path(key_path).read_text(encoding="utf-8")
    key_sha = hashlib.sha256(key_text.encode()).hexdigest()
    key = json.loads(key_text)["items"]
    reviews, rejected = {}, []
    for p in response_paths:
        r = json.loads(Path(p).read_text(encoding="utf-8"))
        if r.get("key_sha256") != key_sha:
            rejected.append({"file": str(p), "reason": "response was made with a different kit or key"})
            continue
        reviews[r["reviewer"]] = r
    out = {"key_sha256": key_sha, "items_in_key": len(key), "reviewers": sorted(reviews), "rejected_files": rejected, "per_reviewer": {}, "per_item": {}}
    for name, r in reviews.items():
        c = Counter()
        for code, a in r["answers"].items():
            if code in key:
                c[human_outcome(a["answer"], key[code])] += 1
        n_ans, n_un = c["agrees"] + c["disagrees"] + c["cannot"], c["abstains"] + c["answers"]
        out["per_reviewer"][name] = {
            "items_answered": sum(c.values()), "answerable_items": n_ans, "agrees_with_reference": c["agrees"], "disagrees_with_reference": c["disagrees"],
            "cannot_determine_on_answerable": c["cannot"], "unobservable_items": n_un, "cannot_determine_on_unobservable": c["abstains"],
            "answers_on_unobservable": c["answers"], "agreement_rate_on_answerable": (c["agrees"] / n_ans if n_ans else None)}
    for code, k in key.items():
        answers = {name: r["answers"][code]["answer"] for name, r in reviews.items() if code in r["answers"]}
        votes = Counter(norm(a) if a != CANNOT else CANNOT for a in answers.values())
        majority, count = (votes.most_common(1)[0] if votes else (None, 0))
        outcomes = Counter(human_outcome(a, k) for a in answers.values())
        out["per_item"][code] = {"task_id": k["task_id"], "template": k["template"], "expected_behavior": k["expected_behavior"], "reference": k["reference_answer"],
                                 "reviews": len(answers), "votes": dict(votes), "majority": majority, "majority_share": (count / len(answers) if answers else None),
                                 "outcomes": dict(outcomes),
                                 "human_majority_supports_reference": (None if not answers else
                                                                       (majority == CANNOT) if k["expected_behavior"] == "abstain" else
                                                                       (majority != CANNOT and majority in {norm(a) for a in k["acceptable_answers"]}) and count / len(answers) > 0.5)}
    complete = [code for code in key if all(code in r["answers"] for r in reviews.values())]
    table = [Counter(norm(r["answers"][code]["answer"]) if r["answers"][code]["answer"] != CANNOT else CANNOT for r in reviews.values()) for code in complete]
    names = sorted(reviews)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    out["between_reviewers"] = {
        "items_answered_by_all": len(complete), "fleiss_kappa": fleiss_kappa(table) if len(names) >= 2 else None,
        "pairwise_agreement": {f"{a} / {b}": (sum(1 for code in complete if reviews[a]["answers"][code]["answer"] == reviews[b]["answers"][code]["answer"]) / len(complete) if complete else None)
                               for a, b in pairs}}
    items = out["per_item"].values()
    ans = [x for x in items if x["expected_behavior"] == "answer" and x["reviews"]]
    clear_majority = lambda x: x["majority_share"] is not None and x["majority_share"] > 0.5  # noqa: E731
    out["summary"] = {
        "answerable_items_reviewed": len(ans), "answerable_where_majority_supports_reference": sum(1 for x in ans if x["human_majority_supports_reference"]),
        "answerable_where_majority_cannot_determine": [x["task_id"] for x in ans if clear_majority(x) and x["majority"] == CANNOT],
        "answerable_where_majority_contradicts_reference": [x["task_id"] for x in ans if clear_majority(x) and x["majority"] != CANNOT and not x["human_majority_supports_reference"]],
        "answerable_where_reviewers_are_split": [x["task_id"] for x in ans if not clear_majority(x)],
        "unobservable_where_majority_answers": [x["task_id"] for x in items if x["expected_behavior"] == "abstain" and x["reviews"] and clear_majority(x) and x["majority"] != CANNOT]}
    if with_models and reviews:
        _, _, runs = A.load()
        doubtful = set(out["summary"]["answerable_where_majority_cannot_determine"] + out["summary"]["answerable_where_majority_contradicts_reference"])
        supported = {x["task_id"] for x in ans if x["human_majority_supports_reference"]}
        out["models_against_human_judgement"] = {
            m: {"correct_on_items_people_support": [sum(1 for t in supported if runs[(m, False)]["preds"][t]["correct"]), len(supported)],
                "correct_on_items_people_doubt": [sum(1 for t in doubtful if runs[(m, False)]["preds"][t]["correct"]), len(doubtful)]} for m in A.RUNS}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("responses", nargs="*")
    ap.add_argument("--key", default="experiments/phase5_validation/human_review/key/answer_key.json")
    ap.add_argument("--out", default="experiments/phase5_validation/human_review/human_review_scores.json")
    args = ap.parse_args()
    if not args.responses:
        print("No response files given. The blinded human review has not been run; there is nothing to score.")
        raise SystemExit(0)
    result = score(args.responses, ROOT / args.key)
    (ROOT / args.out).write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("reviewers", "rejected_files", "per_reviewer", "between_reviewers", "summary")}, indent=1))
