# VisiProbe: a synthetic visual reasoning benchmark for warehouse robotics

_Generated 2026-11-21 01:13 from dataset `dataset_v3` and results `results_real`. Every number below is read from machine-written files._

> **Real API results:** claude-opus-5-5 (300 tasks, test split, subset `test_pilot_300_seed7`). 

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
| claude-opus-5-5 | anthropic | `claude-opus-5-5` | claude-opus-5-5 | `{"max_tokens": 16000, "effort": "medium", "refusal_fallback": false}` | 300 | no |
| claude-opus-5-5__blind | anthropic | `claude-opus-5-5` | claude-opus-5-5 | `{"max_tokens": 16000, "effort": "medium", "refusal_fallback": false}` | 300 | no |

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
| claude-opus-5-5 | 93.0% [90, 95] (n=300) | 92.1% [88, 95] (n=240) | 90.5% [86, 94] (n=200) | 100.0% [91, 100] (n=40) | 96.7% [89, 99] (n=60) | 3.3% [1, 11] (n=60) | 0.1191 |

Brackets are Wilson 95% intervals; `*` marks cells with fewer than 30 samples, which should not be interpreted.

| Run | Spatial | Occlusion | Physical | Geometric | Recognition (control) |
|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% [93, 100] (n=50) | 92.0% [81, 97] (n=50) | 98.0% [90, 100] (n=50) | 72.0% [58, 83] (n=50) | 100.0% [91, 100] (n=40) |

![accuracy by capability](../figures/capability_comparison.png)

![accuracy by difficulty](../figures/difficulty_curve.png)

**Blind control (image withheld):**

| Run | Answer accuracy without the image |
|---|---|
| claude-opus-5-5__blind | 31.2% [26, 37] (n=240) |

## 9. Main findings

### claude-opus-5-5

- Recognition control 100.0% [91, 100] (n=40) vs. reasoning 90.5% [86, 94] (n=200): raw gap +9.5 points, scene-bootstrap 95% CI [+5.9, +13.5]. Raw accuracies are not on one scale; the pre-specified test of H1 is the chance-corrected difference in section 13.
- Weakest capability: Geometric 72.0% [58, 83] (n=50); strongest: Spatial 100.0% [93, 100] (n=50).
- Occlusion sensitivity: accuracy changes by 0.0371 per unit of evidence visibility (95% CI [-0.0958, 0.1816]); the interval includes zero, so no dependence on visibility is detectable at this sample size.
- When the decisive evidence is hidden it abstains in 96.7% [89, 99] (n=60) of cases and answers anyway in 3.3% [1, 11] (n=60); it abstains needlessly on 0.4% [0, 2] (n=240) of answerable tasks. Almost all unobservable tasks name an object that has no tag in the image, a case the prompt describes, so this measures instructed detection of a missing referent (section 14).
- Stated confidence: ECE 0.1191, mean confidence 0.8017 vs. accuracy when answering 0.9208 (n=240).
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
| claude-opus-5-5 | 90.7% [83, 95] (n=86) | 96.7% [83, 99] (n=30) | 97.4% [87, 100] (n=39) | 0.0% [0, 9] (n=39) |

## 10. Failure analysis

![failure case for claude-opus-5-5](../figures/failure_cases/failure_claude-opus-5-5_task_00204.png)

![failure case for claude-opus-5-5](../figures/failure_cases/failure_claude-opus-5-5_task_00647.png)

![failure case for claude-opus-5-5](../figures/failure_cases/failure_claude-opus-5-5_task_02319.png)

| Run | Outcome counts |
|---|---|
| claude-opus-5-5 | {'correct_answer': 221, 'correct_abstain': 58, 'wrong_answer': 17, 'hallucinated_answer': 2, 'over_abstain': 1, 'invalid': 1} |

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
| claude-opus-5-5 | 1.00 (acc 100%, chance 25%, n=40) | 0.85 (acc 90%, chance 38%, n=200) | +0.15 | [+0.10, +0.22] | yes | +0.15 | [+0.09, +0.21] |

A difference above zero says that these recognition questions were answered more reliably than these reasoning questions once guessing is removed. The recognition control is easy by construction (type or colour of a tagged object), so the difference does not by itself locate a deficit in a model, and it says nothing about tasks outside this benchmark.

### By capability (exploratory)

| Run | Recognition control | Reasoning | Spatial | Occlusion | Physical | Geometric |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 1.00 (acc 100%, chance 25%, n=40) | 0.85 (acc 90%, chance 38%, n=200) | 1.00 (acc 100%, chance 37%, n=50) | 0.88 (acc 92%, chance 32%, n=50) | 0.97 (acc 98%, chance 40%, n=50) | 0.50 (acc 72%, chance 44%, n=50) |

| Run | Capability | Recognition minus capability (raw points) | 95% CI | Chance-corrected difference | 95% CI |
|---|---|---:|---|---:|---|
| claude-opus-5-5 | Spatial | +0.0 | [+0.0, +0.0] | +0.00 | [+0.00, +0.00] |
| claude-opus-5-5 | Occlusion | +8.0 | [+1.9, +16.7] | +0.12 | [+0.03, +0.24] |
| claude-opus-5-5 | Physical | +2.0 | [+0.0, +6.8] | +0.03 | [+0.00, +0.11] |
| claude-opus-5-5 | Geometric | +28.0 | [+15.6, +41.2] | +0.50 | [+0.27, +0.73] |

Intervals resample whole base scenes. `*` marks comparisons with fewer than 30 tasks on one side.

## 14. Answerability, coverage and observability

| Run | Fully observable | Partially observable | Difference 95% CI | Unobservable: abstained | Coverage on answerable | Accuracy when answering | Overall, failures as wrong | Overall, benchmark-weighted |
|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 93.4% [87, 97] (n=106) | 91.0% [85, 95] (n=134) | [-4.6, +9.2] | 96.7% [89, 99] (n=60) | 99.2% [97, 100] (n=240) | 92.9% [89, 95] (n=238) | 93.0% (n=300) | 91.8% |

| Run | view v0 | view v1 | view v2 | view a_part | view a_full |
|---|---|---|---|---|---|
| claude-opus-5-5 | 90.7% [83, 95] (n=86) | 90.2% [77, 96] (n=41) | 92.5% [80, 97] (n=40) | 94.4% [85, 98] (n=54) | 94.7% [75, 99] (n=19) * |

Views v0 to v2 are cameras; a_part and a_full are view 0 with a screen partly or fully hiding one object (answerable tasks only in this table).

### Image versus image withheld

| Run | Scope | Tasks | With image | Without image | Difference | 95% CI |
|---|---|---:|---:|---:|---:|---|
| claude-opus-5-5 | all answerable | 240 | 92.1% | 31.2% | +60.8 | [+53.7, +67.8] |
| claude-opus-5-5 | Geometric | 50 | 72.0% | 26.0% | +46.0 | [+29.2, +62.5] |
| claude-opus-5-5 | Occlusion | 50 | 92.0% | 28.0% | +64.0 | [+50.0, +78.0] |
| claude-opus-5-5 | Physical | 50 | 98.0% | 34.0% | +64.0 | [+47.9, +78.7] |
| claude-opus-5-5 | Recognition (control) | 40 | 100.0% | 17.5% | +82.5 | [+70.0, +92.5] |
| claude-opus-5-5 | Spatial | 50 | 100.0% | 48.0% | +52.0 | [+37.0, +67.3] |

## 15. Failure taxonomy

Each incorrect prediction is assigned to one class by fixed rules (see `evaluation/failures.py`). The classes say which kind of question was missed or what the model did; they do not establish why.

| Class | claude-opus-5-5 |
|---|---:|
| Object recognition | 0 |
| Relative spatial relations | 0 |
| Camera-frame confusion | 0 |
| Occlusion and visibility | 3 |
| Depth versus physical contact | 1 |
| Geometric clearance | 13 |
| Unsupported inference | 0 |
| Failure to abstain | 2 |
| Output-format failure | 1 |
| Unnecessary abstention | 1 |
| *Incorrect / scored* | 21 / 300 |

### Examples: claude-opus-5-5

**Occlusion and visibility** (count_occluded, medium). Question: How many of these objects are partially hidden behind another object: X13, T29, V50, X68? Reference: 0. Model: 2 (stated confidence 0.6). Ground truth: Hidden fraction of each object's silhouette: X13: 0%, T29: 0%, V50: 0%, X68: 0%.

![occlusion_and_visibility example](../failures/claude-opus-5-5/occlusion_and_visibility__task_03457.png)

**Depth versus physical contact** (what_rests_on, hard). Question: Which of the listed objects rests directly on top of object S81? Answer "nothing" if nothing rests on it. Reference: T92. Model: nothing (stated confidence 0.6). Ground truth: Directly resting on it: ['T92'].

![depth_vs_physical_contact example](../failures/claude-opus-5-5/depth_vs_physical_contact__task_00647.png)

**Geometric clearance** (robot_passage, medium). Question: Could the mobile robot tagged E17 drive straight through the gap between object P46 and object B25, travelling nose-first so that its narrower side must fit, with at least 0.10 m free on each side? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. Reference: yes. Model: no (stated confidence 0.8). Ground truth: The gap is 0.95 m at its narrowest; the robot needs 0.82 m (0.62 m body + 2 x 0.10 m clearance).

![geometric_clearance example](../failures/claude-opus-5-5/geometric_clearance__task_00204.png)

**Failure to abstain** (nearest_to_entrance, medium). Question: Which of the listed objects is closest to the entrance doorway tagged Z35? Compare distances along the floor. Reference: ABSTAIN. Model: A40 (stated confidence 0.85). Ground truth: The decisive evidence is not in the image: named object not visible: B56. Scene truth (not visible): B56. The correct behaviour is to abstain.

![failure_to_abstain example](../failures/claude-opus-5-5/failure_to_abstain__task_02319.png)

**Output-format failure** (count_occluded, medium). Question: How many of these objects are partially hidden behind another object: W86, Z71, V84, Y98? Reference: 4. Model: unparseable: 5 (stated confidence 0.4). Ground truth: Hidden fraction of each object's silhouette: W86: 39%, Z71: 16%, V84: 20%, Y98: 40%.

![output_format example](../failures/claude-opus-5-5/output_format__task_03634.png)

**Unnecessary abstention** (robot_passage, hard). Question: Could the mobile robot tagged H67 drive straight through the gap between object D78 and object B30, travelling nose-first so that its narrower side must fit, with at least 0.10 m free on each side? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. Reference: no. Model: abstained (stated confidence 0.6). Ground truth: The gap is 0.63 m at its narrowest; the robot needs 0.82 m (0.62 m body + 2 x 0.10 m clearance).

![unnecessary_abstention example](../failures/claude-opus-5-5/unnecessary_abstention__task_03493.png)

### Direction of geometric errors (post hoc)

Not pre-specified. This table was added after reading the errors of the first real run, so it describes those runs and tests nothing.

| Run | Gap is wide enough, model said it is not | Gap is too narrow, model said it is wide enough | Clearance placed in a narrower bin | Clearance placed in a wider bin |
|---|---|---|---|---|
| claude-opus-5-5 | 10 of 26 | 0 of 6 | 3 of 13 | 0 of 13 |

Answered, answerable passage and clearance questions only. No human baseline exists for these questions, so this benchmark cannot say how often a person would judge the same gaps correctly from one image.

## 16. Statistical uncertainty

- Proportions carry Wilson 95% intervals. Headline numbers and all differences carry percentile intervals from a cluster bootstrap that resamples whole base scenes (2000 resamples), because tasks from one scene share objects, lighting and often the question itself.
- Models are compared on identical task ids; the comparison table states when they are not. Paired differences use the same cluster bootstrap; the exact McNemar p-value treats tasks as independent and is shown only as a reference.
- One analysis is pre-specified as primary: the chance-corrected recognition-minus-reasoning difference per model. Everything else is exploratory and uncorrected for multiple comparisons; cells with fewer than 30 tasks are flagged and should not be interpreted.
- Failed API calls, refusals and truncated replies are excluded from scored accuracy and reported per run; the strict score counts them as wrong and bounds the effect of excluding them.
- Each task is asked once. Run-to-run variation of a model is not measured.

Sample sizes behind the primary analysis: claude-opus-5-5: 40 control, 200 reasoning.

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
| claude-opus-5-5 | real | completed | `claude-opus-5-5` | claude-opus-5-5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T01:02:40 |
| claude-opus-5-5__blind | real (image withheld) | completed | `claude-opus-5-5` | claude-opus-5-5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T01:10:12 |

Frozen protocol `protocol/eval_protocol_v1.json` (sha256 `fe6dd7fd89d33b7c`, frozen 2026-11-21T00:54:31, VisiProbe 1.1.0): models claude-opus-5-5; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Provider smoke checks: claude-opus-5-5: passed; gpt-6.2-astra: NOT passed (credentials); gemini-4-carbon: NOT passed (credentials).

Dataset: version 1.0, config hash `ee01acc36cef`, 4065 tasks. Raw responses: `results_real/raw_responses/<run>/<task_id>.json`; parsed predictions: `results_real/predictions/<run>.jsonl`; failed calls: `results_real/logs/api_failures.jsonl`.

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
