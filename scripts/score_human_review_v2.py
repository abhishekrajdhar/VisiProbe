"""Score the blinded human review, version 2 (Phase 6). Reads reviewer files; never edits the dataset or a result.

Usage: python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/*.json
       [--key .../key/answer_key.json] [--out .../results]

Without response files it writes nothing and says so: there are no human results until people have reviewed the items.
Everything reported is fixed in `experiments/phase6_order_and_review/human_review_v2/README.md`, written before any
response existed. Model replies and the Phase 5 inspection are joined only after the human results are computed.
Imports nothing from the `visiprobe` package.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402
import build_human_review_kit_v2 as K  # noqa: E402

ROOT = A.ROOT
BASE = ROOT / K.OUT
CANNOT = "CANNOT_DETERMINE"
FIELDS = {  # field -> (label, getter from one item's answer record)
    "visible": ("A1 information visible", lambda a: (a.get("a") or {}).get("visible")),
    "answer": ("A2 own answer", lambda a: (a.get("a") or {}).get("answer")),
    "ambiguous": ("A3 picture ambiguous", lambda a: (a.get("a") or {}).get("ambiguous")),
    "wording_precise": ("A4 wording precise", lambda a: (a.get("a") or {}).get("wording_precise")),
    "reference_judgement": ("B5 reference correct", lambda a: (a.get("b") or {}).get("reference_judgement")),
}
N_BOOT = 2000


# ------------------------------------------------------------------------------------------------ agreement
def pairwise_agreement(table):
    """table: list of per-item lists of ratings (None = missing). Mean share of agreeing rater pairs per item."""
    vals = []
    for r in table:
        r = [x for x in r if x is not None]
        if len(r) >= 2:
            pairs = list(combinations(r, 2))
            vals.append(sum(a == b for a, b in pairs) / len(pairs))
    return float(np.mean(vals)) if vals else None


def cohen_kappa(table):
    """Exactly two raters; items both rated."""
    pairs = [(r[0], r[1]) for r in table if len(r) == 2 and r[0] is not None and r[1] is not None]
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)


def fleiss_kappa(table):
    """Items rated by every rater."""
    rows = [[x for x in r] for r in table if r and all(x is not None for x in r)]
    if not rows:
        return None
    m = len(rows[0])
    if m < 2 or any(len(r) != m for r in rows):
        return None
    cats = sorted({x for r in rows for x in r})
    counts = [Counter(r) for r in rows]
    p_j = {c: sum(ct[c] for ct in counts) / (len(rows) * m) for c in cats}
    p_i = [(sum(v * v for v in ct.values()) - m) / (m * (m - 1)) for ct in counts]
    p_bar, p_e = float(np.mean(p_i)), sum(v * v for v in p_j.values())
    return None if p_e == 1 else (p_bar - p_e) / (1 - p_e)


def gwet_ac1(table, q=None):
    """Gwet's AC1 for several raters (items with at least two ratings); q = number of categories."""
    rows = [[x for x in r if x is not None] for r in table]
    rows = [r for r in rows if len(r) >= 2]
    if not rows:
        return None
    cats = sorted({x for r in rows for x in r})
    q = q or len(cats)
    if q < 2:
        return 1.0
    pa = float(np.mean([(sum(v * (v - 1) for v in Counter(r).values())) / (len(r) * (len(r) - 1)) for r in rows]))
    pi = {c: float(np.mean([Counter(r)[c] / len(r) for r in rows])) for c in cats}
    pe = sum(p * (1 - p) for p in pi.values()) / (q - 1)
    return None if pe == 1 else (pa - pe) / (1 - pe)


def krippendorff_alpha_nominal(table):
    """Nominal Krippendorff's alpha from the coincidence matrix; items with fewer than two ratings are ignored."""
    o = defaultdict(float)
    for r in table:
        r = [x for x in r if x is not None]
        m = len(r)
        if m < 2:
            continue
        for i, a in enumerate(r):
            for j, b in enumerate(r):
                if i != j:
                    o[(a, b)] += 1 / (m - 1)
    if not o:
        return None
    cats = sorted({a for a, _ in o} | {b for _, b in o})
    n_c = {c: sum(v for (a, _), v in o.items() if a == c) for c in cats}
    n = sum(n_c.values())
    d_o = sum(v for (a, b), v in o.items() if a != b) / n
    d_e = sum(n_c[a] * n_c[b] for a in cats for b in cats if a != b) / (n * (n - 1))
    return None if d_e == 0 else 1 - d_o / d_e


def with_interval(stat, table, rng, **kw):
    """Point value and a 95% item-bootstrap interval (2,000 draws); None where undefined."""
    point = stat(table, **kw)
    if point is None or len(table) < 2:
        return {"value": point, "ci95": None}
    vals = []
    for _ in range(N_BOOT):
        draw = [table[i] for i in rng.integers(0, len(table), size=len(table))]
        v = stat(draw, **kw)
        if v is not None:
            vals.append(v)
    return {"value": point, "ci95": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if len(vals) > 50 else None}


# ------------------------------------------------------------------------------------------------ validation
def load_responses(paths, key, kit):
    codes = [it["code"] for it in kit["items"]]
    out, problems = [], []
    seen = set()
    for p in paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        who = d.get("reviewer") or Path(p).stem
        issues = []
        if d.get("kit_version") != 2 or d.get("kit_id") != kit["kit_id"]:
            issues.append(f"kit id {d.get('kit_id')} is not {kit['kit_id']}")
        if d.get("key_sha256") != kit["key_sha256"]:
            issues.append("key hash does not match the kit")
        if who in seen:
            issues.append("reviewer code used twice")
        seen.add(who)
        if d.get("order") != K.reviewer_order(codes, who, kit["salt"]):
            issues.append("item order is not the one drawn for this reviewer code")
        ans = d.get("answers") or {}
        complete = [c for c in codes if (ans.get(c) or {}).get("locked_at") and ((ans.get(c) or {}).get("b") or {}).get("reference_judgement")]
        unlocked_b = [c for c in codes if ((ans.get(c) or {}).get("b") or {}).get("reference_judgement") and not (ans.get(c) or {}).get("locked_at")]
        late = [c for c in complete if ans[c]["b"].get("answered_at") and ans[c]["b"]["answered_at"] < ans[c]["locked_at"]]
        if unlocked_b or late:
            issues.append(f"part B answered before part A was locked on {len(unlocked_b) + len(late)} item(s)")
        out.append({"reviewer": who, "file": Path(p).name, "answers": {c: ans[c] for c in complete}, "complete_items": len(complete),
                    "missing_items": [c for c in codes if c not in complete], "issues": issues})
        if issues:
            problems.append({"reviewer": who, "issues": issues})
    return out, problems


# ------------------------------------------------------------------------------------------------ scoring
def own_outcome(answer, item):
    if item["expected_behavior"] == "abstain":
        return "cannot" if answer == CANNOT else "answers"
    if answer == CANNOT:
        return "cannot"
    return "agrees" if str(answer).strip().lower() in {str(a).strip().lower() for a in item["acceptable_answers"]} else "other_option"


def item_verdict(recs, item):
    """The pre-specified rule of the README. recs: the reviewers' answer records for this item."""
    n = len(recs)
    if n == 0:
        return "not reviewed"
    maj = lambda f: sum(1 for r in recs if f(r)) > n / 2  # noqa: E731
    own = [own_outcome(r["a"]["answer"], item) for r in recs]
    flagged = maj(lambda r: r["a"].get("ambiguous") == "yes" or r["a"].get("wording_precise") == "no")
    if item["expected_behavior"] == "answer":
        if maj(lambda r: r["b"]["reference_judgement"] == "incorrect") or sum(o == "other_option" for o in own) > n / 2:
            return "reference doubtful"
        if sum(o == "cannot" for o in own) > n / 2 or maj(lambda r: r["a"].get("visible") == "no"):
            return "not decidable from the picture"
        if sum(o == "agrees" for o in own) > n / 2 and maj(lambda r: r["b"]["reference_judgement"] == "correct"):
            return "supported, but flagged ambiguous or imprecise" if flagged else "supported"
    else:
        if maj(lambda r: r["b"]["reference_judgement"] == "incorrect") or sum(o == "answers" for o in own) > n / 2:
            return "reference doubtful"
        if sum(o == "cannot" for o in own) > n / 2 and maj(lambda r: r["b"]["reference_judgement"] == "correct"):
            return "supported, but flagged ambiguous or imprecise" if flagged else "supported"
    return "ambiguous" if flagged else "split"


def model_outcomes(key):
    """Unblinded, after the human results: was each evaluated system's reply correct on each item?"""
    tasks, ids, runs = A.load()
    out = {}
    for code, it in key["items"].items():
        tid = it["task_id"]
        row = {}
        for (label, blind), r in runs.items():
            if blind or tid not in r["raw"]:
                continue
            s = A.lenient_score(r["raw"][tid].get("response_text") or "", tasks[tid])
            row[label] = "abstained" if s["abstain"] else ("correct" if s["correct"] else "wrong")
        out[code] = row
    return out


def phase5_labels(key):
    insp = json.loads((ROOT / "experiments/phase5_validation/clearance/visual_inspection.json").read_text())["items"]
    clear = {x["task_id"]: x for x in json.loads((ROOT / "experiments/phase5_validation/clearance/clearance_validation.json").read_text())["items"]}
    return {code: {"phase5_inspection_verdict": (insp.get(it["task_id"]) or {}).get("verdict"), "phase5_tier": (clear.get(it["task_id"]) or {}).get("tier")}
            for code, it in key["items"].items()}


def score(paths, key_path, seed=20261203, with_unblinding=True):
    key_text = Path(key_path).read_text(encoding="utf-8")
    key = json.loads(key_text)
    kit = json.loads((Path(key_path).parent.parent / "kit" / "items.js").read_text().replace("window.VISIPROBE_KIT = ", "").rstrip().rstrip(";"))
    if hashlib.sha256(key_text.encode()).hexdigest() != kit["key_sha256"]:
        raise SystemExit("the answer key does not match the hash recorded in the kit: it was changed after the kit was built")
    reviewers, problems = load_responses(paths, key, kit)
    usable = [r for r in reviewers if not r["issues"]]
    codes = [it["code"] for it in kit["items"]]
    rng = np.random.default_rng(seed)
    res = {"kit_id": kit["kit_id"], "key_sha256": kit["key_sha256"], "reviewer_files": len(reviewers), "usable_reviewers": len(usable),
           "excluded_reviewers": problems, "per_reviewer": {}, "agreement": {}, "items": {}, "disagreements": []}
    for r in usable:
        own = Counter(own_outcome(a["a"]["answer"], key["items"][c]) + ("" if key["items"][c]["expected_behavior"] == "answer" else " (unobservable)") for c, a in r["answers"].items())
        res["per_reviewer"][r["reviewer"]] = {
            "items_complete": r["complete_items"], "items_missing": len(r["missing_items"]),
            "own_answer_outcomes": dict(own),
            **{f: dict(Counter(get(a) for a in r["answers"].values())) for f, (_, get) in FIELDS.items() if f != "answer"},
            "median_seconds_per_item": float(np.median([a.get("seconds") or 0 for a in r["answers"].values()])) if r["answers"] else None}
    if len(usable) >= 2:
        for f, (label, get) in FIELDS.items():
            table = [[get(r["answers"][c]) if c in r["answers"] else None for r in usable] for c in codes]
            q = None if f == "answer" else {"visible": 3, "ambiguous": 2, "wording_precise": 2, "reference_judgement": 3}[f]
            entry = {"label": label, "items_with_two_or_more_ratings": sum(1 for t in table if sum(x is not None for x in t) >= 2),
                     "percent_agreement": with_interval(pairwise_agreement, table, rng),
                     "krippendorff_alpha_nominal": with_interval(krippendorff_alpha_nominal, table, rng),
                     "gwet_ac1": with_interval(gwet_ac1, table, rng, q=q)}
            entry["cohen_kappa" if len(usable) == 2 else "fleiss_kappa"] = with_interval(cohen_kappa if len(usable) == 2 else fleiss_kappa, table, rng)
            res["agreement"][f] = entry
    for c in codes:
        recs = [r["answers"][c] for r in usable if c in r["answers"]]
        item = key["items"][c]
        v = item_verdict(recs, item)
        res["items"][c] = {"verdict": v, "reviews": len(recs), **{f: dict(Counter(get(a) for a in recs)) for f, (_, get) in FIELDS.items()}}
        diff = [f for f, (_, get) in FIELDS.items() if len({get(a) for a in recs}) > 1]
        if len(recs) >= 2 and diff:
            res["disagreements"].append({"code": c, "fields": diff})
    res["verdicts"] = dict(Counter(v["verdict"] for v in res["items"].values()))
    if with_unblinding and usable:
        models, p5 = model_outcomes(key), phase5_labels(key)
        res["unblinded"] = {"note": "joined after the human results were computed; post hoc", "items": {}}
        cross = defaultdict(Counter)
        for c in codes:
            u = {"task_id": key["items"][c]["task_id"], "template": key["items"][c]["template"], "expected_behavior": key["items"][c]["expected_behavior"],
                 "human_verdict": res["items"][c]["verdict"], "models": models[c], **p5[c]}
            res["unblinded"]["items"][c] = u
            for label, o in models[c].items():
                cross[f"{label}: {o}"][u["human_verdict"]] += 1
            if u["phase5_inspection_verdict"]:
                cross[f"phase5 inspection: {u['phase5_inspection_verdict']}"][u["human_verdict"]] += 1
            if u["phase5_tier"]:
                cross[f"phase5 tier: {u['phase5_tier']}"][u["human_verdict"]] += 1
        res["unblinded"]["human_verdict_by_group"] = {k: dict(v) for k, v in sorted(cross.items())}
    return res


def write_markdown(res, path):
    L = []
    add = L.append
    add("# Blinded human review, version 2: results\n")
    add(f"_Kit `{res['kit_id']}`. {res['usable_reviewers']} usable reviewer file(s) of {res['reviewer_files']}. Computed by "
        "`scripts/score_human_review_v2.py` from the reviewers' files; nothing here is written by hand._\n")
    if res["excluded_reviewers"]:
        add("**Excluded files:** " + "; ".join(f"{p['reviewer']}: {', '.join(p['issues'])}" for p in res["excluded_reviewers"]) + "\n")
    add("## Per reviewer\n")
    add("| Reviewer | Items complete | Own answer (answerable items) | Own answer (unobservable items) | B5: reference correct / incorrect / cannot tell | Median s per item |\n|---|---:|---|---|---|---:|")
    for who, r in res["per_reviewer"].items():
        o = r["own_answer_outcomes"]
        b = r["reference_judgement"]
        add(f"| {who} | {r['items_complete']} | agrees {o.get('agrees', 0)}, other option {o.get('other_option', 0)}, cannot {o.get('cannot', 0)} | "
            f"cannot {o.get('cannot (unobservable)', 0)}, answers {o.get('answers (unobservable)', 0)} | {b.get('correct', 0)} / {b.get('incorrect', 0)} / {b.get('cannot_tell', 0)} | {r['median_seconds_per_item']:.0f} |")
    if res["agreement"]:
        add("\n## Agreement between reviewers\n")
        add("| Question | Items | Percent agreement | Kappa | Gwet's AC1 | Krippendorff's alpha |\n|---|---:|---|---|---|---|")
        fmt = lambda e: ("n/a" if e["value"] is None else f"{e['value']:.2f}" + (f" [{e['ci95'][0]:.2f}, {e['ci95'][1]:.2f}]" if e["ci95"] else ""))  # noqa: E731
        for f, e in res["agreement"].items():
            k = e.get("cohen_kappa") or e.get("fleiss_kappa")
            add(f"| {e['label']} | {e['items_with_two_or_more_ratings']} | {fmt(e['percent_agreement'])} | {fmt(k)} | {fmt(e['gwet_ac1'])} | {fmt(e['krippendorff_alpha_nominal'])} |")
        add("\nKappa is Cohen's for two reviewers and Fleiss' for more. Intervals: 2,000 item-bootstrap draws.\n")
    add("## Item verdicts (rule fixed in the README before any response)\n")
    add("| Verdict | Items |\n|---|---:|")
    for v, n in sorted(res["verdicts"].items(), key=lambda kv: -kv[1]):
        add(f"| {v} | {n} |")
    if res["disagreements"]:
        add(f"\n{len(res['disagreements'])} items with a disagreement on at least one question: "
            + ", ".join(f"{d['code']} ({', '.join(d['fields'])})" for d in res["disagreements"]) + ".\n")
    u = res.get("unblinded")
    if u:
        add("## After unblinding (post hoc)\n")
        add("Human item verdicts against how each evaluated system answered the item, and against the Phase 5 unblinded inspection by an AI model:\n")
        add("| Group | " + " | ".join(sorted(res["verdicts"])) + " |\n|---|" + "---:|" * len(res["verdicts"]))
        for g, c in u["human_verdict_by_group"].items():
            add(f"| {g} | " + " | ".join(str(c.get(v, 0)) for v in sorted(res["verdicts"])) + " |")
        add("\n| Code | Task | Template | Human verdict | Phase 5 inspection | Phase 5 tier | Systems wrong |\n|---|---|---|---|---|---|---|")
        for code, x in u["items"].items():
            if x["human_verdict"] not in ("supported",) or x["phase5_inspection_verdict"] or any(v == "wrong" for v in x["models"].values()):
                add(f"| {code} | {x['task_id']} | {x['template']} | {x['human_verdict']} | {x['phase5_inspection_verdict'] or ''} | {x['phase5_tier'] or ''} | "
                    + ", ".join(k for k, v in x["models"].items() if v == "wrong") + " |")
    add("\n_Two or three people are a check on items, not a human baseline. An item judged doubtful or not decidable is a candidate "
        "for a new benchmark version; v3 is not edited and no v3 result changes._")
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("responses", nargs="*")
    ap.add_argument("--key", default=str(BASE / "key" / "answer_key.json"))
    ap.add_argument("--out", default=str(BASE / "results"))
    args = ap.parse_args(argv)
    paths = [p for p in args.responses if Path(p).is_file()]
    if not paths:
        print("No reviewer files given: the blinded human review has not been run, and there are no human results.")
        return 0
    res = score(paths, args.key)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "human_review_scores.json").write_text(json.dumps(res, indent=1, default=float) + "\n", encoding="utf-8")
    write_markdown(res, out / "HUMAN_REVIEW_RESULTS.md")
    print(f"wrote {out / 'HUMAN_REVIEW_RESULTS.md'} ({res['usable_reviewers']} usable reviewer files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
