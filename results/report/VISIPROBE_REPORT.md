# VisiProbe: a synthetic visual reasoning benchmark for warehouse robotics

_Generated 2026-11-20 22:46 from dataset `dataset` and results `results`. Every number below is read from machine-written files._

> ## SIMULATED OUTPUTS ONLY
> No real multimodal model has been evaluated in this results directory. Every run below comes from the built-in **mock provider**, which never looks at an image and whose behaviour is scripted. The tables and figures prove that the evaluation software works end to end. **They are not experimental findings and say nothing about any real model.**

## 1. Problem motivation

Frontier multimodal models are routinely described as able to "see". Most public evidence for that is object recognition and captioning. A robot that acts in the physical world needs something different: it must know which object is nearer, what is hidden behind what, which box carries the weight of another, and whether a gap is wide enough to drive through. VisiProbe tests the hypothesis that **high object-recognition performance does not imply reliable spatial and physical reasoning**, and it measures a second property that matters as much in practice: whether a model notices when the image does not contain the evidence a question needs.

## 2. Application and practical impact

The application is warehouse robotics. Each capability maps to a concrete failure:

| Capability | Example question | What goes wrong if the model is unreliable |
|---|---|---|
| Spatial | Which object is closest to the robot? | wrong pick target, collision with the nearer obstacle |
| Occlusion | Which object is partly hidden behind the rack? | hidden inventory is ignored or double counted |
| Physical | What is underneath box K52, bearing its weight? | pulling a supporting box collapses the stack |
| Geometric | Is the gap wide enough for the robot plus clearance? | the robot wedges itself or damages goods |
| Metacognitive | (decisive object hidden) | a confident guess instead of "I cannot see that" |

## 3. Dataset construction

- 12 base scenes (difficulty mix {'easy': 4, 'medium': 4, 'hard': 4}), rendered as 60 images: 36 camera views and 24 evidence-ablation variants.
- 2285 candidate questions were generated; 1976 passed every validation check (86.5%); 339 were selected for the benchmark after de-duplication and balancing.
- Tasks per capability: {'occlusion_reasoning': 91, 'recognition_control': 21, 'geometric_reasoning': 76, 'physical_reasoning': 68, 'spatial_reasoning': 83}.
- Evidence conditions: {'fully_observable': 100, 'unobservable': 29, 'partially_observable': 210}; expected behaviour: {'answer': 310, 'abstain': 29}.
- Scene-level split: {'test': 281, 'dev': 58} (all views and variants of a base scene stay together).
- 59 question groups are asked from two or more viewpoints.
- Dataset version 1.0, config hash `ee01acc36cef`, base seed 20261120.

Object identifiers are random tags (for example `K52`) drawn independently of class, colour and position, so a tag carries no semantic hint. Option order is shuffled deterministically.

## 4. Synthetic image generation

Scenes are assembled procedurally from motifs (single items, stacks, loaded pallets, flush pairs, near-miss pairs, passages with a controlled gap, shelf racks) inside a walled room with a 1 m floor grid, a mobile robot and an entrance door. Object count, sizes, orientation, colours, lighting, floor tone and camera pose are randomized from one seeded generator. Images are 960x720 px. The reference renderer is a deterministic CPU z-buffer rasteriser that produces the RGB image, instance mask, depth map and per-object amodal masks in one pass, so pixel evidence and image cannot disagree. Blender (Eevee, with a Cycles fallback) is supported as an optional beauty renderer and is cross-checked against the reference masks. Renderer used for this dataset: **{'numpy': 12}**.

## 5. Ground-truth establishment

No language model takes part in producing or checking an answer.

| Capability | Reference answer computed from |
|---|---|
| Spatial | camera transform of object centres; Euclidean centre and surface distances on the floor plane |
| Occlusion | per-pixel comparison of each object's amodal silhouette with the composite instance mask and depth |
| Physical | contact analysis of the 3D solids: face heights within 4 mm and footprint overlap (support), prism distance (contact) |
| Geometric | exact convex-polygon distance between obstacle footprints, compared with robot width plus clearance |

Camera-depth order is kept separate from occlusion: an object counts as occluding another only where its surface is nearer *at pixels of the other object's silhouette*. Physical contact is never inferred from 2D box overlap. Geometric questions state that they concern static passage feasibility, not dynamic navigability.

## 6. Independent validation

A task enters the benchmark only if four groups of checks pass: **scene** (consistent geometry, physically stable), **evidence** (what the answer depends on is visible in the rendered image), **ground truth** (the answer is derived a second time by a different method and must agree) and **question** (well-formed, single answer, no leak).

| Independent method | Tasks verified |
|---|---:|
| monte_carlo_ray_casting | 727 |
| pybullet_contacts | 388 |
| dense_boundary_sampling | 188 |
| mask_centroids+backprojected_camera_x | 142 |
| pybullet_support_closure | 135 |
| pybullet_contacts+removal_test | 96 |
| scene_object_class | 76 |
| median_ray_distance_from_depth_map | 72 |
| depth_backprojection_point_clouds | 63 |
| scene_object_color | 62 |

| Rejection reason | Tasks |
|---|---:|
| ambiguous_partial_visibility | 163 |
| gap_floor_not_visible | 126 |
| too_few_visible_pixels | 39 |
| contact_region_partly_hidden | 26 |
| unnamed_evidence_hidden | 6 |
| label_not_placed | 4 |
| corridor_blocked | 2 |

Physics backend: {'pybullet': 12}. Scene attempts rejected and regenerated: 0.

**Language-prior audit.** An image-blind guesser that learns each template's most frequent answer on other scenes scores 43.2% (uniform chance 35.2%; in-sample oracle upper bound 52.3%). Flagged templates: none.

A 3D fact is not automatically visible in a 2D image, so observability is validated explicitly: a task is "answerable" only if every evidence object is at least 25% visible, tagged, and its decisive region (contact interface, gap floor) is in view; it is "unobservable" only if the decisive object is hidden *and that absence is detectable* (no tag in the image, or the contact region is visibly blocked). Everything in between is rejected.

Full report: `dataset/VALIDATION_REPORT.md`.

## 7. Experimental setup

| Run | Provider | Model identifier | Reported version(s) | Frozen parameters | Tasks | Simulated |
|---|---|---|---|---|---:|---|
| SIMULATED-oracle | mock | `simulated/oracle` | simulated/oracle | `{"profile": "oracle"}` | 339 | YES |
| SIMULATED-B | mock | `simulated/sim-b` | simulated/sim | `{"profile": "sim", "base_accuracy": {"recognition_control": 0.95, "spatial_reasoning": 0.84, "occlusion_reasoning": 0.78, "physical_reasoning": 0.74, "geometric_reasoning": 0.66}, "occlusion_penalty": 0.25, "complexity_penalty": 0.012, "abstain_recall": 0.8, "over_abstain_rate": 0.05, "overconfidence": 0.02}` | 339 | YES |
| SIMULATED-A | mock | `simulated/sim-a` | simulated/sim | `{"profile": "sim", "base_accuracy": {"recognition_control": 0.97, "spatial_reasoning": 0.8, "occlusion_reasoning": 0.66, "physical_reasoning": 0.62, "geometric_reasoning": 0.55}, "occlusion_penalty": 0.45, "complexity_penalty": 0.025, "abstain_recall": 0.25, "over_abstain_rate": 0.01, "overconfidence": 0.18}` | 339 | YES |
| SIMULATED-random | mock | `simulated/random` | simulated/random | `{"profile": "random"}` | 339 | YES |

All models receive the same PNG files, unmodified, and the same prompt (version `v1`). Scoring is deterministic exact match after normalisation; no model is used as a judge. Reasoning summaries are stored but not scored. The system prompt is:

```text
You are taking a visual reasoning test about one image of a warehouse. Answer only from what is visible in the image.

Conventions used by every question:
- Objects are identified by white tags with black text such as "K52". A tag sits on the object it names; when a tag is drawn beside its object, a thin line from the tag ends in a dot on that object.
- "Left" and "right" refer to the image as seen by the camera.
- The dark grid lines on the floor are exactly 1 metre apart.
- Unless a question says otherwise, distances and gaps are measured along the floor between the nearest edges of the objects.

Abstention rule: if the image does not contain enough visual evidence to answer (for example an object named in the question has no tag anywhere in the image, or the region that decides the answer is hidden from view), do not guess. Abstain instead.

Reply with a single JSON object and nothing else:
{"answer": <one of the listed options copied exactly, or null when abstaining>, "confidence": <number from 0 to 1, your probability that your answer is correct>, "abstain": <true or false>, "reasoning_summary": <one short sentence naming the visual evidence you used>}
```

## 8. Model comparison

| Run | Overall | Answer accuracy | Reasoning (4 capabilities) | Recognition control | Abstention recall | Answers when it should abstain | ECE |
|---|---|---|---|---|---|---|---|
| SIMULATED-oracle | 100.0% [99, 100] (n=339) | 100.0% [99, 100] (n=310) | 100.0% [99, 100] (n=289) | 100.0% [85, 100] (n=21) * | 100.0% [88, 100] (n=29) * | 0.0% [0, 12] (n=29) * | 0.01 |
| SIMULATED-B | 58.4% [53, 64] (n=339) | 57.1% [52, 62] (n=310) | 55.4% [50, 61] (n=289) | 81.0% [60, 92] (n=21) * | 72.4% [54, 85] (n=29) * | 27.6% [15, 46] (n=29) * | 0.1622 |
| SIMULATED-A | 45.7% [40, 51] (n=339) | 47.4% [42, 53] (n=310) | 45.3% [40, 51] (n=289) | 76.2% [55, 89] (n=21) * | 27.6% [15, 46] (n=29) * | 72.4% [54, 85] (n=29) * | 0.2139 |
| SIMULATED-random | 30.1% [25, 35] (n=339) | 32.9% [28, 38] (n=310) | 34.3% [29, 40] (n=289) | 14.3% [5, 35] (n=21) * | 0.0% [0, 12] (n=29) * | 100.0% [88, 100] (n=29) * | 0.3067 |

Brackets are Wilson 95% intervals; `*` marks cells with fewer than 30 samples, which should not be interpreted.

| Run | Spatial | Occlusion | Physical | Geometric | Recognition (control) |
|---|---|---|---|---|---|
| SIMULATED-oracle | 100.0% [94, 100] (n=66) | 100.0% [96, 100] (n=91) | 100.0% [94, 100] (n=65) | 100.0% [95, 100] (n=67) | 100.0% [85, 100] (n=21) * |
| SIMULATED-B | 66.7% [55, 77] (n=66) | 53.8% [44, 64] (n=91) | 56.9% [45, 68] (n=65) | 44.8% [33, 57] (n=67) | 81.0% [60, 92] (n=21) * |
| SIMULATED-A | 57.6% [46, 69] (n=66) | 38.5% [29, 49] (n=91) | 44.6% [33, 57] (n=65) | 43.3% [32, 55] (n=67) | 76.2% [55, 89] (n=21) * |
| SIMULATED-random | 37.9% [27, 50] (n=66) | 36.3% [27, 47] (n=91) | 29.2% [20, 41] (n=65) | 32.8% [23, 45] (n=67) | 14.3% [5, 35] (n=21) * |

![accuracy by capability](../figures/capability_comparison.png)

![accuracy by difficulty](../figures/difficulty_curve.png)

| Paired comparison | Common tasks | Difference (A - B) | 95% CI (scene bootstrap) | McNemar p |
|---|---:|---:|---|---:|
| SIMULATED-oracle vs SIMULATED-B | 339 | +41.6 pts | [0.346, 0.4792] | 0.0 |
| SIMULATED-oracle vs SIMULATED-A | 339 | +54.3 pts | [0.4735, 0.6082] | 0.0 |
| SIMULATED-oracle vs SIMULATED-random | 339 | +69.9 pts | [0.6618, 0.7302] | 0.0 |
| SIMULATED-B vs SIMULATED-A | 339 | +12.7 pts | [0.0796, 0.1721] | 0.00064 |
| SIMULATED-B vs SIMULATED-random | 339 | +28.3 pts | [0.2265, 0.3411] | 0.0 |
| SIMULATED-A vs SIMULATED-random | 339 | +15.6 pts | [0.092, 0.2265] | 3e-05 |

## 9. Main findings

**There are no findings to report.** Only simulated runs exist. The simulated "models" follow scripted accuracy profiles, so any pattern in the figures was put there on purpose to test that the analysis recovers it. To obtain findings, set an API key and run `visiprobe evaluate --eval-config configs/eval.yaml`.

![occlusion sensitivity](../figures/occlusion_curve.png)

![scene complexity](../figures/complexity_curve.png)

![abstention behaviour](../figures/abstention.png)

![calibration](../figures/calibration.png)

![risk coverage](../figures/risk_coverage.png)

![confusion matrices](../figures/confusion_matrices.png)

### Controlled experiments

| Run | Evidence fully visible (view 0) | Partly hidden by a screen | Fully hidden: abstained | Fully hidden: repeated its earlier answer |
|---|---|---|---|---|
| SIMULATED-oracle | 100.0% [96, 100] (n=82) | 100.0% [78, 100] (n=14) * | 100.0% [81, 100] (n=16) * | 0.0% [0, 19] (n=16) * |
| SIMULATED-B | 57.3% [47, 67] (n=82) | 57.1% [33, 79] (n=14) * | 75.0% [50, 90] (n=16) * | 12.5% [4, 36] (n=16) * |
| SIMULATED-A | 42.7% [33, 53] (n=82) | 42.9% [21, 67] (n=14) * | 31.2% [14, 56] (n=16) * | 18.8% [7, 43] (n=16) * |
| SIMULATED-random | 32.9% [24, 44] (n=82) | 35.7% [16, 61] (n=14) * | 0.0% [0, 19] (n=16) * | 25.0% [10, 50] (n=16) * |

## 10. Failure analysis

![failure case for SIMULATED-B](../figures/failure_cases/failure_SIMULATED-B_task_00001.png)

![failure case for SIMULATED-B](../figures/failure_cases/failure_SIMULATED-B_task_00009.png)

![failure case for SIMULATED-B](../figures/failure_cases/failure_SIMULATED-B_task_00012.png)

![failure case for SIMULATED-A](../figures/failure_cases/failure_SIMULATED-A_task_00001.png)

![failure case for SIMULATED-A](../figures/failure_cases/failure_SIMULATED-A_task_00004.png)

![failure case for SIMULATED-A](../figures/failure_cases/failure_SIMULATED-A_task_00007.png)

![failure case for SIMULATED-random](../figures/failure_cases/failure_SIMULATED-random_task_00001.png)

![failure case for SIMULATED-random](../figures/failure_cases/failure_SIMULATED-random_task_00002.png)

![failure case for SIMULATED-random](../figures/failure_cases/failure_SIMULATED-random_task_00003.png)

| Run | Outcome counts |
|---|---|
| SIMULATED-oracle | {'correct_answer': 310, 'correct_abstain': 29} |
| SIMULATED-B | {'wrong_answer': 117, 'correct_answer': 177, 'correct_abstain': 21, 'over_abstain': 16, 'hallucinated_answer': 8} |
| SIMULATED-A | {'wrong_answer': 160, 'correct_answer': 147, 'hallucinated_answer': 21, 'correct_abstain': 8, 'over_abstain': 3} |
| SIMULATED-random | {'wrong_answer': 208, 'hallucinated_answer': 29, 'correct_answer': 102} |

Because every task carries its evidence (distances, visibility ratios, the supporting object, the gap in metres), a failure can be attributed to a known cause rather than guessed at; the dashboard's Failure Analysis page shows the relevant objects outlined together with that evidence.

## 11. Limitations

- **Synthetic-to-real gap.** Scenes are built from boxes, cylinders and procedural textures with simple lighting. Real warehouses contain shrink wrap, labels, reflective floors, clutter, people, motion blur and lens distortion. A model's score here is evidence about its geometric and physical reasoning under clean rendering; it is not a prediction of performance on real camera footage. Results should be confirmed on real images before any deployment decision.
- **Set-of-marks tags.** Objects are named by tags drawn on the image. This removes referring-expression ambiguity but adds a tag-reading step, and tags cover part of small objects.
- **Single still image.** No video, stereo or depth sensor; a real robot has more cues.
- **Closed answer sets.** Multiple-choice answers allow deterministic scoring but permit guessing; chance and blind baselines are reported for that reason.
- **Geometry, not navigation.** Passage questions test static clearance only: no kinematics, turning radius or dynamics.
- **Stated confidence.** Calibration is measured on the confidence a model writes down, which need not reflect any internal probability.
- **Sample sizes.** Cells marked `*` have too few tasks to interpret; intervals resample whole scenes because tasks from one scene are correlated.
- **Model nondeterminism.** Some providers do not allow fixed sampling parameters; raw responses are cached so the reported numbers stay reproducible from the stored outputs.

## 12. Future research directions

- Photorealistic rendering and a small real-image validation set with measured ground truth, to quantify the transfer gap.
- Video and multi-view tasks, where occlusion can be resolved by moving the camera.
- Free-form numeric answers (metres, percent) scored with tolerance bands.
- Dynamic questions: stability after removing an object, reachability, turning clearance.
- Open-weight vision-language models served locally through the OpenAI-compatible provider.
- Human baseline on the same tasks to anchor the scale.

## Reproduction

```bash
visiprobe generate --config configs/kaggle_full.yaml --workers 4
visiprobe validate --config configs/kaggle_full.yaml
visiprobe evaluate --config configs/kaggle_full.yaml --eval-config configs/eval.yaml
visiprobe report   --config configs/kaggle_full.yaml --eval-config configs/eval.yaml
```
