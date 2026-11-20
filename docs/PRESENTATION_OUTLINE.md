# VisiProbe: hackathon presentation outline

Ten slides, about eight minutes, followed by the live demo in `DEMO_SCRIPT.md`. Numbers come from the full 150-scene
build on Kaggle unless marked *(sample)*, which means the 12-scene dataset in this repository. One real model has
been evaluated in a 300-task pilot (`claude-opus-5-5`, 2026-11-21); slide 9 says what to show and what not to claim.

## 1. Title

**VisiProbe: can a model that recognises a box tell what the box is resting on?**
A synthetic visual reasoning benchmark for frontier multimodal models, built for warehouse robotics.

## 2. The problem

- Multimodal models are judged mostly on recognition and captioning.
- A robot needs four other things from an image: where things are, what hides what, what supports what, what fits where.
- And a fifth: knowing when the image does not show enough to answer.
- Hypothesis: *high recognition performance does not imply reliable spatial and physical reasoning.*

Visual: one scene, with the easy question ("what kind of object is K52?") next to the hard one ("what is K52 resting on?").

## 3. Why warehouse robotics

| If the model gets this wrong | The robot |
|---|---|
| nearest object | picks the wrong item or hits the nearer one |
| what is hidden | ignores or double-counts inventory |
| what supports what | pulls a box and the stack falls |
| is the gap wide enough | wedges itself or damages goods |
| "I can't see that" | acts on a confident guess |

## 4. The pipeline in one picture

seed → procedural 3D scene → physics check → render (image + mask + depth + amodal masks) → geometry-derived answers →
rule-based questions → independent validation → model evaluation → metrics, report, dashboard.

Say: no language model writes or checks a single answer. Everything is CPU-only and deterministic.

## 5. Where the answers come from

| Capability | Computed from |
|---|---|
| Spatial | camera transform, Euclidean distances |
| Occlusion | per-pixel amodal-versus-visible masks and depth |
| Physical | 3D contact geometry, verified in PyBullet |
| Geometric | exact polygon distances versus robot width plus clearance |

Three distinctions worth saying aloud: nearer is not occluding; overlapping in the image is not touching; a wide enough
gap is not a navigable route.

## 6. Validity: the part we spent the most effort on

- Each answer is derived twice by different methods: geometry versus depth point clouds, rasteriser versus ray
  casting, analytic contact versus the physics solver.
- A 3D fact is not automatically visible in 2D, so visibility of the evidence is checked for every task.
- 28,771 candidate questions → 24,535 passed every check → 4,065 in the benchmark. The rejected ones are kept, with reasons.
- One rejected example worth telling: "which object is closest to the robot?" where a screen hid half the robot. The
  3D answer was a box 0.80 m away, but from the visible pixels a barrel looked closer. Correct in the simulator, not
  recoverable from the image, so the validator threw it out.
- **We tested the validator itself.** We broke the data on purpose: wrong answers, floating objects, interpenetration,
  erased masks, stale images. 646 injected faults, 646 caught, 0 false alarms on 449 clean tasks *(sample)*.
- The first run of that test caught only 2 of 6 stale images. We added a check and it now catches all of them.
- **We audited ourselves for answer priors and failed the first time.** A guesser that never sees the image was about
  ten points above chance. After rebalancing it is 3.4 points above chance (39.0% against 35.6%).

Visual: the fault-injection table.

## 7. Meaningful variation

- Three difficulty levels: 4–6, 7–10, 11–15 items; racks, occluders and look-alike objects at the hard end.
- Three cameras per scene, including a low robot-eye view. The same question is asked from each.
- Evidence ablation: a screen slides in front of the decisive object, leaving it 75 / 50 / 30 / 0% visible.
- Appearance and tags are randomised independently of the answers. Splits are scene-level.

Visual: the same scene from camera 0, with a partial screen, with a full screen.

## 8. Metacognition

- Every task is labelled fully observable, partially observable or unobservable.
- Unobservable tasks expect abstention, but only when the missing evidence is *detectable* in the image.
- Measured: abstention precision and recall, answers given when it should abstain, confident wrong answers,
  calibration error, risk–coverage.

Visual: the paired example. Answerable in view 0; the same question after the screen hides the robot.

## 9. Results

**The pilot (one model, 300 held-out tasks, frozen protocol):**

- Recognition control 40 of 40. Reasoning 181 of 200: spatial 50/50, physical 49/50, occlusion 46/50, geometric 36/50.
- Primary analysis, chance-corrected recognition minus reasoning: +0.15, 95% interval +0.10 to +0.22. The hypothesis
  is supported for this model on this subset, and almost all of the difference is geometric clearance.
- The clearance errors point one way: gaps judged narrower than they are (post hoc observation).
- Abstained on 58 of 60 unobservable tasks. Say what that measures: noticing that a named tag is missing.
- With the image withheld: 75 of 240, no better than guessing. The scores come from the image.
- Show two failure panels: a passage judged too narrow, and the failure to abstain where the model noted the
  missing tag and answered anyway.

**Say the limits out loud:** one model, one run per task, a recognition control at ceiling, no human baseline, no
second model to compare with. Do not present the simulated runs as model behaviour, and do not generalise from the
pilot to other models or to real footage.

## 10. Engineering judgement, limits, next steps

- One deterministic rasteriser is the single source of pixels and truth. Blender is optional and accepted only when
  its silhouettes match (≥ 99.98% agreement measured).
- 150 scenes build in under an hour on four CPU cores, no GPU, no training. API calls are the only cost.
- The same seeds give identical masks, depth maps and questions on a Mac and on Kaggle.
- Limits: synthetic-to-real gap; tags; closed answer sets; a single still image; a residual answer prior of 3.4 points.
- Next: a small real-image validation set with measured ground truth, video and multi-view tasks, a human baseline.

Close with the hypothesis again and whatever the evidence so far supports.
