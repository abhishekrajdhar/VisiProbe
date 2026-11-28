# VisiProbe in five minutes: demonstration script

## Before you present (5 minutes, once)

Start one of the two applications **from the repository folder**. They read the same files and have the same pages.

```bash
cd VisiProbe && .venv/bin/visiprobe web
```

The 3D web application, at http://127.0.0.1:8787. Dataset and results are chosen in the two selectors of the top bar.

```bash
cd VisiProbe && .venv/bin/visiprobe dashboard
```

The Streamlit dashboard (no WebGL needed). Dataset and results are chosen in the sidebar.

The script below uses the dashboard's names. Pages have the same names in the web application except **Evaluate**,
which is **Evaluation** there; a few buttons differ:

| In the script (dashboard) | In the web application |
|---|---|
| **Explore this dataset** (job panel) | **Open in Validation** |
| **Open these results in the analysis pages** | **Open in Leaderboard** |
| *Why was this candidate rejected?* | the panel *Why candidates were dropped* |
| **Which way the errors fall** (Reliability) | the *Error direction* panel |

Then:

1. Open **Home** and check the frozen-benchmark tiles show numbers (they need `dataset_v3/`; without it the page says so
   and the demo still works from the demo workspace).
2. Optional, for the live model step: an Anthropic key in `.env` (`cp .env.example .env`). Home lists "Claude Opus 5.5:
   available here: yes" when it is found. Without a key, use the precomputed Claude run (step 4b) instead.
3. Run one 2-scene generation job in advance as a fallback, in case the live one is slow on the presentation machine.

Everything except step 4a works offline: no GPU, no API key, no network.

## Three kinds of result, always labelled

| Kind | What it is | How the application marks it |
|---|---|---|
| **Precomputed** | The frozen v3 benchmark (150 scenes, 4,065 tasks) and its real results for Claude Opus 5.5, Qwen2.5-VL-7B and two Gemma 3 4B configurations on 300 held-out tasks; the option-order experiment on 188 development tasks (three open-weight configurations, Kaggle, 2026-11-27); the demo workspace (`demo/workspace`): a 4-scene dataset, a simulated pipeline check, and one live Claude run on 21 of its tasks (2026-11-22) | "frozen" / "precomputed demo"; read-only, never re-run |
| **Simulated** | Mock models that read the answer key, used to check the pipeline | **SIMULATED** on every run, table and reply; "they are not model results" |
| **Live** | Anything you create during the demo: a generation job, an evaluation job | "generated" / "evaluation job"; each model run **REAL** or **SIMULATED** |

## The five minutes

| Minute | Point | Page | What to do | What to say |
|---|---|---|---|---|
| 0:00 | 1. The problem and the application | **Home** | The pipeline row; the frozen-benchmark tiles (150 scenes, 745 images, 28,771 candidates, 4,065 accepted, 646/646 injected faults caught). In the web application, the link to the application page under the title | "A model that watches a warehouse camera has to say whether a gap is wide enough before a robot moves. Calling a too-narrow gap passable is a collision; the opposite mistake is only a detour. VisiProbe writes such questions from 3D scene state and keeps only those whose answer can be recovered from the rendered pixels." |
| 0:35 | 2. Generation | **Task Factory** | Name it, set *Base scenes* to **2**, keep the defaults, **Create job and start**. The progress bar moves scene by scene (about a minute) | "Seed, scenes, complexity, cameras, task families and unobservable-evidence tasks are configurable; the same seed rebuilds the same scenes. The job runs in its own process and resumes if stopped." |
| 1:30 | 3. Validation | Task Factory job panel | All five stages ticked; candidates, accepted, rejected, observability rejections, **injected faults caught**, integrity checks. Press **Explore this dataset** (switches every page to it) | "Every stored verdict was re-derived from disk, deliberately broken data was caught, and the first scene was rebuilt from its seed and matched." |
| 1:50 | 3. Validation | **Validation** | *Why was this candidate rejected?*: pick *gap floor not visible* or *ambiguous partial visibility* | "The simulator knows this answer exactly, but the floor between the two objects is out of view, so a model could not see it: the question is rejected rather than given to a model with hidden information." If asked about the language-prior warning: "a 2-scene dataset is too small for that audit; on the 150-scene benchmark an image-blind guesser scores 39.0% against 35.6% chance." |
| 2:15 | 3. Validation | **Task Explorer** | An accepted task: image, question, options; *Reveal reference answer*; *Validation evidence* | "A model receives exactly the image and this question with its options. Ground truth, masks and depth maps never leave the simulator." |
| 2:40 | 4a. Evaluation, live | **Evaluate** | Dataset: the new one; sample **4**; models *Simulated oracle* and *Claude Opus 5.5*; image-withheld control on; tick the cost confirmation (about $0.07); **Create job and start** (about 25 s). Then **Open these results in the analysis pages** and go back to Task Explorer: each task now shows Claude's reply (REAL) next to the oracle's (SIMULATED) | "The sample and a protocol are frozen before the first request, so every model answers the same tasks the same way. Real requests need a confirmation and show a cost estimate; open-weight models need a GPU and run on Kaggle." |
| 2:40 | 4b. Evaluation, precomputed (no key or no network) | **Leaderboard**, with *demo-warehouse* and *Claude Opus 5.5: live API run* selected | 20 of 21 with the image (all 16 answerable right, abstained on 4 of 5 unobservable); 4 of 21 without it. In Task Explorer, `task_00003`: the supporting box is completely hidden, yet Claude answered "the floor" | "Twenty-one tasks show the pipeline works with a real model, not how good the model is: every cell is marked as too small to interpret." |
| 3:20 | 5. Results: what accuracy hides | **Leaderboard**, then **Reliability** (select *VisiProbe v3*; results *Claude Opus 5.5 · v3 held-out*, then *Open-weight models · v3 held-out*) | Recognition against reasoning; abstention on unobservable tasks; **Which way the errors fall** | "On the same 300 held-out tasks Claude scores 93% and abstains on 58 of the 60 questions whose evidence is missing; 4-bit Gemma abstains on none. On 'does the robot fit', Claude called none of the 7 too-narrow gaps passable and its 10 errors are all detours. Unquantized Gemma called all 7 passable. Before reading that as a finding about gaps, we checked it." |
| 3:55 | 5. Results: is that a judgement or the prompt? | **Answer Order & Integrity**, tab *Permutation experiment* | The results table: first-option rate against the expected rate, per model and option list | "We asked 188 development questions again in every order of their options and changed nothing else. Sent twice unchanged, every request gave the same reply, so the replies are reproducible. With the order changed, Gemma chose the first-listed option 14.8 points more often than a position-blind answer would on yes/no questions. On the tagged-robot question it answered whatever was listed first on every task, and Qwen whatever was listed second. Our benchmark always lists 'yes' first, so those 'passable' answers cannot be read as a judgement of width. This is a development-set experiment on three open-weight configurations; Claude was not part of it. The benchmark found a flaw in its own answer format and reports it." |
| 4:35 | 6. Export | **Export** | Build the dataset archive: "checksums verified"; **Download** | "A benchmark you can hand to another team: tasks, rejected candidates, images, annotations, validation and fault-injection reports, and SHA256SUMS." |

If anything live is slow, select **demo-warehouse**: every page then shows the precomputed demo, and each of its runs
is labelled SIMULATED or REAL.

Figures quoted above and where they are stored: the results table in [`README.md`](../README.md); the passage counts in
[`APPLICATION.md`](APPLICATION.md); the option-order figures in
[`PERMUTATION_RESULTS.md`](../experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md).

## Likely questions

**Why synthetic images?** In a generated scene every answer is known exactly and code can check that the evidence is
in the picture. With photographs neither holds without human labels, and then the labels are the thing to validate.
The price is stated: clean rendering, drawn tags, one still image
([`APPLICATION.md`](APPLICATION.md), "What the synthetic scenes do not represent").

**How do you know the reference answers are right?** Each is derived twice by code that shares nothing, and a
disagreement rejects the task. The validator was tested by breaking the data on purpose: 646 injected faults, 646
caught, none of 449 clean tasks rejected. An independent audit that shares no code with the pipeline later
reproduced 137 of 139 reported numbers and re-derived all 71 geometric references.

**Is the option-order result true for Claude?** Not known. Claude was not part of that experiment (its arm costs API
credit and is switched off); it ran for the three open-weight configurations on development tasks, one run each. On
the held-out tagged-robot questions Claude gave both answers (10 yes, 11 no, 1 abstention), which rules out answering
by position alone but not a weaker order effect. A separate exploratory probe through Claude Code agents, not the
benchmark's API request, asked 22 development robot questions in both orders (44 requests, no repeat): the same
answer on 17 of the 20 tasks answered in both, 1 change to the first-listed option and 2 to the second-listed. No
consistent directional preference was observed in that small probe. It does not establish option-order robustness
for the API path, it is not part of the 4,458 requests, and it is not a benchmark figure.

**Does this mean Gemma and Qwen cannot judge a gap?** No. It means the held-out clearance scores of those
configurations cannot be used to say either way: their answers to the tagged-robot question followed the option's
position, and to the stated-width question they mostly gave one fixed word. The scores stay in the tables as measured
outputs, with that caveat.

**Why these models?** Claude Opus 5.5 through the API, and open-weight models that fit a free Kaggle T4. Gemini was
blocked at the smoke test by a zero free-tier quota and no OpenAI key exists; nothing was substituted. Three more
Claude models are prepared on the same 300 tasks and not run.

**Did a person check that the questions can be answered from the image?** Two reviewers did, for the 71 geometric
tasks, with a blinded kit; the project owner reports them as independent, which the repository cannot confirm. Both
support 54 of the 71; 11 are split between them, on 4 both gave a different answer from the reference, and 2 are
ambiguous. They agree poorly on whether a reference is correct (kappa 0.21). That is a check on items, not a human
baseline. The 17 unsupported items stay in the frozen benchmark, and no score was recomputed without them.

**Could a model have memorised the benchmark?** Scenes come from a seed. A new seed gives a new benchmark with the
same construction, which is what the Task Factory step shows.

**What does a run cost?** Generation and validation are CPU only. A model costs one request per task; the Evaluate
page shows an estimate from measured token counts before anything is sent.

## Commands behind the pages

```bash
.venv/bin/visiprobe generate --config <workspace>/jobs/<job>/config.yaml --root <workspace>/datasets/<job>
```

```bash
.venv/bin/visiprobe selftest --config configs/sample.yaml --scenes 2
```

```bash
.venv/bin/python scripts/check_dashboard_pages.py
```
