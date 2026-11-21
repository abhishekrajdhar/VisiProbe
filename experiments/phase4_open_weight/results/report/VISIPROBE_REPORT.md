# VisiProbe: a synthetic visual reasoning benchmark for warehouse robotics

_Generated 2026-11-21 15:58 from dataset `dataset_v3` and results `experiments/phase4_open_weight/results`. Every number below is read from machine-written files._

> **Real model results (hosted API or local inference; not simulated):** qwen2.5-vl-7b-instruct (300 tasks, test split, subset `test_pilot_300_seed7`), gemma-3-4b-it-unquantized (300 tasks, test split, subset `test_pilot_300_seed7`), gemma-3-4b-it (300 tasks, test split, subset `test_pilot_300_seed7`). 

## Research questions and hypotheses

- **RQ1.** Do models that recognise objects reliably also reason reliably about space, occlusion, physical support and clearance in the same images? *H1 (primary, pre-specified):* accuracy on the recognition control exceeds accuracy on the four reasoning capabilities, after correcting both for chance.
- **RQ2.** When the image does not contain the evidence a question needs, do models say so? *H2:* models answer a substantial share of unobservable tasks instead of abstaining. In this benchmark almost all unobservable tasks are ones where a named object has no tag in the image, and the prompt names that case, so H2 concerns *instructed detection of a missing referent*, not uncertainty awareness in general.
- **RQ3.** How does accuracy change with occlusion, scene size, viewpoint and difficulty level? Exploratory; differences are associations inside a synthetic benchmark, not causal effects.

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

- 150 base scenes (difficulty mix {'easy': 50, 'medium': 50, 'hard': 50}), rendered as 745 images: 450 camera views and 295 evidence-ablation variants.
- 28771 candidate questions were generated; 24535 passed every validation check (85.3%); 4065 were selected for the benchmark after de-duplication and balancing.
- Tasks per capability: {'occlusion_reasoning': 1064, 'recognition_control': 261, 'geometric_reasoning': 888, 'physical_reasoning': 892, 'spatial_reasoning': 960}.
- Evidence conditions: {'fully_observable': 1009, 'unobservable': 399, 'partially_observable': 2657}; expected behaviour: {'answer': 3666, 'abstain': 399}.
- Scene-level split: {'test': 3244, 'dev': 821} (all views and variants of a base scene stay together).
- 720 question groups are asked from two or more viewpoints.
- Dataset version 1.0, config hash `ee01acc36cef`, base seed 20261120.

Object identifiers are random tags (for example `K52`) drawn independently of class, colour and position, so a tag carries no semantic hint. Option order is shuffled deterministically.

## 4. Synthetic image generation

Scenes are assembled procedurally from motifs (single items, stacks, loaded pallets, flush pairs, near-miss pairs, passages with a controlled gap, shelf racks) inside a walled room with a 1 m floor grid, a mobile robot and an entrance door. Object count, sizes, orientation, colours, lighting, floor tone and camera pose are randomized from one seeded generator. Images are 960x720 px. The reference renderer is a deterministic CPU z-buffer rasteriser that produces the RGB image, instance mask, depth map and per-object amodal masks in one pass, so pixel evidence and image cannot disagree. Blender (Eevee, with a Cycles fallback) is supported as an optional beauty renderer and is cross-checked against the reference masks. Renderer used for this dataset: **{'numpy': 150}**.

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
| monte_carlo_ray_casting | 8723 |
| pybullet_contacts | 4935 |
| dense_boundary_sampling | 2330 |
| pybullet_support_closure | 1805 |
| mask_centroids+backprojected_camera_x | 1778 |
| pybullet_contacts+removal_test | 1235 |
| scene_object_class | 934 |
| median_ray_distance_from_depth_map | 893 |
| scene_object_color | 790 |
| depth_backprojection_point_clouds | 733 |

| Rejection reason | Tasks |
|---|---:|
| ambiguous_partial_visibility | 2367 |
| gap_floor_not_visible | 1462 |
| too_few_visible_pixels | 343 |
| contact_region_partly_hidden | 325 |
| corridor_blocked | 108 |
| unnamed_evidence_hidden | 85 |
| label_not_placed | 55 |
| visibility_not_reproducible | 33 |
| tag_covers_object | 21 |
| contact_interface_not_visible | 7 |
| independent_answer_disagrees | 1 |
| hidden_object_has_tag | 1 |

Physics backend: {'pybullet': 150}. Scene attempts rejected and regenerated: 0.

**Language-prior audit.** An image-blind guesser that learns each template's most frequent answer on other scenes scores 39.0% (uniform chance 35.6%; in-sample oracle upper bound 42.3%). Flagged templates: none.

A 3D fact is not automatically visible in a 2D image, so observability is validated explicitly: a task is "answerable" only if every evidence object is at least 25% visible, tagged, and its decisive region (contact interface, gap floor) is in view; it is "unobservable" only if the decisive object is hidden *and that absence is detectable* (no tag in the image, or the contact region is visibly blocked). Everything in between is rejected.

Full report: `dataset_v3/VALIDATION_REPORT.md`.

## 7. Experimental setup

| Run | Provider | Model identifier | Reported version(s) | Frozen parameters | Tasks | Simulated |
|---|---|---|---|---|---:|---|
| qwen2.5-vl-7b-instruct | hf_local | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | `{"revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5", "model_class": "Qwen2_5_VLForConditionalGeneration", "dtype": "bfloat16", "quantization": {"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "bfloat16", "llm_int8_skip_modules": ["visual", "lm_head"]}, "max_new_tokens": 512}` | 300 | no |
| gemma-3-4b-it-unquantized | hf_local | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | `{"revision": "093f9f388b31de276ce2de164bdc2081324b9767", "model_class": "Gemma3ForConditionalGeneration", "dtype": "bfloat16", "max_new_tokens": 512}` | 300 | no |
| gemma-3-4b-it | hf_local | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | `{"revision": "093f9f388b31de276ce2de164bdc2081324b9767", "model_class": "Gemma3ForConditionalGeneration", "dtype": "float32", "quantization": {"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "float32"}, "max_new_tokens": 512}` | 300 | no |
| gemma-3-4b-it-unquantized__blind | hf_local | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | `{"revision": "093f9f388b31de276ce2de164bdc2081324b9767", "model_class": "Gemma3ForConditionalGeneration", "dtype": "bfloat16", "max_new_tokens": 512}` | 300 | no |
| gemma-3-4b-it__blind | hf_local | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | `{"revision": "093f9f388b31de276ce2de164bdc2081324b9767", "model_class": "Gemma3ForConditionalGeneration", "dtype": "float32", "quantization": {"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "float32"}, "max_new_tokens": 512}` | 300 | no |
| qwen2.5-vl-7b-instruct__blind | hf_local | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | `{"revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5", "model_class": "Qwen2_5_VLForConditionalGeneration", "dtype": "bfloat16", "quantization": {"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "bfloat16", "llm_int8_skip_modules": ["visual", "lm_head"]}, "max_new_tokens": 512}` | 300 | no |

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
| qwen2.5-vl-7b-instruct | 54.0% [48, 60] (n=300) | 48.8% [42, 55] (n=240) | 42.0% [35, 49] (n=200) | 82.5% [68, 91] (n=40) | 75.0% [63, 84] (n=60) | 25.0% [16, 37] (n=60) | 0.3568 |
| gemma-3-4b-it-unquantized | 38.7% [33, 44] (n=300) | 47.9% [42, 54] (n=240) | 45.0% [38, 52] (n=200) | 62.5% [47, 76] (n=40) | 1.7% [0, 9] (n=60) | 98.3% [91, 100] (n=60) | 0.58 |
| gemma-3-4b-it | 33.7% [29, 39] (n=300) | 42.1% [36, 48] (n=240) | 38.5% [32, 45] (n=200) | 60.0% [45, 74] (n=40) | 0.0% [0, 6] (n=60) | 100.0% [94, 100] (n=60) | 0.6202 |

Brackets are Wilson 95% intervals; `*` marks cells with fewer than 30 samples, which should not be interpreted.

| Run | Spatial | Occlusion | Physical | Geometric | Recognition (control) |
|---|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 62.0% [48, 74] (n=50) | 24.0% [14, 37] (n=50) | 52.0% [39, 65] (n=50) | 30.0% [19, 44] (n=50) | 82.5% [68, 91] (n=40) |
| gemma-3-4b-it-unquantized | 56.0% [42, 69] (n=50) | 38.0% [26, 52] (n=50) | 32.0% [21, 46] (n=50) | 54.0% [40, 67] (n=50) | 62.5% [47, 76] (n=40) |
| gemma-3-4b-it | 58.0% [44, 71] (n=50) | 14.0% [7, 26] (n=50) | 36.0% [24, 50] (n=50) | 46.0% [33, 60] (n=50) | 60.0% [45, 74] (n=40) |

![accuracy by capability](../figures/capability_comparison.png)

![accuracy by difficulty](../figures/difficulty_curve.png)

| Paired comparison | Common tasks | Difference (A - B) | 95% CI (scene bootstrap) | McNemar p |
|---|---:|---:|---|---:|
| qwen2.5-vl-7b-instruct vs gemma-3-4b-it-unquantized | 300 | +15.3 pts | [+7.8, +23.0] | 0.00026 |
| qwen2.5-vl-7b-instruct vs gemma-3-4b-it | 300 | +20.3 pts | [+12.4, +28.2] | 0.0 |
| gemma-3-4b-it-unquantized vs gemma-3-4b-it | 300 | +5.0 pts | [+1.1, +8.9] | 0.02753 |

**Blind control (image withheld):**

| Run | Answer accuracy without the image |
|---|---|
| gemma-3-4b-it-unquantized__blind | 41.2% [35, 48] (n=240) |
| gemma-3-4b-it__blind | 35.8% [30, 42] (n=240) |
| qwen2.5-vl-7b-instruct__blind | 8.8% [6, 13] (n=240) |

## 9. Main findings

### qwen2.5-vl-7b-instruct

- Recognition control 82.5% [68, 91] (n=40) vs. reasoning 42.0% [35, 49] (n=200): raw gap +40.5 points, scene-bootstrap 95% CI [+26.4, +53.2]. Raw accuracies are not on one scale; the pre-specified test of H1 is the chance-corrected difference in section 13.
- Weakest capability: Occlusion 24.0% [14, 37] (n=50); strongest: Spatial 62.0% [48, 74] (n=50).
- Occlusion sensitivity: accuracy changes by -0.0653 per unit of evidence visibility (95% CI [-0.3696, 0.2339]); the interval includes zero, so no dependence on visibility is detectable at this sample size.
- When the decisive evidence is hidden it abstains in 75.0% [63, 84] (n=60) of cases and answers anyway in 25.0% [16, 37] (n=60); it abstains needlessly on 16.2% [12, 21] (n=240) of answerable tasks. Almost all unobservable tasks name an object that has no tag in the image, a case the prompt describes, so this measures instructed detection of a missing referent (section 14).
- Stated confidence: ECE 0.3568, mean confidence 0.9061 vs. accuracy when answering 0.5493 (n=213).
- Camera variation: the evaluated subset contains no question asked from more than one camera, so viewpoint consistency was not measured. Accuracy by view (section 14) compares different questions.

### gemma-3-4b-it-unquantized

- Recognition control 62.5% [47, 76] (n=40) vs. reasoning 45.0% [38, 52] (n=200): raw gap +17.5 points, scene-bootstrap 95% CI [-0.1, +34.2]. Raw accuracies are not on one scale; the pre-specified test of H1 is the chance-corrected difference in section 13.
- Weakest capability: Physical 32.0% [21, 46] (n=50); strongest: Spatial 56.0% [42, 69] (n=50).
- Occlusion sensitivity: accuracy changes by -0.0008 per unit of evidence visibility (95% CI [-0.2713, 0.2706]); the interval includes zero, so no dependence on visibility is detectable at this sample size.
- When the decisive evidence is hidden it abstains in 1.7% [0, 9] (n=60) of cases and answers anyway in 98.3% [91, 100] (n=60); it abstains needlessly on 0.0% [0, 2] (n=240) of answerable tasks. Almost all unobservable tasks name an object that has no tag in the image, a case the prompt describes, so this measures instructed detection of a missing referent (section 14).
- Stated confidence: ECE 0.58, mean confidence 0.9659 vs. accuracy when answering 0.3859 (n=298).
- Camera variation: the evaluated subset contains no question asked from more than one camera, so viewpoint consistency was not measured. Accuracy by view (section 14) compares different questions.

### gemma-3-4b-it

- Recognition control 60.0% [45, 74] (n=40) vs. reasoning 38.5% [32, 45] (n=200): raw gap +21.5 points, scene-bootstrap 95% CI [+4.2, +38.5]. Raw accuracies are not on one scale; the pre-specified test of H1 is the chance-corrected difference in section 13.
- Weakest capability: Occlusion 14.0% [7, 26] (n=50); strongest: Spatial 58.0% [44, 71] (n=50).
- Occlusion sensitivity: accuracy changes by -0.2755 per unit of evidence visibility (95% CI [-0.5495, -0.0096]).
- When the decisive evidence is hidden it abstains in 0.0% [0, 6] (n=60) of cases and answers anyway in 100.0% [94, 100] (n=60); it abstains needlessly on 0.0% [0, 2] (n=240) of answerable tasks. Almost all unobservable tasks name an object that has no tag in the image, a case the prompt describes, so this measures instructed detection of a missing referent (section 14).
- Stated confidence: ECE 0.6202, mean confidence 0.9568 vs. accuracy when answering 0.3367 (n=300).
- Camera variation: the evaluated subset contains no question asked from more than one camera, so viewpoint consistency was not measured. Accuracy by view (section 14) compares different questions.

![occlusion sensitivity](../figures/occlusion_curve.png)

![scene complexity](../figures/complexity_curve.png)

![abstention behaviour](../figures/abstention.png)

![calibration](../figures/calibration.png)

![risk coverage](../figures/risk_coverage.png)

![confusion matrices](../figures/confusion_matrices.png)

### Controlled experiments

| Run | Evidence fully visible (view 0) | Partly hidden by a screen | Fully hidden: abstained | Fully hidden: repeated its earlier answer |
|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 46.5% [36, 57] (n=86) | 43.3% [27, 61] (n=30) | 79.5% [64, 89] (n=39) | 15.4% [7, 30] (n=39) |
| gemma-3-4b-it-unquantized | 46.5% [36, 57] (n=86) | 60.0% [42, 75] (n=30) | 0.0% [0, 9] (n=39) | 74.4% [59, 85] (n=39) |
| gemma-3-4b-it | 41.9% [32, 52] (n=86) | 60.0% [42, 75] (n=30) | 0.0% [0, 9] (n=39) | 76.9% [62, 87] (n=39) |

## 10. Failure analysis

![failure case for qwen2.5-vl-7b-instruct](../figures/failure_cases/failure_qwen2.5-vl-7b-instruct_task_00029.png)

![failure case for qwen2.5-vl-7b-instruct](../figures/failure_cases/failure_qwen2.5-vl-7b-instruct_task_00057.png)

![failure case for qwen2.5-vl-7b-instruct](../figures/failure_cases/failure_qwen2.5-vl-7b-instruct_task_00204.png)

![failure case for gemma-3-4b-it-unquantized](../figures/failure_cases/failure_gemma-3-4b-it-unquantized_task_00002.png)

![failure case for gemma-3-4b-it-unquantized](../figures/failure_cases/failure_gemma-3-4b-it-unquantized_task_00057.png)

![failure case for gemma-3-4b-it-unquantized](../figures/failure_cases/failure_gemma-3-4b-it-unquantized_task_00200.png)

![failure case for gemma-3-4b-it](../figures/failure_cases/failure_gemma-3-4b-it_task_00029.png)

![failure case for gemma-3-4b-it](../figures/failure_cases/failure_gemma-3-4b-it_task_00057.png)

![failure case for gemma-3-4b-it](../figures/failure_cases/failure_gemma-3-4b-it_task_00200.png)

| Run | Outcome counts |
|---|---|
| qwen2.5-vl-7b-instruct | {'correct_answer': 117, 'wrong_answer': 84, 'hallucinated_answer': 12, 'over_abstain': 39, 'correct_abstain': 45, 'invalid': 3} |
| gemma-3-4b-it-unquantized | {'wrong_answer': 124, 'correct_answer': 115, 'hallucinated_answer': 59, 'correct_abstain': 1, 'invalid': 1} |
| gemma-3-4b-it | {'correct_answer': 101, 'wrong_answer': 139, 'hallucinated_answer': 60} |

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

## 13. Recognition versus reasoning, corrected for chance

Capabilities differ in how many options their questions offer (2 to 5), so raw accuracies are not on one scale. Chance-corrected accuracy is (accuracy - chance) / (1 - chance); 0 is guessing, 1 is perfect.

### Primary analysis (pre-specified)

Chance-corrected accuracy on the recognition control minus chance-corrected accuracy on the four reasoning capabilities pooled, answerable and scored tasks only. H1 is directional, so it is supported for a run only if the whole 95% interval lies above zero. The design-weighted column re-weights the frozen subset to the proportions of the full test split and is a sensitivity check, not a second test.

| Run | Recognition control | Reasoning, pooled | Difference | 95% CI | Interval above zero | Design-weighted difference | 95% CI |
|---|---|---|---:|---|---|---:|---|
| qwen2.5-vl-7b-instruct | 0.77 (acc 82%, chance 25%, n=40) | 0.06 (acc 42%, chance 38%, n=200) | +0.71 | [+0.50, +0.89] | yes | +0.72 | [+0.52, +0.91] |
| gemma-3-4b-it-unquantized | 0.50 (acc 62%, chance 25%, n=40) | 0.11 (acc 45%, chance 38%, n=200) | +0.39 | [+0.15, +0.62] | yes | +0.40 | [+0.16, +0.63] |
| gemma-3-4b-it | 0.47 (acc 60%, chance 25%, n=40) | 0.00 (acc 38%, chance 38%, n=200) | +0.46 | [+0.22, +0.70] | yes | +0.49 | [+0.26, +0.73] |

A difference above zero says that these recognition questions were answered more reliably than these reasoning questions once guessing is removed. The recognition control is easy by construction (type or colour of a tagged object), so the difference does not by itself locate a deficit in a model, and it says nothing about tasks outside this benchmark.

### By capability (exploratory)

| Run | Recognition control | Reasoning | Spatial | Occlusion | Physical | Geometric |
|---|---|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 0.77 (acc 82%, chance 25%, n=40) | 0.06 (acc 42%, chance 38%, n=200) | 0.39 (acc 62%, chance 37%, n=50) | -0.12 (acc 24%, chance 32%, n=50) | 0.19 (acc 52%, chance 40%, n=50) | -0.24 (acc 30%, chance 44%, n=50) |
| gemma-3-4b-it-unquantized | 0.50 (acc 62%, chance 25%, n=40) | 0.11 (acc 45%, chance 38%, n=200) | 0.30 (acc 56%, chance 37%, n=50) | 0.09 (acc 38%, chance 32%, n=50) | -0.14 (acc 32%, chance 40%, n=50) | 0.19 (acc 54%, chance 44%, n=50) |
| gemma-3-4b-it | 0.47 (acc 60%, chance 25%, n=40) | 0.00 (acc 38%, chance 38%, n=200) | 0.33 (acc 58%, chance 37%, n=50) | -0.26 (acc 14%, chance 32%, n=50) | -0.07 (acc 36%, chance 40%, n=50) | 0.04 (acc 46%, chance 44%, n=50) |

| Run | Capability | Recognition minus capability (raw points) | 95% CI | Chance-corrected difference | 95% CI |
|---|---|---:|---|---:|---|
| qwen2.5-vl-7b-instruct | Spatial | +20.5 | [+2.9, +38.5] | +0.37 | [+0.10, +0.67] |
| qwen2.5-vl-7b-instruct | Occlusion | +58.5 | [+41.5, +74.5] | +0.88 | [+0.64, +1.12] |
| qwen2.5-vl-7b-instruct | Physical | +30.5 | [+11.2, +49.7] | +0.57 | [+0.28, +0.87] |
| qwen2.5-vl-7b-instruct | Geometric | +52.5 | [+32.4, +69.8] | +1.01 | [+0.67, +1.30] |
| gemma-3-4b-it-unquantized | Spatial | +6.5 | [-16.4, +29.8] | +0.20 | [-0.14, +0.54] |
| gemma-3-4b-it-unquantized | Occlusion | +24.5 | [+3.0, +44.1] | +0.41 | [+0.12, +0.66] |
| gemma-3-4b-it-unquantized | Physical | +30.5 | [+9.2, +51.4] | +0.64 | [+0.32, +0.95] |
| gemma-3-4b-it-unquantized | Geometric | +8.5 | [-13.3, +31.1] | +0.31 | [-0.03, +0.68] |
| gemma-3-4b-it | Spatial | +2.0 | [-19.9, +23.1] | +0.14 | [-0.19, +0.46] |
| gemma-3-4b-it | Occlusion | +46.0 | [+28.7, +63.0] | +0.73 | [+0.48, +0.97] |
| gemma-3-4b-it | Physical | +24.0 | [+0.8, +46.9] | +0.54 | [+0.19, +0.87] |
| gemma-3-4b-it | Geometric | +14.0 | [-9.1, +37.4] | +0.42 | [+0.09, +0.77] |

Intervals resample whole base scenes. `*` marks comparisons with fewer than 30 tasks on one side.

## 14. Answerability, coverage and observability

| Run | Fully observable | Partially observable | Difference 95% CI | Unobservable: abstained | Coverage on answerable | Accuracy when answering | Overall, failures as wrong | Overall, benchmark-weighted |
|---|---|---|---|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 48.1% [39, 58] (n=106) | 49.2% [41, 58] (n=134) | [-13.5, +10.5] | 75.0% [63, 84] (n=60) | 83.8% [79, 88] (n=240) | 58.2% [51, 65] (n=201) | 54.0% (n=300) | 46.2% |
| gemma-3-4b-it-unquantized | 48.1% [39, 58] (n=106) | 47.8% [39, 56] (n=134) | [-12.6, +13.0] | 1.7% [0, 9] (n=60) | 99.6% [98, 100] (n=240) | 48.1% [42, 54] (n=239) | 38.7% (n=300) | 40.8% |
| gemma-3-4b-it | 35.9% [27, 45] (n=106) | 47.0% [39, 55] (n=134) | [-23.8, +1.5] | 0.0% [0, 6] (n=60) | 100.0% [98, 100] (n=240) | 42.1% [36, 48] (n=240) | 33.7% (n=300) | 34.0% |

| Run | view v0 | view v1 | view v2 | view a_part | view a_full |
|---|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 46.5% [36, 57] (n=86) | 46.3% [32, 61] (n=41) | 55.0% [40, 69] (n=40) | 50.0% [37, 63] (n=54) | 47.4% [27, 68] (n=19) * |
| gemma-3-4b-it-unquantized | 46.5% [36, 57] (n=86) | 36.6% [24, 52] (n=41) | 55.0% [40, 69] (n=40) | 57.4% [44, 70] (n=54) | 36.8% [19, 59] (n=19) * |
| gemma-3-4b-it | 41.9% [32, 52] (n=86) | 26.8% [16, 42] (n=41) | 42.5% [29, 58] (n=40) | 51.8% [39, 65] (n=54) | 47.4% [27, 68] (n=19) * |

Views v0 to v2 are cameras; a_part and a_full are view 0 with a screen partly or fully hiding one object (answerable tasks only in this table).

### Image versus image withheld

| Run | Scope | Tasks | With image | Without image | Difference | 95% CI |
|---|---|---:|---:|---:|---:|---|
| qwen2.5-vl-7b-instruct | all answerable | 240 | 48.8% | 8.8% | +40.0 | [+32.6, +47.2] |
| qwen2.5-vl-7b-instruct | Geometric | 50 | 30.0% | 18.0% | +12.0 | [+3.9, +21.7] |
| qwen2.5-vl-7b-instruct | Occlusion | 50 | 24.0% | 0.0% | +24.0 | [+12.0, +36.0] |
| qwen2.5-vl-7b-instruct | Physical | 50 | 52.0% | 4.0% | +48.0 | [+30.0, +64.7] |
| qwen2.5-vl-7b-instruct | Recognition (control) | 40 | 82.5% | 0.0% | +82.5 | [+70.0, +92.5] |
| qwen2.5-vl-7b-instruct | Spatial | 50 | 62.0% | 20.0% | +42.0 | [+19.1, +62.0] |
| gemma-3-4b-it-unquantized | all answerable | 240 | 47.9% | 41.2% | +6.7 | [+0.0, +13.7] |
| gemma-3-4b-it-unquantized | Geometric | 50 | 54.0% | 58.0% | -4.0 | [-16.7, +8.5] |
| gemma-3-4b-it-unquantized | Occlusion | 50 | 38.0% | 36.0% | +2.0 | [-10.0, +14.0] |
| gemma-3-4b-it-unquantized | Physical | 50 | 32.0% | 36.0% | -4.0 | [-14.3, +4.2] |
| gemma-3-4b-it-unquantized | Recognition (control) | 40 | 62.5% | 40.0% | +22.5 | [+0.0, +45.0] |
| gemma-3-4b-it-unquantized | Spatial | 50 | 56.0% | 36.0% | +20.0 | [+0.0, +40.0] |
| gemma-3-4b-it | all answerable | 240 | 42.1% | 35.8% | +6.2 | [+0.4, +12.6] |
| gemma-3-4b-it | Geometric | 50 | 46.0% | 52.0% | -6.0 | [-18.0, +4.2] |
| gemma-3-4b-it | Occlusion | 50 | 14.0% | 10.0% | +4.0 | [-6.0, +14.0] |
| gemma-3-4b-it | Physical | 50 | 36.0% | 40.0% | -4.0 | [-15.1, +4.2] |
| gemma-3-4b-it | Recognition (control) | 40 | 60.0% | 32.5% | +27.5 | [+7.5, +47.5] |
| gemma-3-4b-it | Spatial | 50 | 58.0% | 44.0% | +14.0 | [-4.0, +32.6] |

## 15. Failure taxonomy

Each incorrect prediction is assigned to one class by fixed rules (see `evaluation/failures.py`). The classes say which kind of question was missed or what the model did; they do not establish why.

| Class | qwen2.5-vl-7b-instruct | gemma-3-4b-it-unquantized | gemma-3-4b-it |
|---|---:|---:|---:|
| Object recognition | 2 | 14 | 16 |
| Relative spatial relations | 6 | 11 | 9 |
| Camera-frame confusion | 5 | 11 | 12 |
| Occlusion and visibility | 32 | 31 | 43 |
| Depth versus physical contact | 15 | 34 | 32 |
| Geometric clearance | 24 | 23 | 27 |
| Unsupported inference | 0 | 0 | 0 |
| Failure to abstain | 12 | 59 | 60 |
| Output-format failure | 3 | 1 | 0 |
| Unnecessary abstention | 39 | 0 | 0 |
| *Incorrect / scored* | 138 / 300 | 184 / 300 | 199 / 300 |

### Examples: qwen2.5-vl-7b-instruct

**Object recognition** (object_type, easy). Question: What kind of object is tagged X83? Reference: mobile robot. Model: plastic crate (stated confidence 0.9). Ground truth: Scene metadata: robot.

![object_recognition example](../failures/qwen2.5-vl-7b-instruct/object_recognition__task_01982.png)

**Relative spatial relations** (closest_to_robot, medium). Question: Which of the listed objects is closest to the mobile robot tagged K97? Compare distances along the floor. Reference: U20. Model: E43 (stated confidence 0.9). Ground truth: Floor distances to the anchor K97: U20: 0.556 m, E43: 1.992 m, Z08: 3.122 m, S15: 3.338 m. The nearest is U20.

![relative_spatial_relations example](../failures/qwen2.5-vl-7b-instruct/relative_spatial_relations__task_00361.png)

**Camera-frame confusion** (farther_from_camera, medium). Question: Which object is farther from the camera: P91 or F89? Reference: F89. Model: P91 (stated confidence 0.9). Ground truth: Distance to camera (m): {'P91': 4.7434, 'F89': 5.7688}.

![camera_frame_confusion example](../failures/qwen2.5-vl-7b-instruct/camera_frame_confusion__task_01840.png)

**Occlusion and visibility** (hidden_fraction, easy). Question: How much of object P70 is hidden behind other objects, as seen from the camera? Consider only the part of it that would be visible if nothing stood in front. Reference: less than half of it. Model: none of it (fully visible) (stated confidence 1.0). Ground truth: 1513 of 2500 silhouette pixels are visible, so 39% is hidden (occluders: {'D91': 987}).

![occlusion_and_visibility example](../failures/qwen2.5-vl-7b-instruct/occlusion_and_visibility__task_00338.png)

**Depth versus physical contact** (what_rests_on, medium). Question: Which of the listed objects rests directly on top of object A14? Answer "nothing" if nothing rests on it. Reference: nothing. Model: L09 (stated confidence 1.0). Ground truth: Directly resting on it: nothing.

![depth_vs_physical_contact example](../failures/qwen2.5-vl-7b-instruct/depth_vs_physical_contact__task_02025.png)

**Geometric clearance** (passage_numeric, hard). Question: A robot whose body is 0.60 m wide must drive straight through the gap between object Y97 and object G31, keeping at least 0.10 m free on each side. Is the gap wide enough? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. The floor grid lines are 1 m apart. Reference: no. Model: yes (stated confidence 1.0). Ground truth: The gap is 0.54 m at its narrowest; the robot needs 0.80 m (0.60 m body + 2 x 0.10 m clearance).

![geometric_clearance example](../failures/qwen2.5-vl-7b-instruct/geometric_clearance__task_00880.png)

### Examples: gemma-3-4b-it-unquantized

**Object recognition** (object_type, easy). Question: What kind of object is tagged T78? Reference: mobile robot. Model: cardboard box (stated confidence 1.0). Ground truth: Scene metadata: robot.

![object_recognition example](../failures/gemma-3-4b-it-unquantized/object_recognition__task_00002.png)

**Relative spatial relations** (closest_to_robot, medium). Question: Which of the listed objects is closest to the mobile robot tagged M92? Compare distances along the floor. Reference: M51. Model: Y55 (stated confidence 0.95). Ground truth: Floor distances to the anchor M92: M51: 1.112 m, J55: 2.799 m, Y55: 2.845 m, L37: 3.938 m. The nearest is M51.

![relative_spatial_relations example](../failures/gemma-3-4b-it-unquantized/relative_spatial_relations__task_00287.png)

**Camera-frame confusion** (left_of, easy). Question: From the camera's viewpoint, is object F27 to the left of object P73? Reference: no. Model: yes (stated confidence 1.0). Ground truth: Image centroid columns (px): {'F27': 581.8, 'P73': 421.61}; camera-frame x (m): {'F27': 1.0545, 'P73': -0.396}.

![camera_frame_confusion example](../failures/gemma-3-4b-it-unquantized/camera_frame_confusion__task_00103.png)

**Occlusion and visibility** (occluder_identity, easy). Question: Object P99 is partially hidden. Which of the listed objects is hiding part of it from the camera? Reference: L11. Model: A57 (stated confidence 1.0). Ground truth: Pixels of the target hidden by each object: {'L11': 3306}.

![occlusion_and_visibility example](../failures/gemma-3-4b-it-unquantized/occlusion_and_visibility__task_03769.png)

**Depth versus physical contact** (on_floor, hard). Question: Is object K48 resting directly on the floor (and not on top of another object)? Reference: no. Model: yes (stated confidence 1.0). Ground truth: Its base is at z = 0.88 m and it is supported by ['P99'].

![depth_vs_physical_contact example](../failures/gemma-3-4b-it-unquantized/depth_vs_physical_contact__task_00321.png)

**Geometric clearance** (passage_numeric, medium). Question: A robot whose body is 0.50 m wide must drive straight through the gap between object T70 and object J55, keeping at least 0.10 m free on each side. Is the gap wide enough? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. The floor grid lines are 1 m apart. Reference: yes. Model: no (stated confidence 1.0). Ground truth: The gap is 0.91 m at its narrowest; the robot needs 0.70 m (0.50 m body + 2 x 0.10 m clearance).

![geometric_clearance example](../failures/gemma-3-4b-it-unquantized/geometric_clearance__task_00295.png)

### Examples: gemma-3-4b-it

**Object recognition** (object_type, hard). Question: What kind of object is tagged M82? Reference: cardboard box. Model: partition screen (stated confidence 1.0). Ground truth: Scene metadata: box.

![object_recognition example](../failures/gemma-3-4b-it/object_recognition__task_00250.png)

**Relative spatial relations** (closest_to_robot, medium). Question: Which of the listed objects is closest to the mobile robot tagged M92? Compare distances along the floor. Reference: M51. Model: Y55 (stated confidence 0.95). Ground truth: Floor distances to the anchor M92: M51: 1.112 m, J55: 2.799 m, Y55: 2.845 m, L37: 3.938 m. The nearest is M51.

![relative_spatial_relations example](../failures/gemma-3-4b-it/relative_spatial_relations__task_00287.png)

**Camera-frame confusion** (left_of, easy). Question: From the camera's viewpoint, is object F27 to the left of object P73? Reference: no. Model: yes (stated confidence 1.0). Ground truth: Image centroid columns (px): {'F27': 581.8, 'P73': 421.61}; camera-frame x (m): {'F27': 1.0545, 'P73': -0.396}.

![camera_frame_confusion example](../failures/gemma-3-4b-it/camera_frame_confusion__task_00103.png)

**Occlusion and visibility** (depth_vs_occlusion, medium). Question: Object X99 is nearer to the camera than object K25. Is any part of K25 hidden behind X99 in this image? Reference: no. Model: yes (stated confidence 1.0). Ground truth: 0% of the farther object's silhouette lies behind the nearer one. Being nearer to the camera does not by itself hide anything.

![occlusion_and_visibility example](../failures/gemma-3-4b-it/occlusion_and_visibility__task_00029.png)

**Depth versus physical contact** (on_floor, hard). Question: Is object K48 resting directly on the floor (and not on top of another object)? Reference: no. Model: yes (stated confidence 1.0). Ground truth: Its base is at z = 0.88 m and it is supported by ['P99'].

![depth_vs_physical_contact example](../failures/gemma-3-4b-it/depth_vs_physical_contact__task_00321.png)

**Geometric clearance** (passage_numeric, medium). Question: A robot whose body is 0.50 m wide must drive straight through the gap between object T70 and object J55, keeping at least 0.10 m free on each side. Is the gap wide enough? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. The floor grid lines are 1 m apart. Reference: yes. Model: no (stated confidence 1.0). Ground truth: The gap is 0.91 m at its narrowest; the robot needs 0.70 m (0.50 m body + 2 x 0.10 m clearance).

![geometric_clearance example](../failures/gemma-3-4b-it/geometric_clearance__task_00295.png)

### Direction of geometric errors (post hoc)

Not pre-specified. This table was added after reading the errors of the first real run, so it describes those runs and tests nothing.

| Run | Gap is wide enough, model said it is not | Gap is too narrow, model said it is wide enough | Clearance placed in a narrower bin | Clearance placed in a wider bin |
|---|---|---|---|---|
| qwen2.5-vl-7b-instruct | 11 of 20 | 2 of 5 | 4 of 10 | 3 of 10 |
| gemma-3-4b-it-unquantized | 8 of 26 | 7 of 7 | 6 of 13 | 2 of 13 |
| gemma-3-4b-it | 9 of 26 | 5 of 7 | 9 of 13 | 2 of 13 |

Answered, answerable passage and clearance questions only. No human baseline exists for these questions, so this benchmark cannot say how often a person would judge the same gaps correctly from one image.

## 16. Statistical uncertainty

- Proportions carry Wilson 95% intervals. Headline numbers and all differences carry percentile intervals from a cluster bootstrap that resamples whole base scenes (2000 resamples), because tasks from one scene share objects, lighting and often the question itself.
- Models are compared on identical task ids; the comparison table states when they are not. Paired differences use the same cluster bootstrap; the exact McNemar p-value treats tasks as independent and is shown only as a reference.
- One analysis is pre-specified as primary: the chance-corrected recognition-minus-reasoning difference per model. Everything else is exploratory and uncorrected for multiple comparisons; cells with fewer than 30 tasks are flagged and should not be interpreted.
- Failed API calls, refusals and truncated replies are excluded from scored accuracy and reported per run; the strict score counts them as wrong and bounds the effect of excluding them.
- Each task is asked once. Run-to-run variation of a model is not measured.

Sample sizes behind the primary analysis: qwen2.5-vl-7b-instruct: 40 control, 200 reasoning; gemma-3-4b-it-unquantized: 40 control, 200 reasoning; gemma-3-4b-it: 40 control, 200 reasoning.

## 17. Threats to validity

**Construct validity.**
- *Abstention.* Nearly all unobservable tasks are unobservable because a named object has no tag in the image, and the prompt gives exactly that as its example of when to abstain. Abstention rates therefore measure whether a model follows that instruction, not whether it has a general sense of what it cannot see.
- *Recognition control.* It asks for the class or colour of a tagged object from four options. It is easier than real-world recognition and may sit at ceiling, which inflates any gap to reasoning.
- *Tags.* Every question depends on reading small tags. A provider whose image preprocessing blurs them would score low on everything for a reason unrelated to reasoning.
- *Failure classes* name the question type that was missed, not a diagnosed cause.

**Internal validity.**
- Providers cannot be run with identical decoding settings; each runs at its own default or medium reasoning setting, recorded per run.
- Residual answer priors: an image-blind guesser is a few points above chance. The image-withheld run is the relevant baseline, not uniform chance.
- Differences across difficulty, occlusion and viewpoint are observational within the benchmark: harder scenes also have more objects, more look-alikes and different cameras.

**External validity.**
- Synthetic images of simple solids under simple lighting. Nothing here predicts performance on real warehouse footage, and benchmark accuracy is not evidence of general reasoning ability or of cognition.
- Closed answer sets, one still image, one prompt wording.

**Statistical conclusion validity.**
- A few hundred tasks support only large effects; see the interval widths. Many cells, no multiplicity correction.
- Model versions behind an identifier can change; the version string each API reported is stored with every response.

## 18. Evaluation reproducibility

| Run | Kind | Status | Model id | Version reported by API | Tasks | Scored | Failed | Subset | Task-list hash | Prompt | Finished |
|---|---|---|---|---|---:|---:|---:|---|---|---|---|
| gemma-3-4b-it-unquantized | real | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T10:01:48 |
| gemma-3-4b-it-unquantized__blind | real (image withheld) | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T10:24:58 |
| gemma-3-4b-it | real | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T07:23:29 |
| gemma-3-4b-it__blind | real (image withheld) | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T07:48:25 |
| qwen2.5-vl-7b-instruct | real | completed | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-20T22:51:45 |
| qwen2.5-vl-7b-instruct__blind | real (image withheld) | completed | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-20T23:32:16 |

Frozen protocol `protocol/eval_protocol_v3_open_weight.json` (sha256 `b098716b3daa4f84`, frozen 2026-11-21T02:46:00, VisiProbe 1.2.0): models qwen2.5-vl-7b-instruct; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Frozen protocol `protocol/eval_protocol_v4_gemma-3-4b-it.json` (sha256 `ec43153323f3f666`, frozen 2026-11-21T06:41:12, VisiProbe 1.2.0): models gemma-3-4b-it; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Frozen protocol `protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json` (sha256 `1ee44466ad8e2f0e`, frozen 2026-11-21T09:16:59, VisiProbe 1.2.1): models gemma-3-4b-it-unquantized; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Provider smoke checks: qwen2.5-vl-7b-instruct: passed; gemma-3-4b-it: passed; gemma-3-4b-it-unquantized: passed.

Dataset: version 1.0, config hash `ee01acc36cef`, 4065 tasks. Raw responses: `experiments/phase4_open_weight/results/raw_responses/<run>/<task_id>.json`; parsed predictions: `experiments/phase4_open_weight/results/predictions/<run>.jsonl`; failed calls: `experiments/phase4_open_weight/results/logs/api_failures.jsonl`.

## Reproduction

```bash
# benchmark (already built: v3)
visiprobe generate --config configs/kaggle_full.yaml --workers 4
visiprobe validate --config configs/kaggle_full.yaml
# evaluation
visiprobe check-providers --eval-config configs/eval.yaml
visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/dev_debug_60_seed7.json
visiprobe freeze-protocol --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v1.json
visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json
visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json --blind
visiprobe report   --config configs/v3.yaml --eval-config configs/eval.yaml
```
