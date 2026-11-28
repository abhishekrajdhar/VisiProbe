"""Build the blinded human review package, version 2 (Phase 6, deliverable 3).

What changed from version 1 (`experiments/phase5_validation/human_review/`, built and never used, kept as it is):
version 1 asked a reviewer for an answer only. Version 2 asks, for every item and in this order:

  stage A, before anything about the benchmark's answer is shown
    1. whether the information needed to answer can be seen in the picture (clearly / only by estimating / no);
    2. the reviewer's own answer (an option, or "cannot be determined from this image"), and how sure they are;
    3. whether the picture is ambiguous for this question;
    4. whether the question is worded precisely enough to have one correct answer;
  then the reviewer locks stage A (it cannot be changed afterwards) and
  stage B
    5. sees the benchmark's answer and says whether it is correct (correct / incorrect / cannot tell).

The items are the 71 geometric clearance tasks of the frozen 300-task subset: every item the reference model answered
wrongly is among them, together with every item it answered correctly and every item that expects abstention, so the
item set says nothing about which items anything got wrong. The kit contains no model names, no model answers, no
dataset or scene ids, and no mark of whether an item was judged ambiguous, borderline or indefensible in Phase 5.
Each reviewer sees the items in an order drawn from their reviewer code.

The benchmark's answer is in the kit only in obfuscated form (XOR with a keystream), so that it does not show when
the files are opened by accident. This is not encryption: a reviewer who wants to read it early can. The page records
when each item's stage A was locked and when its stage B was answered, and the scorer checks that every stage A was
locked first.

The sealed key (codes to task ids, references) goes to a separate folder; its SHA-256 is written into the kit and into
every response file. Imports nothing from the `visiprobe` package.

Usage: python scripts/build_human_review_kit_v2.py [--out experiments/phase6_order_and_review/human_review_v2] [--seed 20261202]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT, DATASET = A.ROOT, A.DATASET
OUT = "experiments/phase6_order_and_review/human_review_v2"
MODEL_WORDS = ["claude", "opus", "qwen", "gemma", "gemini", "gpt", "anthropic", "model answer", "prediction"]
PHASE5_WORDS = ["defensible", "borderline", "ambiguous", "not_defensible", "tier", "hard", "not_decidable"]

CONVENTIONS = [
    "Objects are identified by white tags with black text such as \"K52\". A tag sits on the object it names; when a tag is drawn beside its object, a thin line from the tag ends in a dot on that object.",
    "\"Left\" and \"right\" refer to the image as seen by the camera.",
    "The dark grid lines on the floor are exactly 1 metre apart.",
    "Unless a question says otherwise, distances and gaps are measured along the floor between the nearest edges of the objects.",
    "If the picture does not contain enough visual evidence to answer (for example an object named in the question has no tag anywhere in the picture, or the region that decides the answer is hidden from view), the right answer is \"Cannot be determined from this image\".",
]

CORE_JS = r"""// Shared by the review page and its tests. Obfuscation only: anyone can run this code.
(function (root) {
  function fnv1a(s) {                       // 32-bit FNV-1a over UTF-16 code units
    var h = 2166136261 >>> 0;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
    return h >>> 0;
  }
  function stream(seed, n) {                // xorshift32 keystream, n bytes
    var x = seed >>> 0 || 1, out = [];
    for (var i = 0; i < n; i++) { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; out.push(x & 255); }
    return out;
  }
  function reveal(b64, salt, code) {        // -> the JSON object stored for the item
    var bin = atob(b64), ks = stream(fnv1a(salt + ":" + code), bin.length), bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i) ^ ks[i];
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  function order(codes, reviewer, salt) {   // a reviewer's own item order (Fisher-Yates driven by the same keystream)
    var a = codes.slice(), ks = stream(fnv1a(salt + ":order:" + reviewer), 4 * a.length);
    for (var i = a.length - 1; i > 0; i--) {
      var r = ((ks[4 * i] << 24) | (ks[4 * i + 1] << 16) | (ks[4 * i + 2] << 8) | ks[4 * i + 3]) >>> 0, j = r % (i + 1), t = a[i];
      a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  var api = { fnv1a: fnv1a, stream: stream, reveal: reveal, order: order };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ReviewCore = api;
})(this);
"""


def fnv1a(s: str) -> int:
    h = 2166136261
    for ch in s.encode("utf-16-le").decode("utf-16-le"):
        for unit in ([ord(ch)] if ord(ch) < 0x10000 else [0xD800 + ((ord(ch) - 0x10000) >> 10), 0xDC00 + ((ord(ch) - 0x10000) & 0x3FF)]):
            h = ((h ^ unit) * 16777619) & 0xFFFFFFFF
    return h


def stream(seed: int, n: int):
    x, out = (seed & 0xFFFFFFFF) or 1, []
    for _ in range(n):
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        out.append(x & 255)
    return out


def obfuscate(obj, salt: str, code: str) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    ks = stream(fnv1a(f"{salt}:{code}"), len(raw))
    return base64.b64encode(bytes(b ^ k for b, k in zip(raw, ks))).decode("ascii")


def reveal(b64: str, salt: str, code: str):
    raw = base64.b64decode(b64)
    ks = stream(fnv1a(f"{salt}:{code}"), len(raw))
    return json.loads(bytes(b ^ k for b, k in zip(raw, ks)).decode("utf-8"))


def reviewer_order(codes, reviewer: str, salt: str):
    a = list(codes)
    ks = stream(fnv1a(f"{salt}:order:{reviewer}"), 4 * len(a))
    for i in range(len(a) - 1, 0, -1):
        r = (ks[4 * i] << 24) | (ks[4 * i + 1] << 16) | (ks[4 * i + 2] << 8) | ks[4 * i + 3]
        j = r % (i + 1)
        a[i], a[j] = a[j], a[i]
    return a


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Geometric review v2</title>
<style>
  :root { --bg:#f6f5f2; --card:#ffffff; --ink:#1d1d1b; --muted:#66645e; --line:#d9d6ce; --accent:#1f5fae; --ok:#2e7d4f; --lock:#efeae0; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
  main { max-width: 1040px; margin: 0 auto; padding: 20px 16px 80px; }
  h1 { font-size: 22px; margin: 8px 0 4px; } h2 { font-size: 17px; margin: 0 0 8px; } h3 { font-size: 15px; margin: 16px 0 6px; }
  .muted { color: var(--muted); font-size: 14px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin: 14px 0; }
  img.scene { width: 100%; height: auto; border: 1px solid var(--line); border-radius: 6px; display:block; cursor: zoom-in; }
  img.scene.zoom { width: 200%; max-width: none; cursor: zoom-out; }
  .imgwrap { overflow: auto; }
  .q { font-size: 17px; margin: 14px 0 6px; }
  label.opt { display:block; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; margin: 5px 0; cursor: pointer; }
  label.opt input { margin-right: 10px; }
  label.opt.cannot { border-style: dashed; }
  .inline label.opt { display:inline-block; margin-right: 6px; }
  .row { display:flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  button { font: inherit; padding: 9px 16px; border-radius: 8px; border: 1px solid var(--line); background: var(--card); cursor: pointer; }
  button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  button:disabled { opacity: .45; cursor: default; }
  input[type=text], textarea { font: inherit; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; width: 100%; background:#fff; color: var(--ink); }
  textarea { min-height: 46px; }
  fieldset { border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px 14px; margin: 14px 0 0; }
  fieldset.locked { background: var(--lock); }
  legend { font-weight: 600; padding: 0 6px; }
  .bar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; } .bar > div { height: 100%; background: var(--ok); width: 0; }
  .dots { display:flex; flex-wrap: wrap; gap: 4px; margin-top: 10px; }
  .dots button { padding: 2px 0; width: 34px; font-size: 12px; } .dots button.half { background: #fbf1d9; } .dots button.done { background: #e3f0e7; border-color: #9cc6aa; }
  .dots button.here { outline: 2px solid var(--accent); }
  .ref { font-size: 16px; padding: 10px 12px; border-left: 4px solid var(--accent); background: #f1f5fb; border-radius: 4px; }
  .hidden { display:none; }
</style>
</head>
<body>
<main>
  <h1>Geometric review</h1>
  <p class="muted">Kit <span id="kitid"></span> · <span id="count"></span> items · your answers stay in this browser until you press <b>Download my answers</b>.</p>

  <section class="card" id="intro">
    <h2>Before you start</h2>
    <p>Each item shows one picture of a warehouse and one question about the space between objects. Answer only from what you can see in the picture. These conventions hold for every question:</p>
    <ul id="conventions"></ul>
    <p>For every item you first give your own judgement (part A) and lock it. Only then is the answer the benchmark expects shown, and you say whether you think it is correct (part B). Part A cannot be changed after it is locked.</p>
    <p>Click a picture to enlarge it. There is no time limit. Use only your eyes and the floor grid: no rulers, screen measuring tools or image editors. Please do not read the files of this kit, do not look at any results of this project, and do not discuss items with anyone until every reviewer has finished.</p>
    <p><label>Your reviewer code (not your name)<br><input type="text" id="reviewer" placeholder="for example R1"></label></p>
    <div class="row"><button class="primary" id="start">Start</button><span class="muted" id="resume"></span></div>
  </section>

  <section class="card hidden" id="item">
    <div class="row" style="justify-content:space-between"><h2 id="code"></h2><span class="muted" id="pos"></span></div>
    <div class="bar"><div id="progress"></div></div>
    <div class="imgwrap" style="margin-top:12px"><img class="scene" id="img" alt="warehouse scene"></div>
    <p class="q" id="question"></p>

    <fieldset id="partA"><legend>Part A: your own judgement</legend>
      <h3>1. Can the information needed to answer be seen in the picture?</h3><div id="visible"></div>
      <h3>2. Your answer</h3><div id="options"></div>
      <h3>How sure are you of that answer?</h3><div class="inline" id="sure"></div>
      <h3>3. Is the picture ambiguous for this question, so that two careful people could reasonably read it differently?</h3><div class="inline" id="ambiguous"></div>
      <h3>4. Is the question worded precisely enough to have exactly one correct answer?</h3><div class="inline" id="wording"></div>
      <h3>Notes (optional): what made it hard, or what is unclear in the wording</h3><textarea id="noteA"></textarea>
      <div class="row" style="margin-top:12px"><button class="primary" id="lock">Lock part A and show the benchmark's answer</button></div>
    </fieldset>

    <fieldset id="partB" class="hidden"><legend>Part B: the benchmark's answer</legend>
      <p class="ref" id="refline"></p>
      <h3>5. Is the benchmark's answer correct?</h3><div class="inline" id="refok"></div>
      <h3>Notes (optional)</h3><textarea id="noteB"></textarea>
    </fieldset>

    <div class="row" style="margin-top:14px"><button id="prev">Back</button><button class="primary" id="next">Save and next</button><button id="download">Download my answers</button></div>
    <div class="dots" id="dots"></div>
  </section>
</main>
<script src="review_core.js"></script>
<script src="items.js"></script>
<script>
(function () {
  var KIT = window.VISIPROBE_KIT, byCode = {}, key = "visiprobe-review-v2-" + KIT.kit_id;
  KIT.items.forEach(function (it) { byCode[it.code] = it; });
  var state = { reviewer: "", order: null, answers: {}, at: 0, started: null };
  try { var saved = JSON.parse(localStorage.getItem(key) || "null"); if (saved) state = saved; } catch (e) {}
  function save() { try { localStorage.setItem(key, JSON.stringify(state)); } catch (e) {} }
  function $(id) { return document.getElementById(id); }
  $("kitid").textContent = KIT.kit_id; $("count").textContent = KIT.items.length;
  KIT.conventions.forEach(function (c) { var li = document.createElement("li"); li.textContent = c; $("conventions").appendChild(li); });
  $("reviewer").value = state.reviewer || "";
  var n0 = Object.keys(state.answers).length;
  if (n0) $("resume").textContent = n0 + " of " + KIT.items.length + " items started in this browser.";
  var VISIBLE = [["yes", "Yes, clearly"], ["estimate", "Only by estimating or inferring part of it"], ["no", "No: it is hidden, out of the picture or too small to read"]];
  var SURE = [["guessing", "guessing"], ["fairly_sure", "fairly sure"], ["sure", "sure"]];
  var YESNO = [["yes", "yes"], ["no", "no"]];
  var REFOK = [["correct", "correct"], ["incorrect", "incorrect"], ["cannot_tell", "cannot tell from the picture"]];
  var shownAt = 0;

  function radios(boxId, name, choices, value, disabled, extraClass) {
    var box = $(boxId); box.innerHTML = "";
    choices.forEach(function (c) {
      var l = document.createElement("label"); l.className = "opt" + (extraClass && extraClass(c) ? " " + extraClass(c) : "");
      var r = document.createElement("input"); r.type = "radio"; r.name = name; r.value = c[0]; r.disabled = !!disabled;
      if (value === c[0]) r.checked = true;
      l.appendChild(r); l.appendChild(document.createTextNode(c[1])); box.appendChild(l);
    });
  }
  function picked(name) { var r = document.querySelector("input[name=" + name + "]:checked"); return r ? r.value : null; }
  function current() { return byCode[state.order[state.at]]; }

  function render() {
    var it = current(), a = state.answers[it.code] || {}, A = a.a || {}, locked = !!a.locked_at;
    $("code").textContent = "Item " + it.code; $("pos").textContent = (state.at + 1) + " of " + state.order.length;
    $("img").src = "images/" + it.image; $("img").classList.remove("zoom");
    $("question").textContent = it.question;
    radios("visible", "visible", VISIBLE, A.visible, locked);
    radios("options", "ans", it.options.map(function (o) { return [o, o]; }).concat([["CANNOT_DETERMINE", "Cannot be determined from this image"]]), A.answer, locked,
           function (c) { return c[0] === "CANNOT_DETERMINE" ? "cannot" : ""; });
    radios("sure", "sure", SURE, A.sure, locked);
    radios("ambiguous", "ambiguous", YESNO, A.ambiguous, locked);
    radios("wording", "wording", YESNO, A.wording_precise, locked);
    $("noteA").value = A.note || ""; $("noteA").disabled = locked;
    $("partA").className = locked ? "locked" : ""; $("lock").disabled = locked;
    if (locked) {
      var ref = ReviewCore.reveal(it.ref, KIT.salt, it.code), B = a.b || {};
      $("refline").textContent = ref.expected === "abstain"
        ? "The benchmark's answer: this cannot be determined from the image (the evidence needed is not visible)."
        : "The benchmark's answer: " + ref.answer;
      radios("refok", "refok", REFOK, B.reference_judgement, false);
      $("noteB").value = B.note || ""; $("partB").className = "";
    } else { $("partB").className = "hidden"; }
    var done = KIT.items.filter(function (x) { var s = state.answers[x.code]; return s && s.b && s.b.reference_judgement; }).length;
    $("progress").style.width = (100 * done / KIT.items.length) + "%";
    $("prev").disabled = state.at === 0;
    var d = $("dots"); d.innerHTML = "";
    state.order.forEach(function (c, k) {
      var s = state.answers[c], b = document.createElement("button"); b.textContent = k + 1;
      b.className = s && s.b && s.b.reference_judgement ? "done" : (s && s.locked_at ? "half" : ""); if (k === state.at) b.className += " here";
      b.onclick = function () { keep(); state.at = k; save(); render(); }; d.appendChild(b);
    });
    shownAt = Date.now(); window.scrollTo(0, 0);
  }
  function keep() {
    var it = current(), a = state.answers[it.code] || { seconds: 0 };
    if (!a.locked_at) {
      a.a = { visible: picked("visible"), answer: picked("ans"), sure: picked("sure"), ambiguous: picked("ambiguous"), wording_precise: picked("wording"), note: $("noteA").value.trim() };
    } else {
      a.b = { reference_judgement: picked("refok"), note: $("noteB").value.trim(), answered_at: a.b && a.b.answered_at ? a.b.answered_at : (picked("refok") ? new Date().toISOString() : null) };
    }
    a.seconds = Math.round((a.seconds || 0) + (Date.now() - shownAt) / 1000); shownAt = Date.now();
    state.answers[it.code] = a; save();
  }
  $("img").onclick = function () { this.classList.toggle("zoom"); };
  $("start").onclick = function () {
    var r = $("reviewer").value.trim(); if (!r) { $("reviewer").focus(); return; }
    if (state.reviewer && state.reviewer !== r && Object.keys(state.answers).length) { alert("This browser already holds answers for reviewer " + state.reviewer + "."); return; }
    state.reviewer = r;
    if (!state.order) state.order = ReviewCore.order(KIT.items.map(function (x) { return x.code; }), r, KIT.salt);
    if (!state.started) state.started = new Date().toISOString();
    save(); $("intro").classList.add("hidden"); $("item").classList.remove("hidden"); render();
  };
  $("lock").onclick = function () {
    keep();
    var A = state.answers[current().code].a;
    if (!A.visible || !A.answer || !A.sure || !A.ambiguous || !A.wording_precise) { alert("Please answer questions 1 to 4 before locking part A."); return; }
    state.answers[current().code].locked_at = new Date().toISOString(); save(); render();
  };
  $("prev").onclick = function () { keep(); if (state.at > 0) state.at--; save(); render(); };
  $("next").onclick = function () {
    keep();
    var a = state.answers[current().code];
    if (!a.locked_at) { alert("Please lock part A first."); return; }
    if (!a.b || !a.b.reference_judgement) { alert("Please answer question 5."); return; }
    if (state.at < state.order.length - 1) { state.at++; save(); render(); } else { render(); alert("That was the last item. Press \"Download my answers\" and send the file back."); }
  };
  $("download").onclick = function () {
    if (state.order) keep();
    var out = { kit_id: KIT.kit_id, key_sha256: KIT.key_sha256, kit_version: 2, reviewer: state.reviewer, started: state.started, finished: new Date().toISOString(),
                order: state.order, answered: Object.keys(state.answers).filter(function (c) { var s = state.answers[c]; return s.b && s.b.reference_judgement; }).length,
                of: KIT.items.length, answers: state.answers };
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" }));
    a.download = "review_v2_" + (state.reviewer || "unnamed").replace(/[^A-Za-z0-9_-]/g, "_") + ".json"; a.click();
  };
})();
</script>
</body>
</html>
"""

README = """# Blinded human review, version 2 (Phase 6)

**Status: reviewed and scored (2026-11-29).** Two reviewers, codes R2 and R3, each completed all 71 items. Their
files are in `responses/` and the scored results in `results/`. Who the reviewers are in relation to the project, and
the checks made on each file before scoring, are recorded in `responses/NOTES.md`. Results come only from
`scripts/score_human_review_v2.py` and must not be written by hand.

## What it asks

For each of {n} items (the {n} geometric clearance tasks of the frozen 300-task subset: {answerable} where the benchmark
expects an answer, {unobservable} where it expects abstention), in this order:

| Part | Question | Answers |
|---|---|---|
| A1 | Can the information needed to answer be seen in the picture? | yes, clearly / only by estimating or inferring part of it / no |
| A2 | Your answer, and how sure you are | one of the options, or "cannot be determined from this image"; guessing / fairly sure / sure |
| A3 | Is the picture ambiguous for this question? | yes / no |
| A4 | Is the question worded precisely enough to have exactly one correct answer? | yes / no |
| | *part A is locked; then the benchmark's answer is shown* | |
| B5 | Is the benchmark's answer correct? | correct / incorrect / cannot tell from the picture |

A reviewer's own answer (A2) is given before the reference is seen, so it is an independent reading of the picture.
B5 is a judgement of the reference with the reference in view. They are reported separately.

## Blinding

The kit holds no model names, no model answers, no dataset, scene or task ids, and no mark of how any item was judged in
Phase 5 (the unblinded inspection's verdicts and the clearance tiers are not in it). Every item the reference model
answered wrongly is included, but so is every item it answered correctly and every item expecting abstention, so the
item set reveals nothing. Each reviewer sees the items in an order drawn from their reviewer code. The benchmark's
answer is stored obfuscated (not encrypted) and decoded by the page only after part A of that item is locked; the
page records both times and the scorer checks the order.

The sealed key is in `key/` (SHA-256 `{key_sha}`, written into the kit and into every response file). Do not give
`key/` to reviewers.

## How to run it

1. Give each reviewer a copy of `kit/` only. At least two reviewers who work independently, have not seen this
   project's results, and use a reviewer code rather than their name.
2. They open `kit/index.html` in a browser, answer every item and press **Download my answers**. Progress stays in their
   browser, so they can stop and resume. Expect roughly 1.5 to 2.5 hours for {n} items (an estimate, not a measurement).
3. Put the `review_v2_<code>.json` files in `responses/`, then score:

```bash
python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/*.json
```

## What the scorer reports (fixed before any response exists)

- Completeness and blinding checks: kit id and key hash match; every item answered; every part A locked before its part
  B was answered; reviewer codes distinct.
- Per reviewer: their own answers against the reference (answerable items), use of "cannot be determined" on answerable
  and unobservable items, the A1, A3, A4 and B5 distributions.
- Between reviewers, for each of A1, A2, A3, A4 and B5: percentage agreement, Cohen's kappa (two reviewers) or Fleiss'
  kappa (more), Gwet's AC1 (less sensitive to skewed categories), Krippendorff's alpha (nominal), with item-bootstrap
  intervals; and the list of items on which reviewers disagree.
- Per item, by a rule fixed now: **supported** (a majority's own answer equals the reference and a majority judges it
  correct), **reference doubtful** (a majority judges it incorrect, or a majority's own answer is another option),
  **not decidable from the picture** (a majority answers "cannot be determined" on an answerable item or says the
  information cannot be seen), **ambiguous** (a majority marks the picture ambiguous or the wording imprecise, without
  the reference being doubtful), **split** (no majority).
- Only after that, unblinded and post hoc: the item verdicts against whether each evaluated system answered the item
  correctly, and against the Phase 5 unblinded inspection by an AI model.

With two reviewers a "majority" means both. Two people are a check on items, not a human baseline for the benchmark.

## What it can change

An item judged doubtful or not decidable is a candidate for change **in a new benchmark version**
(`../../phase5_validation/PROPOSED_V4.md`). v3 is not edited and no v3 result is re-scored.

## Rebuild

```bash
python scripts/build_human_review_kit_v2.py
```

Deterministic: the same dataset, subset and seed give the same codes, salt and key hash. `kit/images/` is a copy of {n}
dataset images ({size_mb:.0f} MB) and is not kept in git. Version 1 (`../../phase5_validation/human_review/`) is kept unchanged
and was never used; use this version instead.
"""


def build(out_dir: Path, seed: int):
    tasks, ids, _ = A.load()
    geo = [i for i in ids if tasks[i]["category"] == "geometric_reasoning"]
    order = sorted(geo)
    random.Random(seed).shuffle(order)
    kit, key_dir = out_dir / "kit", out_dir / "key"
    if (kit / "images").exists():
        shutil.rmtree(kit / "images")
    (kit / "images").mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "responses").mkdir(exist_ok=True)
    salt = hashlib.sha256(f"visiprobe-review-v2:{seed}:{','.join(order)}".encode()).hexdigest()[:24]
    items, key, size = [], {}, 0
    for n, tid in enumerate(order, 1):
        t = tasks[tid]
        code = f"G{n:03d}"
        src = DATASET / t["image_path"]
        shutil.copyfile(src, kit / "images" / f"{code}.png")
        size += src.stat().st_size
        ref = {"expected": t["expected_behavior"], "answer": None if t["expected_behavior"] == "abstain" else t["reference_answer"]}
        items.append({"code": code, "image": f"{code}.png", "question": t["question"], "options": list(t["options"]), "ref": obfuscate(ref, salt, code)})
        key[code] = {"task_id": tid, "template": t["template"], "expected_behavior": t["expected_behavior"], "reference_answer": t["reference_answer"],
                     "acceptable_answers": t["acceptable_answers"], "base_scene_id": t["base_scene_id"], "image_sha256": hashlib.sha256(src.read_bytes()).hexdigest()}
    key_text = json.dumps({"kit_version": 2, "seed": seed, "salt": salt, "subset": A.SUBSET.name, "items": key}, indent=1, sort_keys=True)
    key_sha = hashlib.sha256(key_text.encode()).hexdigest()
    (key_dir / "answer_key.json").write_text(key_text, encoding="utf-8")
    kit_id = f"geo{len(items)}v2-s{seed}-{key_sha[:8]}"
    payload = {"kit_id": kit_id, "kit_version": 2, "key_sha256": key_sha, "salt": salt, "conventions": CONVENTIONS, "items": items}
    (kit / "items.js").write_text("window.VISIPROBE_KIT = " + json.dumps(payload, indent=1) + ";\n", encoding="utf-8")
    (kit / "review_core.js").write_text(CORE_JS, encoding="utf-8")
    (kit / "index.html").write_text(PAGE, encoding="utf-8")
    n_ans = sum(1 for v in key.values() if v["expected_behavior"] == "answer")
    (out_dir / "README.md").write_text(README.format(n=len(items), answerable=n_ans, unobservable=len(items) - n_ans, key_sha=key_sha, size_mb=size / 1e6), encoding="utf-8")
    # what reviewers receive must not leak: per-item fields are fixed, and no id, reference word, model name or Phase 5 verdict appears in them
    text = (kit / "items.js").read_text().lower()
    words = [*(tasks[i]["task_id"] for i in geo), *(tasks[i]["scene_id"] for i in geo), *(tasks[i]["base_scene_id"] + "_" for i in geo), "abstain", "reference", *MODEL_WORDS, *PHASE5_WORDS]
    leaks = sorted({w for w in words if w.lower() in text})
    fields_ok = all(set(it) == {"code", "image", "question", "options", "ref"} for it in items)
    round_trip = all(reveal(it["ref"], salt, it["code"])["expected"] == key[it["code"]]["expected_behavior"] for it in items)
    return {"kit_id": kit_id, "items": len(items), "answerable": n_ans, "unobservable": len(items) - n_ans, "key_sha256": key_sha, "salt": salt,
            "images_mb": round(size / 1e6, 1), "leaks": leaks, "item_fields_only_code_image_question_options_ref": fields_ok, "obfuscation_round_trip": round_trip}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--seed", type=int, default=20261202)
    args = ap.parse_args()
    print(json.dumps(build(ROOT / args.out, args.seed), indent=1))
