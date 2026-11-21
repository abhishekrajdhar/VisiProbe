"""Phase 6: the blinded human review package v2 and its scorer, tested with synthetic reviewer files.

The synthetic files exist only inside each test's temporary folder. They are not human results and are never written
to the repository."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_human_review_kit_v2 as K  # noqa: E402
import score_human_review_v2 as S  # noqa: E402

BASE = ROOT / K.OUT
needs_kit = pytest.mark.skipif(not (BASE / "kit" / "items.js").exists() or not (ROOT / "dataset_v3/questions/tasks.jsonl").exists(),
                               reason="v2 kit or v3 dataset not present")


def test_agreement_statistics_on_a_worked_example():
    table = [["a", "a"], ["a", "b"], ["b", "b"], ["b", "b"]]
    assert S.pairwise_agreement(table) == 0.75
    assert S.cohen_kappa(table) == pytest.approx(0.5)
    assert S.fleiss_kappa(table) == pytest.approx((0.75 - 34 / 64) / (1 - 34 / 64))
    assert S.krippendorff_alpha_nominal(table) == pytest.approx(1 - 0.25 / (30 / 56))
    assert S.gwet_ac1(table, q=2) == pytest.approx((0.75 - 0.46875) / (1 - 0.46875))
    same = [["x", "x"], ["y", "y"], ["x", "x"]]
    assert S.cohen_kappa(same) == pytest.approx(1.0) and S.krippendorff_alpha_nominal(same) == pytest.approx(1.0)
    assert S.krippendorff_alpha_nominal([["a", None], ["b", "b"], ["a", "a"]]) is not None       # missing ratings are allowed


def test_obfuscation_and_order_are_deterministic():
    salt, code = "abc", "G001"
    obj = {"expected": "answer", "answer": "between 0.5 m and 1 m"}
    assert K.reveal(K.obfuscate(obj, salt, code), salt, code) == obj
    assert K.obfuscate(obj, salt, code) != K.obfuscate(obj, salt, "G002")
    codes = [f"G{i:03d}" for i in range(1, 30)]
    assert K.reviewer_order(codes, "R1", salt) == K.reviewer_order(codes, "R1", salt) != K.reviewer_order(codes, "R2", salt)
    assert sorted(K.reviewer_order(codes, "R1", salt)) == codes


@needs_kit
def test_the_kit_holds_nothing_a_reviewer_must_not_see():
    text = (BASE / "kit" / "items.js").read_text().lower()
    kit = json.loads((BASE / "kit" / "items.js").read_text().replace("window.VISIPROBE_KIT = ", "").rstrip().rstrip(";"))
    assert all(set(it) == {"code", "image", "question", "options", "ref"} for it in kit["items"])
    for w in K.MODEL_WORDS + K.PHASE5_WORDS + ["task_0", "abstain", "reference"]:
        assert w not in text, w
    key = json.loads((BASE / "key" / "answer_key.json").read_text())
    assert len(key["items"]) == len(kit["items"]) == 71
    page = (BASE / "kit" / "index.html").read_text().lower()
    for w in K.MODEL_WORDS:
        assert w not in page, w


def _review(kit, key, who, answer_for, judge_for, lock_first=True):
    codes = [it["code"] for it in kit["items"]]
    answers = {}
    for c in codes:
        it = key["items"][c]
        answers[c] = {"a": {"visible": "yes", "answer": answer_for(c, it), "sure": "sure", "ambiguous": "no", "wording_precise": "yes", "note": ""},
                      "locked_at": "2026-12-01T10:00:00Z", "seconds": 40,
                      "b": {"reference_judgement": judge_for(c, it), "note": "", "answered_at": "2026-12-01T10:01:00Z" if lock_first else "2026-12-01T09:59:00Z"}}
    return {"kit_id": kit["kit_id"], "key_sha256": kit["key_sha256"], "kit_version": 2, "reviewer": who, "order": K.reviewer_order(codes, who, kit["salt"]),
            "answered": len(codes), "of": len(codes), "answers": answers}


def _ref(it):
    return "CANNOT_DETERMINE" if it["expected_behavior"] == "abstain" else it["reference_answer"]


@needs_kit
def test_scoring_synthetic_reviews_end_to_end(tmp_path):
    kit = json.loads((BASE / "kit" / "items.js").read_text().replace("window.VISIPROBE_KIT = ", "").rstrip().rstrip(";"))
    key = json.loads((BASE / "key" / "answer_key.json").read_text())
    first = sorted(key["items"])[:5]
    r1 = _review(kit, key, "SYN1", lambda c, it: _ref(it), lambda c, it: "correct")
    r2 = _review(kit, key, "SYN2", lambda c, it: ("CANNOT_DETERMINE" if c in first else _ref(it)), lambda c, it: ("cannot_tell" if c in first else "correct"))
    bad = _review(kit, key, "SYN3", lambda c, it: _ref(it), lambda c, it: "correct", lock_first=False)
    paths = []
    for d in (r1, r2, bad):
        p = tmp_path / f"review_v2_{d['reviewer']}.json"
        p.write_text(json.dumps(d))
        paths.append(str(p))
    res = S.score(paths, BASE / "key" / "answer_key.json", with_unblinding=False)
    assert res["usable_reviewers"] == 2 and [p["reviewer"] for p in res["excluded_reviewers"]] == ["SYN3"]
    ans_first = [c for c in first if key["items"][c]["expected_behavior"] == "answer"]
    a = res["agreement"]["answer"]
    # on unobservable items both synthetic reviewers answer "cannot be determined", so only answerable ones differ
    assert a["items_with_two_or_more_ratings"] == 71 and a["percent_agreement"]["value"] == pytest.approx((71 - len(ans_first)) / 71)
    assert "cohen_kappa" in a and a["cohen_kappa"]["value"] < 1
    assert res["agreement"]["reference_judgement"]["percent_agreement"]["value"] == pytest.approx(66 / 71)
    for c in first:
        assert res["items"][c]["verdict"] == "split", (c, res["items"][c])   # with two reviewers a majority means both
    assert res["verdicts"].get("supported", 0) == 71 - len(first)
    assert {d["code"] for d in res["disagreements"]} == set(first)
    S.write_markdown(res, tmp_path / "out.md")
    assert "Agreement between reviewers" in (tmp_path / "out.md").read_text()


@needs_kit
def test_a_majority_against_the_reference_marks_it_doubtful(tmp_path):
    kit = json.loads((BASE / "kit" / "items.js").read_text().replace("window.VISIPROBE_KIT = ", "").rstrip().rstrip(";"))
    key = json.loads((BASE / "key" / "answer_key.json").read_text())
    target = next(c for c, it in sorted(key["items"].items()) if it["expected_behavior"] == "answer")
    other = next(o for o in next(x for x in kit["items"] if x["code"] == target)["options"] if o != key["items"][target]["reference_answer"])
    paths = []
    for who in ("SYN1", "SYN2"):
        d = _review(kit, key, who, lambda c, it: other if c == target else _ref(it), lambda c, it: "incorrect" if c == target else "correct")
        p = tmp_path / f"{who}.json"
        p.write_text(json.dumps(d))
        paths.append(str(p))
    res = S.score(paths, BASE / "key" / "answer_key.json", with_unblinding=False)
    assert res["items"][target]["verdict"] == "reference doubtful"


def test_scorer_without_files_reports_that_nothing_was_run(capsys):
    assert S.main([]) == 0
    assert "has not been run" in capsys.readouterr().out
