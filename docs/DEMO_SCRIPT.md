# VisiProbe: live demo script (about four minutes)

> **Superseded by [`DEMO.md`](DEMO.md).** This is the script of the first version (one model, the earlier dashboard
> pages, 204 tests). It is kept as a record and is not current.

## Before you start

```bash
cd VisiProbe
.venv/bin/visiprobe smoke                                    # confirm the environment works (10 s)
.venv/bin/visiprobe dashboard --config configs/sample.yaml   # leave running; open http://localhost:8501
```

Have a second terminal open in the same folder. Open the dashboard's Scene Generator page once beforehand so the first
live generation is warm. If you have API keys, export them and use the real-model commands shown as alternatives.

If anything fails on stage, every step has a stored artefact: `docs/logs/` holds the terminal output of each command
and `results/demo/` holds the demo panels.

---

## 0:00 – 0:25  The claim

> "Recognising that this is a box tells a robot nothing about what the box rests on, what is hidden behind it, or
> whether the robot fits past it. VisiProbe measures those things, with answers computed from geometry rather than
> written by people or by another model."

Show the **Overview** page: scenes, images, validated questions, and the split by capability.

## 0:25 – 1:15  A new scene, live

Go to **Scene Generator**. Type a seed the audience picks, choose *hard*, press **Generate scene**.

While it runs (about 8 seconds):

> "This is not loading a file. It is building a scene, checking it in a physics engine, rendering five views, deriving
> ground truth and validating close to 200 candidate questions."

When it appears:

- Point at the tags: "Random identifiers, so the name tells the model nothing."
- Click **Instance segmentation**, then **Depth map**: "These come from the same render pass as the image."
- Switch the view to **evidence ablation: fully hidden**: "Same scene, with one screen added in front of one object."
- Scroll to the questions: "Each has its reference answer, the method that produced it, and whether it survived
  validation. This one was rejected, and here is why."

## 1:15 – 2:05  The whole workflow in one command

In the terminal:

```bash
.venv/bin/visiprobe demo --config configs/sample.yaml --index 7
# with a key:  .venv/bin/visiprobe demo --config configs/sample.yaml --index 7 --eval-config configs/eval.yaml --model claude-opus-5-5
```

Read the numbered stages as they print: generate, render, ground truth, questions, reference answer, independent
validation, model answer, verdict.

> "Stage six is the one to watch. The answer was computed from contact geometry and then re-derived by the physics
> engine. They have to agree or the question is thrown away."

Open `results/demo/s0007_v0_in_contact.png`: the two objects are outlined, with question, reference and model answer.

If you are using the simulated oracle, say so: "This run uses a simulated model to show the plumbing."

## 2:05 – 2:50  Why you can trust the answers

Open the **Validation Report** page.

- Tiles: candidates, passed, rejected.
- Rejection chart: "The top reason is evidence that is neither clearly visible nor clearly hidden. We reject those
  rather than argue about them."
- Fault-injection table:

> "We broke the data on purpose: wrong answers, floating boxes, erased masks, images that no longer match the scene.
> The validator caught all of them and rejected none of the clean tasks. The first time we ran this it missed
> two-thirds of the stale images, so we added a check. That is what this table is for."

Optional, in the terminal: `.venv/bin/visiprobe validate --config configs/sample.yaml` ("339 of 339 verdicts
reproduced from the files on disk").

## 2:50 – 3:40  What a model's results look like

**Model Leaderboard**, then **Failure Analysis**.

With real runs:

- Recognition control versus reasoning accuracy, and the gap with its interval.
- Accuracy by capability, then the occlusion curve.
- One failure: the image with the relevant objects outlined, the model's answer, and the ground-truth reason, for example
  ("the gap is 0.61 m; the robot needs 0.82 m").
- Experiment 4: how often the model abstains after the evidence is hidden, and how often it repeats its old answer.

Select `results_real` in the sidebar to show the pilot (one real model, 300 held-out tasks). Say that it is a
pilot: one model, one run per task. With a simulated results folder selected instead, point at the banner and say
that those numbers demonstrate the pipeline and are not findings.

## 3:40 – 4:00  Close

> "Deterministic, CPU-only, reproducible from a seed, 204 tests, under an hour to build the full 150-scene
> benchmark. The open question it answers is the one that matters for putting these models on robots: when they are
> wrong about the physical world, do they know?"

---

## Likely questions

**Why not use Blender for everything?** Ground truth has to match the image pixel for pixel on any machine. One
deterministic rasteriser guarantees that. Blender is supported as a renderer and is accepted only when its
silhouettes match the reference masks; we measured 99.98% agreement.

**How do you know the questions are fair?** Three ways: margins (near-ties are not asked), observability checks (the
evidence must be visible), and the prior audit. A guesser that never sees the image scores 39.0% against 35.6% for
chance on the full build. Our first build was ten points above chance on that test, which is why answers are now
balanced at selection time.

**Is a synthetic result meaningful for real warehouses?** It isolates reasoning from the noise of real imagery, which
is its value and its limit. A real-image validation set is the next step before any deployment claim.

**What does a full run cost?** Compute is negligible. API cost is one request per task per model; start with
`--max-tasks 50` and read the token totals from the run manifest.

**Could a model have memorised the benchmark?** Scenes come from a seed. Change the base seed and you have a new
benchmark with the same statistics.
