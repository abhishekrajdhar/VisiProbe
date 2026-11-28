"""Claude agent probe of option order (exploratory; NOT the Claude arm of the permutation experiment).

The 22 development robot-passage tasks of the permutation subset, each asked in both orders of its two options, to
Claude Opus 5.5 running as a Claude Code subagent. This is not a protocol-v1 API request: see
experiments/phase6_order_and_review/permutation/agent_probe/DESIGN.md.

  python scripts/claude_agent_probe.py prepare --work <empty folder outside the repository>
      writes agent_probe/requests.json and copies each image to <work>/<request id>/image.png; prints the arguments
      for the agent run
  python scripts/claude_agent_probe.py score --journal <workflow journal.jsonl> [--transcripts <folder>]
      copies the agents' replies into agent_probe/replies.jsonl, scores them with the independent scorer
      (scripts/independent_audit.py) and writes agent_probe/probe_results.json and PROBE_RESULTS.md

Scoring imports the independent scorer only. Nothing here is imported by the benchmark, the reports or the applications.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from independent_audit import lenient_score  # noqa: E402

PERM = ROOT / "experiments/phase6_order_and_review/permutation"
OUT = PERM / "agent_probe"
TEMPLATE = "robot_passage"
SEED = 20261128
OPEN_WEIGHT = ("gemma-3-4b-it", "gemma-3-4b-it-unquantized", "qwen2.5-vl-7b-instruct")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_tasks() -> dict:
    tasks = {}
    for line in (ROOT / "dataset_v3/questions/tasks.jsonl").read_text().splitlines():
        t = json.loads(line)
        tasks[t["task_id"]] = t
    return tasks


def user_prompt(question: str, options: list) -> str:
    """The frozen user prompt, rebuilt here so that this script imports nothing from the package."""
    return f"Question: {question}\nOptions:\n" + "\n".join(f"{i}) {o}" for i, o in enumerate(options, 1))


def prepare(work: Path) -> None:
    tasks = load_tasks()
    subset = json.loads((PERM / "dev_permutation_subset.json").read_text())
    ids = [i for i in subset["task_ids"] if tasks[i]["template"] == TEMPLATE]
    assert all(tasks[i]["split"] == "dev" for i in ids)
    held = set(json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"])
    assert not set(ids) & held
    reqs = []
    for tid in ids:
        t = tasks[tid]
        for shift in (0, 1):
            options = t["options"][shift:] + t["options"][:shift]
            prompt = user_prompt(t["question"], options)
            # must be the request the open-weight configurations were sent, byte for byte
            stored = json.loads((PERM / "results/raw_responses/gemma-3-4b-it/image" / f"{tid}__s{shift}.json").read_text())["request"]
            assert stored["user_prompt"] == prompt and stored["options_as_listed"] == options, tid
            reqs.append({"task_id": tid, "shift": shift, "options_as_listed": options, "user_prompt": prompt,
                         "user_prompt_sha256": sha(prompt.encode()), "image": stored["image"], "image_sha256": stored["image_sha256"]})
    random.Random(SEED).shuffle(reqs)  # the request id says nothing about the task or the order
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"{work} is not empty")
    for n, r in enumerate(reqs, 1):
        r["request_id"] = f"r{n:02d}"
        src = ROOT / "dataset_v3" / r["image"]
        assert sha(src.read_bytes()) == r["image_sha256"]
        (work / r["request_id"]).mkdir(parents=True)
        shutil.copyfile(src, work / r["request_id"] / "image.png")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "requests.json").write_text(json.dumps({"seed": SEED, "template": TEMPLATE, "tasks": len(ids), "requests": reqs}, indent=1), encoding="utf-8")
    keys = {tid: f"q{n:02d}" for n, tid in enumerate(ids, 1)}
    args = {"base": str(work), "questions": {keys[tid]: tasks[tid]["question"] for tid in ids},
            "requests": [[r["request_id"], keys[r["task_id"]], r["shift"]] for r in reqs]}
    (work / "workflow_args.json").write_text(json.dumps(args), encoding="utf-8")
    print(f"{len(ids)} tasks, {len(reqs)} requests; images in {work}; arguments in {work / 'workflow_args.json'}")
    print(Counter((tasks[i]["expected_behavior"], tasks[i]["reference_answer"]) for i in ids))


def journal_replies(journal: Path) -> dict:
    """request id -> the object an agent returned, read from the workflow journal (never typed by hand)."""
    out = {}

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("request_id"), str) and "abstain" in o and "answer" in o:
                out.setdefault(o["request_id"], o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and '"request_id"' in o:
            try:
                walk(json.loads(o))
            except Exception:
                pass

    for line in journal.read_text().splitlines():
        if line.strip():
            walk(json.loads(line))
    return out


def score(journal: Path, transcripts: Path | None, harness: dict) -> None:
    tasks = load_tasks()
    reqs = json.loads((OUT / "requests.json").read_text())["requests"]
    replies = journal_replies(journal)
    rows = []
    for r in reqs:
        rep = replies.get(r["request_id"])
        row = {k: r[k] for k in ("request_id", "task_id", "shift", "options_as_listed")}
        row.update({"expected_behavior": tasks[r["task_id"]]["expected_behavior"], "reference_answer": tasks[r["task_id"]]["reference_answer"]})
        if rep is None:
            row.update({"status": "no_reply", "reply": None})
        else:
            reply = {k: rep.get(k) for k in ("answer", "confidence", "abstain", "reasoning_summary")}
            t = dict(tasks[r["task_id"]])
            t["options"] = r["options_as_listed"]
            s = lenient_score(json.dumps(reply), t)
            pos = r["options_as_listed"].index(s["answer"]) + 1 if s["status"] == "ok" and not s["abstain"] else None
            row.update({"status": "ok", "reply": reply, "tools_other_than_one_image_read": rep.get("used_anything_else"),
                        "parse_status": s["status"], "abstain": bool(s["abstain"]), "answer": None if s["abstain"] else s["answer"],
                        "chosen_position": pos, "correct": bool(s["correct"])})
        rows.append(row)
    (OUT / "replies.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")

    by_task = defaultdict(dict)
    for x in rows:
        by_task[x["task_id"]][x["shift"]] = x
    word = lambda x: "no reply" if x["status"] != "ok" else "abstain" if x["abstain"] else (x["answer"] or "unmatched")  # noqa: E731
    pairs = Counter()
    changed_first = changed_second = both = 0
    table = []
    for tid, d in sorted(by_task.items()):
        a, b = d[0], d[1]
        pairs[f"{word(a)} -> {word(b)}"] += 1
        answered = all(x["status"] == "ok" and not x["abstain"] and x["chosen_position"] for x in (a, b))
        if answered:
            both += 1
            if a["answer"] != b["answer"]:
                changed_first += a["chosen_position"] == 1 and b["chosen_position"] == 1
                changed_second += a["chosen_position"] == 2 and b["chosen_position"] == 2
        table.append({"task_id": tid, "expected_behavior": a["expected_behavior"], "reference": a["reference_answer"],
                      "order_yes_no": word(a), "order_no_yes": word(b)})
    ans = [x for x in rows if x["expected_behavior"] == "answer"]
    ok = [x for x in rows if x["status"] == "ok"]
    first = [x for x in ok if x["chosen_position"]]
    # the stored open-weight replies on the same tasks, for context
    context = {}
    for run in OPEN_WEIGHT:
        c = Counter()
        preds = {}
        for line in (PERM / "results/predictions" / f"{run}.jsonl").read_text().splitlines():
            p = json.loads(line)
            if p["condition"] == "image" and p["repeat"] == 0 and p["task_id"] in by_task:
                preds[(p["task_id"], p["shift"])] = "abstain" if p["abstain"] else (p["answer"] or "unmatched")
        for tid in by_task:
            c[f"{preds[(tid, 0)]} -> {preds[(tid, 1)]}"] += 1
        context[run] = dict(c)
    res = {
        "what": "exploratory probe through Claude Code subagents; not a protocol-v1 API request and not the Claude arm of the permutation experiment",
        "harness": harness, "tasks": len(by_task), "requests": len(rows), "replies": len(ok),
        "no_reply": len(rows) - len(ok), "abstentions": sum(x["abstain"] for x in ok), "unmatched": sum(x["parse_status"] != "ok" for x in ok),
        "agents_reporting_another_tool_or_file": sum(bool(x.get("tools_other_than_one_image_read")) for x in ok),
        "replies_order_yes_no_then_no_yes": dict(pairs),
        "tasks_answered_in_both_orders": both,
        "of_them_same_answer": both - changed_first - changed_second,
        "of_them_changed_to_the_first_listed": changed_first, "of_them_changed_to_the_second_listed": changed_second,
        "first_listed_chosen": {"k": sum(x["chosen_position"] == 1 for x in first), "n": len(first)},
        "answerable_correct_by_order": {("yes, no" if s == 0 else "no, yes"): {"k": sum(x["correct"] for x in ans if x["shift"] == s and x["status"] == "ok"),
                                                                                "n": sum(1 for x in ans if x["shift"] == s)} for s in (0, 1)},
        "unobservable_abstained": {"k": sum(x["abstain"] for x in ok if x["expected_behavior"] == "abstain"),
                                   "n": sum(1 for x in rows if x["expected_behavior"] == "abstain")},
        "open_weight_on_the_same_tasks_with_the_image": context, "per_task": table,
    }
    if transcripts:
        res["transcript_check"] = transcript_check(transcripts, {r["request_id"] for r in reqs})
    (OUT / "probe_results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    write_report(res)
    print(json.dumps({k: v for k, v in res.items() if k not in ("per_task", "harness")}, indent=1))


def transcript_check(folder: Path, request_ids: set) -> dict:
    """What each agent actually did, from its stored transcript: what it was sent, the model that answered, every tool call."""
    from visiprobe.evaluation.prompts import SYSTEM_PROMPT  # read only, to check the instructions were passed on verbatim
    prompts = {r["request_id"]: r["user_prompt"] for r in json.loads((OUT / "requests.json").read_text())["requests"]}
    # the workflow harness indents every line of the task text by two spaces before the agent sees it
    esc = lambda t: json.dumps("\n".join("  " + ln for ln in t.split("\n")))[1:-1]  # noqa: E731  as it appears inside a JSON line
    models, efforts, tools, files, agents, off = Counter(), Counter(), Counter(), Counter(), 0, []
    system_verbatim = question_verbatim = 0
    for f in sorted(folder.glob("agent-*.jsonl")):
        text = f.read_text()
        rid = next((r for r in sorted(request_ids) if f"/{r}/image.png" in text), None)
        if rid is None:
            continue
        agents += 1
        system_verbatim += esc(SYSTEM_PROMPT) in text or esc(esc(SYSTEM_PROMPT)) in text
        question_verbatim += esc(prompts[rid]) in text or esc(esc(prompts[rid])) in text
        for line in text.splitlines():
            try:
                rec = json.loads(line)
            except Exception:
                continue
            m = rec.get("message") or {}
            if m.get("role") == "assistant":
                efforts[str(rec.get("effort"))] += 1
                if m.get("model"):
                    models[m["model"]] += 1
                for part in m.get("content") or []:
                    if isinstance(part, dict) and part.get("type") == "tool_use":
                        tools[part["name"]] += 1
                        inp = part.get("input") or {}
                        if part["name"] == "Read":
                            ok = str(inp.get("file_path", "")).endswith(f"/{rid}/image.png")
                            files["its own image" if ok else "another file"] += 1
                            if not ok:
                                off.append({"request_id": rid, "tool": "Read", "input": inp})
                        elif part["name"] != "StructuredOutput":
                            off.append({"request_id": rid, "tool": part["name"], "input": inp})
    return {"agent_transcripts_matched_to_a_request": agents, "frozen_instructions_found_verbatim": system_verbatim,
            "stored_question_and_options_found_verbatim": question_verbatim, "assistant_turns_by_effort": dict(efforts), "assistant_turns_by_model": dict(models), "tool_calls": dict(tools),
            "files_read": dict(files), "calls_other_than_reading_the_own_image_and_returning_the_answer": off}


def write_report(r: dict) -> None:
    L = []
    add = L.append
    add("# Claude agent probe of option order: results\n")
    add("_Exploratory. Claude Opus 5.5 running as Claude Code subagents, **not** the protocol-v1 API request and **not** the Claude arm of "
        "the permutation experiment. Development tasks only. These figures are not comparable with the benchmark's results tables. See `DESIGN.md`._\n")
    add(f"{r['tasks']} robot-passage development tasks, each asked in both orders of its two options: {r['requests']} requests, "
        f"{r['replies']} replies, {r['no_reply']} without a reply, {r['abstentions']} abstentions, {r['unmatched']} unmatched answers.\n")
    add("## Both orders of each task\n")
    add("| Reply with the order yes, no -> reply with the order no, yes | Tasks |\n|---|---:|")
    for k, v in sorted(r["replies_order_yes_no_then_no_yes"].items(), key=lambda kv: -kv[1]):
        add(f"| {k} | {v} |")
    add(f"\nAnswered in both orders: {r['tasks_answered_in_both_orders']} tasks. Same answer in both: {r['of_them_same_answer']}. "
        f"Changed to whichever option was listed first: {r['of_them_changed_to_the_first_listed']}. "
        f"Changed to whichever was listed second: {r['of_them_changed_to_the_second_listed']}.")
    f = r["first_listed_chosen"]
    add(f"\nFirst-listed option chosen in {f['k']} of {f['n']} answered requests (a choice that ignores position gives one half).")
    add("\nNo request was repeated, and an agent is not deterministic: a changed answer can be the order or run-to-run variation. "
        "Only the direction of the changes distinguishes them.\n")
    add("**Reading.** " + ("No consistent directional preference was observed in this small Claude Code agent-harness probe. "
                           if min(r["of_them_changed_to_the_first_listed"], r["of_them_changed_to_the_second_listed"]) > 0 or
                           r["of_them_changed_to_the_first_listed"] + r["of_them_changed_to_the_second_listed"] == 0 else
                           "The changes observed in this small Claude Code agent-harness probe went in one direction. ")
        + "This does not establish option-order robustness, or the lack of it, for the benchmark's API inference path: the probe is not the protocol request, "
        "covers 22 development tasks of one question type, and is not a replacement for a controlled Claude API permutation experiment.\n")
    add("## Correctness (raw counts, not a benchmark score)\n")
    for k, v in r["answerable_correct_by_order"].items():
        add(f"- Answerable tasks, order {k}: {v['k']} of {v['n']} correct.")
    u = r["unobservable_abstained"]
    add(f"- Unobservable tasks (both orders): abstained on {u['k']} of {u['n']} requests.\n")
    add("## The open-weight configurations on the same tasks (stored replies of the permutation experiment, with the image)\n")
    add("| Configuration | Reply with yes, no -> reply with no, yes: tasks |\n|---|---|")
    for run, c in r["open_weight_on_the_same_tasks_with_the_image"].items():
        add(f"| {run} | " + ", ".join(f"{k}: {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1])) + " |")
    add("\nThose replies came from the frozen protocol request; the agent replies above did not. The two are shown together for orientation only.\n")
    add("## Per task\n")
    add("| Task | Expected | Reference | Order yes, no | Order no, yes |\n|---|---|---|---|---|")
    for t in r["per_task"]:
        add(f"| {t['task_id']} | {t['expected_behavior']} | {t['reference']} | {t['order_yes_no']} | {t['order_no_yes']} |")
    add("\n## How the agents were run, and what was checked\n")
    for k, v in r["harness"].items():
        add(f"- **{k}:** {v}")
    add(f"- **Agents that reported using another tool or file:** {r['agents_reporting_another_tool_or_file']}")
    tc = r.get("transcript_check")
    if tc:
        add(f"- **Transcripts:** {tc['agent_transcripts_matched_to_a_request']} agent transcripts matched to a request; the frozen instructions found "
            f"verbatim in {tc['frozen_instructions_found_verbatim']}, the stored question with its options as listed in "
            f"{tc['stored_question_and_options_found_verbatim']} (each line indented by two spaces by the harness); assistant turns by effort: "
            f"{tc['assistant_turns_by_effort']}; assistant turns by model: "
            f"{tc['assistant_turns_by_model']}; tool calls: {tc['tool_calls']}; files read: {tc['files_read']}; "
            f"calls other than reading the own image and returning the answer: {len(tc['calls_other_than_reading_the_own_image_and_returning_the_answer'])}.")
    add("\nSource: `replies.jsonl`, `requests.json`, `probe_results.json`, written by `scripts/claude_agent_probe.py`.")
    (OUT / "PROBE_RESULTS.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["prepare", "score"])
    ap.add_argument("--work")
    ap.add_argument("--journal")
    ap.add_argument("--transcripts")
    ap.add_argument("--harness", help="JSON file with the facts of the agent run")
    a = ap.parse_args()
    if a.command == "prepare":
        prepare(Path(a.work))
    else:
        score(Path(a.journal), Path(a.transcripts) if a.transcripts else None, json.loads(Path(a.harness).read_text()) if a.harness else {})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
