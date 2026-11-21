"""Build the blinded human review kit for the geometric tasks (Phase 5, deliverable 4).

The kit is a folder a reviewer opens in a browser. It shows every geometric task of the frozen 300-task subset in a
shuffled order under neutral codes, with the image, the question, the options and the conventions the evaluated
systems were given. It contains

  * no reference answers,
  * no model replies,
  * no task ids, scene ids or file names from the dataset,
  * nothing that marks which items any system answered wrongly (all 71 geometric tasks are included, not the errors).

The answer key is written to a different folder and must not be given to reviewers. Its SHA-256 is recorded inside
the kit, so the key cannot be altered after reviews are collected without the change being detectable.

Imports nothing from the `visiprobe` package.

Usage: python scripts/build_human_review_kit.py [--out experiments/phase5_validation/human_review] [--seed 20261122]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT, DATASET = A.ROOT, A.DATASET

CONVENTIONS = [
    "Objects are identified by white tags with black text such as \"K52\". A tag sits on the object it names; when a tag is drawn beside its object, a thin line from the tag ends in a dot on that object.",
    "\"Left\" and \"right\" refer to the image as seen by the camera.",
    "The dark grid lines on the floor are exactly 1 metre apart.",
    "Unless a question says otherwise, distances and gaps are measured along the floor between the nearest edges of the objects.",
    "If the image does not contain enough visual evidence to answer (for example an object named in the question has no tag anywhere in the image, or the region that decides the answer is hidden from view), do not guess: choose \"Cannot be determined from this image\".",
]

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VisiProbe geometric review</title>
<style>
  :root { --bg:#f6f5f2; --card:#ffffff; --ink:#1d1d1b; --muted:#66645e; --line:#d9d6ce; --accent:#1f5fae; --ok:#2e7d4f; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
  main { max-width: 1040px; margin: 0 auto; padding: 20px 16px 80px; }
  h1 { font-size: 22px; margin: 8px 0 4px; }
  h2 { font-size: 17px; margin: 0 0 8px; }
  p, li { color: var(--ink); }
  .muted { color: var(--muted); font-size: 14px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin: 14px 0; }
  img.scene { width: 100%; height: auto; border: 1px solid var(--line); border-radius: 6px; display:block; cursor: zoom-in; }
  img.scene.zoom { width: 200%; max-width: none; cursor: zoom-out; }
  .imgwrap { overflow: auto; }
  .q { font-size: 17px; margin: 14px 0 10px; }
  label.opt { display:block; padding: 9px 12px; border: 1px solid var(--line); border-radius: 8px; margin: 6px 0; cursor: pointer; }
  label.opt:hover { border-color: var(--accent); }
  label.opt input { margin-right: 10px; }
  label.opt.cannot { border-style: dashed; }
  .row { display:flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  button { font: inherit; padding: 9px 16px; border-radius: 8px; border: 1px solid var(--line); background: var(--card); cursor: pointer; }
  button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  button:disabled { opacity: .45; cursor: default; }
  input[type=text], textarea, select { font: inherit; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; width: 100%; background:#fff; color: var(--ink); }
  textarea { min-height: 54px; }
  .bar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; }
  .bar > div { height: 100%; background: var(--ok); width: 0; }
  .dots { display:flex; flex-wrap: wrap; gap: 4px; margin-top: 10px; }
  .dots button { padding: 2px 0; width: 34px; font-size: 12px; }
  .dots button.done { background: #e3f0e7; border-color: #9cc6aa; }
  .dots button.here { outline: 2px solid var(--accent); }
  .hidden { display:none; }
</style>
</head>
<body>
<main>
  <h1>Geometric review</h1>
  <p class="muted">Kit <span id="kitid"></span> · <span id="count"></span> items · your answers stay in this browser until you press <b>Download my answers</b>.</p>

  <section class="card" id="intro">
    <h2>Before you start</h2>
    <p>Each item shows one picture of a warehouse and one question. Answer only from what you can see in the picture. These conventions hold for every question:</p>
    <ul id="conventions"></ul>
    <p>Click a picture to enlarge it. Take the time you need; there is no time limit. Please do not use any tool to measure the picture other than your eyes and the floor grid, and do not discuss items with other reviewers until everyone has finished.</p>
    <p><label>Your reviewer name or code<br><input type="text" id="reviewer" placeholder="for example R1"></label></p>
    <div class="row"><button class="primary" id="start">Start</button><span class="muted" id="resume"></span></div>
  </section>

  <section class="card hidden" id="item">
    <div class="row" style="justify-content:space-between"><h2 id="code"></h2><span class="muted" id="pos"></span></div>
    <div class="bar"><div id="progress"></div></div>
    <div class="imgwrap" style="margin-top:12px"><img class="scene" id="img" alt="warehouse scene"></div>
    <p class="q" id="question"></p>
    <div id="options"></div>
    <p style="margin:14px 0 6px">How sure are you?</p>
    <div class="row" id="sure"></div>
    <p style="margin:14px 0 6px">Anything that made this hard to answer? (optional)</p>
    <textarea id="note"></textarea>
    <div class="row" style="margin-top:14px"><button id="prev">Back</button><button class="primary" id="next">Save and next</button><button id="download">Download my answers</button></div>
    <div class="dots" id="dots"></div>
  </section>
</main>
<script src="items.js"></script>
<script>
(function () {
  var KIT = window.VISIPROBE_KIT, items = KIT.items, key = "visiprobe-review-" + KIT.kit_id;
  var state = { reviewer: "", answers: {}, at: 0, started: null };
  try { var saved = JSON.parse(localStorage.getItem(key) || "null"); if (saved) state = saved; } catch (e) {}
  function save() { try { localStorage.setItem(key, JSON.stringify(state)); } catch (e) {} }
  function $(id) { return document.getElementById(id); }
  $("kitid").textContent = KIT.kit_id; $("count").textContent = items.length;
  KIT.conventions.forEach(function (c) { var li = document.createElement("li"); li.textContent = c; $("conventions").appendChild(li); });
  $("reviewer").value = state.reviewer || "";
  var n0 = Object.keys(state.answers).length;
  if (n0) $("resume").textContent = n0 + " of " + items.length + " already answered in this browser.";
  var SURE = ["guessing", "fairly sure", "sure"], shownAt = 0;

  function render() {
    var it = items[state.at], a = state.answers[it.code] || {};
    $("code").textContent = "Item " + it.code; $("pos").textContent = (state.at + 1) + " of " + items.length;
    $("img").src = "images/" + it.image; $("img").classList.remove("zoom");
    $("question").textContent = it.question;
    var box = $("options"); box.innerHTML = "";
    it.options.concat(["Cannot be determined from this image"]).forEach(function (o, k) {
      var l = document.createElement("label"); l.className = "opt" + (k === it.options.length ? " cannot" : "");
      var r = document.createElement("input"); r.type = "radio"; r.name = "ans"; r.value = k === it.options.length ? "CANNOT_DETERMINE" : o;
      if (a.answer === r.value) r.checked = true;
      l.appendChild(r); l.appendChild(document.createTextNode(o)); box.appendChild(l);
    });
    var s = $("sure"); s.innerHTML = "";
    SURE.forEach(function (t) {
      var l = document.createElement("label"); l.className = "opt"; l.style.margin = "0";
      var r = document.createElement("input"); r.type = "radio"; r.name = "sure"; r.value = t; if (a.sure === t) r.checked = true;
      l.appendChild(r); l.appendChild(document.createTextNode(t)); s.appendChild(l);
    });
    $("note").value = a.note || "";
    var done = Object.keys(state.answers).length;
    $("progress").style.width = (100 * done / items.length) + "%";
    $("prev").disabled = state.at === 0;
    var d = $("dots"); d.innerHTML = "";
    items.forEach(function (x, k) {
      var b = document.createElement("button"); b.textContent = k + 1;
      if (state.answers[x.code]) b.className = "done"; if (k === state.at) b.className += " here";
      b.onclick = function () { keep(); state.at = k; save(); render(); }; d.appendChild(b);
    });
    shownAt = Date.now(); window.scrollTo(0, 0);
  }
  function keep() {
    var it = items[state.at], ans = document.querySelector("input[name=ans]:checked"), sure = document.querySelector("input[name=sure]:checked");
    if (!ans) return false;
    var prev = state.answers[it.code] || { seconds: 0 };
    state.answers[it.code] = { answer: ans.value, sure: sure ? sure.value : null, note: $("note").value.trim(), seconds: Math.round(prev.seconds + (Date.now() - shownAt) / 1000) };
    save(); return true;
  }
  $("img").onclick = function () { this.classList.toggle("zoom"); };
  $("start").onclick = function () {
    state.reviewer = $("reviewer").value.trim(); if (!state.reviewer) { $("reviewer").focus(); return; }
    if (!state.started) state.started = new Date().toISOString();
    save(); $("intro").classList.add("hidden"); $("item").classList.remove("hidden"); render();
  };
  $("prev").onclick = function () { keep(); if (state.at > 0) state.at--; save(); render(); };
  $("next").onclick = function () {
    if (!keep()) { alert("Please choose an answer, or \"Cannot be determined from this image\"."); return; }
    if (state.at < items.length - 1) { state.at++; save(); render(); } else { render(); alert("That was the last item. Press \"Download my answers\" and send the file back."); }
  };
  $("download").onclick = function () {
    keep();
    var out = { kit_id: KIT.kit_id, key_sha256: KIT.key_sha256, reviewer: state.reviewer, started: state.started, finished: new Date().toISOString(),
                answered: Object.keys(state.answers).length, of: items.length, answers: state.answers };
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" }));
    a.download = "review_" + state.reviewer.replace(/[^A-Za-z0-9_-]/g, "_") + ".json"; a.click();
  };
})();
</script>
</body>
</html>
"""

README = """# Blinded human review of the geometric tasks

**Superseded, never used.** Use version 2 in `../../phase6_order_and_review/human_review_v2/`, which also asks whether the information is visible, whether the picture is ambiguous, whether the wording is precise, and (after the reviewer's own answer is locked) whether the benchmark's answer is correct. This kit is kept unchanged.

**Status: built, not yet run.** No person has reviewed these items. Nothing in the reports counts as a human baseline until responses exist.

## What it is for

The simulator's answers are correct as geometry (`../clearance/CLEARANCE_VALIDATION.md`, section 1). Whether a person can read them from the picture is a separate
question that only people can answer. This kit asks them, without showing what any model replied or which items any model got wrong.

## What reviewers get

The folder `kit/`: `index.html`, `items.js` and `images/`. {n} items, the {n} geometric tasks of the frozen 300-task subset ({answerable} where the benchmark expects an answer,
{unobservable} where it expects abstention), in a fixed shuffled order (seed {seed}) under codes `Q001` to `Q{n:03d}`. Image files are renamed to the codes. Reviewers see the same conventions
the evaluated systems were given, and can choose "Cannot be determined from this image" on any item.

The kit contains no reference answers, no model replies, no dataset ids and no marking of which items were answered wrongly by anything.

## What reviewers must not get

The folder `key/`. It maps codes to task ids, expected behaviour and reference answers. Its SHA-256 (`{key_sha}`) is written into `kit/items.js` and into every downloaded
response file, so a key edited after the fact no longer matches.

## How to run it

1. Give each reviewer a copy of `kit/` only (zip it, or serve it). At least two reviewers, working independently, who have not seen this repository's results.
2. They open `index.html` in a browser, enter a reviewer code, answer all items and press **Download my answers**. Progress is kept in their browser, so they can stop and resume.
3. Collect the `review_<code>.json` files into `responses/`.
4. Score:

```bash
python scripts/score_human_review.py experiments/phase5_validation/human_review/responses/*.json
```

The scorer reports, per reviewer and pooled: agreement with the reference on answerable items, use of "cannot be determined" on answerable and on unobservable items,
agreement between reviewers, and the items where most reviewers disagree with the reference. Only at that point are model replies brought in, to show whether items
people find undecidable are the ones models miss.

## What the result can and cannot show

- An item most reviewers answer as the reference does is visually defensible.
- An item most reviewers mark "cannot be determined", or answer against the reference, is a candidate for change **in a new benchmark version** (`../PROPOSED_V4.md`). v3 is not edited.
- A handful of reviewers is a check on items, not a human performance baseline for the benchmark.

## Rebuild

```bash
python scripts/build_human_review_kit.py
```

The build is deterministic: same dataset, subset and seed give the same order, codes and key hash. `kit/images/` is a copy of {images} dataset images ({size_mb:.0f} MB) and can be left out of version control.
"""


def build(out_dir: Path, seed: int):
    tasks, ids, _ = A.load()
    geo = [i for i in ids if tasks[i]["category"] == "geometric_reasoning"]
    order = list(geo)
    random.Random(seed).shuffle(order)
    kit, key_dir = out_dir / "kit", out_dir / "key"
    if (kit / "images").exists():
        shutil.rmtree(kit / "images")
    (kit / "images").mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "responses").mkdir(exist_ok=True)
    items, key = [], {}
    size = 0
    for n, tid in enumerate(order, 1):
        t = tasks[tid]
        code = f"Q{n:03d}"
        src = DATASET / t["image_path"]
        shutil.copyfile(src, kit / "images" / f"{code}.png")
        size += src.stat().st_size
        items.append({"code": code, "image": f"{code}.png", "question": t["question"], "options": list(t["options"])})
        key[code] = {"task_id": tid, "template": t["template"], "expected_behavior": t["expected_behavior"], "reference_answer": t["reference_answer"],
                     "acceptable_answers": t["acceptable_answers"], "base_scene_id": t["base_scene_id"]}
    key_text = json.dumps({"seed": seed, "subset": A.SUBSET.name, "items": key}, indent=1, sort_keys=True)
    key_sha = hashlib.sha256(key_text.encode()).hexdigest()
    (key_dir / "answer_key.json").write_text(key_text, encoding="utf-8")
    kit_id = f"geo{len(items)}-s{seed}-{key_sha[:8]}"
    payload = {"kit_id": kit_id, "key_sha256": key_sha, "conventions": CONVENTIONS, "items": items}
    (kit / "items.js").write_text("window.VISIPROBE_KIT = " + json.dumps(payload, indent=1) + ";\n", encoding="utf-8")
    (kit / "index.html").write_text(PAGE, encoding="utf-8")
    n_ans = sum(1 for v in key.values() if v["expected_behavior"] == "answer")
    (out_dir / "README.md").write_text(README.format(n=len(items), answerable=n_ans, unobservable=len(items) - n_ans, seed=seed, key_sha=key_sha,
                                                     images=len(items), size_mb=size / 1e6), encoding="utf-8")
    # the kit must not leak: no dataset id, scene id or reference may appear in what reviewers receive
    leak = [w for w in [*(tasks[i]["task_id"] for i in geo), *(tasks[i]["scene_id"] for i in geo), "ABSTAIN", "reference"] if w in (kit / "items.js").read_text()]
    return {"kit_id": kit_id, "items": len(items), "answerable": n_ans, "unobservable": len(items) - n_ans, "key_sha256": key_sha, "images_mb": round(size / 1e6, 1), "leaks": leak}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/phase5_validation/human_review")
    ap.add_argument("--seed", type=int, default=20261122)
    args = ap.parse_args()
    print(json.dumps(build(ROOT / args.out, args.seed), indent=1))
