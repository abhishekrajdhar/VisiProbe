# VisiProbe in five minutes: demonstration script

Start the product:

```bash
.venv/bin/visiprobe dashboard
```

(or `streamlit run src/visiprobe/dashboard/app.py`). Everything below works offline: no GPU, no API key, no network.

**What is precomputed and what is live.** The demo workspace (`demo/workspace`, rebuilt by `python scripts/build_demo.py`)
holds one generated dataset (4 scenes), one evaluation with **simulated** models, and one **live Claude Opus 5.5**
evaluation of that dataset (21 test tasks, with and without the image; real API requests, 2026-11-22, about $0.30). The
dashboard marks all three as "precomputed demo", and each run as SIMULATED or REAL. The frozen v3 benchmark and its real model results (Claude Opus 5.5, Qwen2.5-VL-7B, two Gemma 3 4B
configurations, 300 held-out tasks) are precomputed research assets and are never re-run here. Everything you create
during the demo is live and is labelled "generated" or "evaluation job".

| Minute | Page | What to show | What to say |
|---|---|---|---|
| 0:00 | **Home** | The pipeline row and the frozen-benchmark tiles (150 scenes, 745 images, 28,771 candidates, 4,065 accepted, injected faults caught) | "Generators that ask a language model to write questions about a picture cannot know whether the answer is visible. VisiProbe writes questions from 3D scene state and keeps only those whose answer can be recovered from the rendered pixels." |
| 0:40 | **Task Factory** | Set *Base scenes* to 3, keep the defaults, press **Create job and start**. Watch the progress bar move scene by scene | "Seed, scenes, complexity, cameras, task families and unobservable-evidence tasks are all configurable; the same seed rebuilds the same scenes. The job runs in its own process and resumes if stopped." |
| 1:30 | Task Factory, job panel | When it finishes (about a minute): candidates, accepted, rejected, observability rejections, **injected faults caught**, the integrity checks (all ✓) | "Every stored verdict was re-derived from disk; deliberately broken data was caught; the first scene was rebuilt from its seed and matched." |
| 2:00 | **Validation** (sidebar dataset: the new job, or *demo-warehouse*) | *Why was this candidate rejected?*: choose *ambiguous partial visibility* or *gap floor not visible* | "The simulator knows this answer exactly, but the deciding object is half hidden, so a model could not see it: the question is rejected instead of being given to a model with hidden information." |
| 2:40 | **Task Explorer** | Open an accepted task: image, question, options, the reference behind *Reveal*, the validation checks, and the model responses below | "A model receives only the image and the question with its options; the ground truth, masks and depth maps never leave the simulator." |
| 3:10 | **Evaluate** | Choose the new dataset, sample 20, model *Simulated oracle* and *Simulated A*, **Create job and start** (seconds). Point at the frozen protocol hash | "Every model in a job gets the same tasks under a protocol frozen before the first request. Claude runs here when an API key is configured, with a cost estimate first; the open-weight models need a GPU and run on Kaggle." |
| 3:30 | **Leaderboard** (sidebar: *demo-warehouse*, results *Claude Opus 5.5: live API run*), then **Task Explorer** on `task_00003` | A real model on a dataset generated minutes before: all 16 answerable tasks right, abstained on 4 of 5 unobservable ones; 4 of 21 without the image. `task_00003`: the supporting box is completely hidden and only 24% of T30 is visible, yet the reply is "the floor" (T30's base is 0.53 m up) | "Twenty-one tasks show that the pipeline works on a real model, not how good the model is: every cell is marked as too small to interpret. The interesting part is the one miss: it answered when the evidence was not in the picture." |
| 3:50 | **Leaderboard** and **Reliability** | Switch the sidebar to *VisiProbe v3* and the real results: recognition against reasoning, abstention on unobservable tasks, the first-option preference with the image withheld | "Ordinary accuracy hides this: one model abstains on 58 of 60 unobservable tasks, another on none; with the image withheld, wrong answers pile up on the first-listed option." |
| 4:30 | **Export** | Build the dataset archive; checksums verified; download | "A benchmark you can hand to another team: tasks, rejected candidates, images, annotations, validation and fault-injection reports, SHA256SUMS." |

If something cannot be run live (no time, a slow machine), select **demo-warehouse** in the sidebar: every page then
shows the precomputed demo job, and its evaluation is visibly labelled SIMULATED.

## Commands behind the pages

```bash
.venv/bin/visiprobe generate --config <workspace>/jobs/<job>/config.yaml --root <workspace>/datasets/<job>
```

```bash
.venv/bin/visiprobe selftest --config configs/sample.yaml --scenes 2
```

```bash
.venv/bin/python -m pytest tests/test_factory.py
```
