# VisiProbe in five minutes: demonstration script

## Before you present (5 minutes, once)

```bash
cd VisiProbe && .venv/bin/visiprobe dashboard
```

(or `streamlit run src/visiprobe/dashboard/app.py`, **from the repository folder**). Then:

1. Open **Home** and check the frozen-benchmark tiles show numbers (they need `dataset_v3/`; without it the page says so
   and the demo still works from the demo workspace).
2. Optional, for the live model step: an Anthropic key in `.env` (`cp .env.example .env`). Home lists "Claude Opus 5.5:
   available here: yes" when it is found. Without a key, use the precomputed Claude run (step 4b) instead.
3. Run one 2-scene generation job in advance as a fallback, in case the live one is slow on the presentation machine.

Everything except step 4a works offline: no GPU, no API key, no network.

## Three kinds of result, always labelled

| Kind | What it is | How the dashboard marks it |
|---|---|---|
| **Precomputed** | The frozen v3 benchmark (150 scenes, 4,065 tasks) and its real results for Claude Opus 5.5, Qwen2.5-VL-7B and two Gemma 3 4B configurations on 300 held-out tasks; the demo workspace (`demo/workspace`): a 4-scene dataset, a simulated pipeline check, and one live Claude run on 21 of its tasks (2026-11-22) | "frozen" / "precomputed demo" in the sidebar; read-only, never re-run |
| **Simulated** | Mock models that read the answer key, used to check the pipeline | **SIMULATED** on every run, table and reply; "they are not model results" |
| **Live** | Anything you create during the demo: a generation job, an evaluation job | "generated" / "evaluation job"; each model run **REAL** or **SIMULATED** |

## The five minutes

| Minute | Point | Page | What to do | What to say |
|---|---|---|---|---|
| 0:00 | 1. The problem | **Home** | The pipeline row; the frozen-benchmark tiles (150 scenes, 745 images, 28,771 candidates, 4,065 accepted, 646/646 injected faults caught) | "A generator that asks a language model to write questions about a picture cannot know whether the answer is visible. VisiProbe writes questions from 3D scene state and keeps only those whose answer can be recovered from the rendered pixels." |
| 0:40 | 2. Generation | **Task Factory** | Name it, set *Base scenes* to **2**, keep the defaults, **Create job and start**. The progress bar moves scene by scene (about a minute) | "Seed, scenes, complexity, cameras, task families and unobservable-evidence tasks are configurable; the same seed rebuilds the same scenes. The job runs in its own process and resumes if stopped." |
| 1:40 | 3. Validation | Task Factory job panel | All five stages ticked; candidates, accepted, rejected, observability rejections, **injected faults caught**, integrity checks. Press **Explore this dataset** (switches every page to it) | "Every stored verdict was re-derived from disk, deliberately broken data was caught, and the first scene was rebuilt from its seed and matched." |
| 2:00 | 3. Validation | **Validation** | *Why was this candidate rejected?*: pick *gap floor not visible* or *ambiguous partial visibility* | "The simulator knows this answer exactly, but the floor between the two objects is out of view, so a model could not see it: the question is rejected rather than given to a model with hidden information." If asked about the language-prior warning: "a 2-scene dataset is too small for that audit; on the 150-scene benchmark an image-blind guesser scores 39.0% against 35.6% chance." |
| 2:30 | 3. Validation | **Task Explorer** | An accepted task: image, question, options; *Reveal reference answer*; *Validation evidence* | "A model receives exactly the image and this question with its options. Ground truth, masks and depth maps never leave the simulator." |
| 3:00 | 4a. Evaluation, live | **Evaluate** | Dataset: the new one; sample **4**; models *Simulated oracle* and *Claude Opus 5.5*; image-withheld control on; tick the cost confirmation (about $0.07); **Create job and start** (about 25 s). Then **Open these results in the analysis pages** and go back to Task Explorer: each task now shows Claude's reply (REAL) next to the oracle's (SIMULATED) | "The sample and a protocol are frozen before the first request, so every model answers the same tasks the same way. Real requests need a confirmation and show a cost estimate; open-weight models need a GPU and run on Kaggle." |
| 3:00 | 4b. Evaluation, precomputed (no key or no network) | **Leaderboard**, sidebar *demo-warehouse* + *Claude Opus 5.5: live API run* | 20 of 21 with the image (all 16 answerable right, abstained on 4 of 5 unobservable); 4 of 21 without it. In Task Explorer, `task_00003`: the supporting box is completely hidden, yet Claude answered "the floor" | "Twenty-one tasks show the pipeline works with a real model, not how good the model is: every cell is marked as too small to interpret." |
| 3:50 | 5. Results | **Leaderboard**, **Reliability** (sidebar: *VisiProbe v3* and its real results) | Recognition against reasoning; abstention on unobservable tasks; option-order sensitivity | "Ordinary accuracy hides this: on the same 300 held-out tasks Claude abstains on 58 of 60 unobservable tasks and 4-bit Gemma on none; with the image withheld, Claude's wrong answers pile up on the first-listed option." |
| 4:30 | 5. Export | **Export** | Build the dataset archive: "checksums verified"; **Download** | "A benchmark you can hand to another team: tasks, rejected candidates, images, annotations, validation and fault-injection reports, and SHA256SUMS." |

If anything live is slow, switch the sidebar to **demo-warehouse**: every page then shows the precomputed demo, and each
of its runs is labelled SIMULATED or REAL.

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
