# VisiProbe: hackathon presentation outline

Ten slides, about eight minutes, followed by the live demonstration in [`DEMO.md`](DEMO.md). Every number below is
stored in this repository: the results table and findings in [`README.md`](../README.md), the application and the
rejection counts in [`APPLICATION.md`](APPLICATION.md), the option-order experiment in
[`PERMUTATION_RESULTS.md`](../experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md).
Four model configurations were evaluated on the same 300 held-out tasks; slide 10 says what must not be claimed.

## 1. Title

**VisiProbe: can a model that recognises a box tell whether the robot fits past it?**
A synthetic visual task factory and benchmark for spatial and physical reasoning, built for warehouse robotics.

## 2. The problem

- Multimodal models are judged mostly on recognition and captioning.
- A robot needs four other things from an image: where things are, what hides what, what supports what, what fits where.
- And a fifth: knowing when the image does not show enough to answer.
- Hypothesis, fixed before the first held-out request: *high recognition performance does not imply reliable spatial
  and physical reasoning.*

Visual: one scene, with the easy question ("what kind of object is K52?") next to the hard one ("can robot T78 pass
between E38 and T28?").

## 3. The application, and why errors are not equal

A model watching a warehouse camera answers before something moves: a mobile robot planning a route, or an assistant
for an operator supervising several robots.

| If the model gets this wrong | What happens |
|---|---|
| which object is nearest | the wrong item is picked or approached |
| what is hidden | a hidden object is treated as absent |
| what supports what | the lower box of a stack is pulled |
| a too-narrow gap called passable | **collision** |
| a passable gap called too narrow | a detour |
| answering when the evidence is not in the picture | a confident report about something the camera does not show |

Say: one accuracy figure treats the collision and the detour as the same error. This benchmark reports them apart.

## 4. How a task is made

seed → procedural 3D scene → physics check → render (image, masks, depth) → rule-based question → the answer derived
a second time by separate code → evidence checked against the pixels → balance, split by scene, hash and freeze.

Say: no language model writes or checks a single answer. Generation and validation are CPU only and deterministic.

## 5. Where the answers come from

| Capability | Computed from |
|---|---|
| Spatial | camera transform, Euclidean distances |
| Occlusion | per-object visible and full masks, confirmed by ray casting |
| Physical | 3D contact geometry, checked in PyBullet |
| Geometric | exact gap width against robot width plus the required margin |

Three distinctions worth saying aloud: nearer is not occluding; overlapping in the image is not touching; an answer
that is right in the simulator is not always visible in the picture.

## 6. Validity: the part we spent the most effort on

- 28,771 candidate questions; 4,236 rejected by the checks, with the reason kept; 4,065 in the benchmark after the
  answer distributions were balanced.
- Why candidates were rejected: a named object neither clearly visible nor clearly hidden (2,367); too little of the
  floor between two objects in view (1,462); the contact region hidden from this camera (325); something standing in
  the corridor (108).
- **We tested the validator itself.** Wrong references, floating objects, interpenetration, tampered masks, stale
  images: 646 injected faults, 646 caught, 0 of 449 clean tasks rejected.
- The first version of that test caught only 2 of 6 stale images. A check was added and it now catches all of them.
- **We audited the benchmark for answer priors and failed the first time.** A guesser that never sees the image was
  about ten points above chance. After rebalancing it scores 39.0% against 35.6%.

Visual: one rejected candidate with the reason drawn on the image; the fault-injection table.

## 7. Meaningful variation

- 150 scenes, 745 images, 6 to 23 objects per scene, eight kinds of object, three difficulty levels; occluders,
  look-alike objects and racking at the hard end, and a low camera.
- Up to three cameras per scene. The same question is asked from each.
- Evidence ablation: a render in which the deciding object is partly or fully hidden. When the evidence is gone, the
  reference becomes "cannot be determined" (399 such tasks).
- 21 question templates in five families. Splits are by scene: 30 development scenes, 120 test scenes, none shared.
- The Task Factory builds a new validated benchmark from a seed in about a minute for a few scenes.

Visual: the same scene from two cameras, and with the deciding object hidden.

## 8. Results: four configurations, the same 300 held-out tasks

| Measure | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) | Gemma 3 4B (bf16) |
|---|---|---|---|---|
| Overall | 93.0% | 54.0% | 33.7% | 38.7% |
| Recognition control | 100.0% | 82.5% | 60.0% | 62.5% |
| Geometric clearance ¹ | 72.0% | 30.0% | 46.0% | 54.0% |
| Abstained when the evidence was missing | 58 of 60 | 45 of 60 | 0 of 60 | 1 of 60 |
| Too-narrow gap called passable ¹ | 0 of 7 | 2 of 7 | 5 of 7 | 7 of 7 |
| Answerable tasks correct with the image withheld | 31.2% | 8.8% | 35.8% | 41.2% |

¹ Measured with "yes" always listed first. For the three open-weight configurations these rows are confounded with
option position (slide 9) and are not a ranking of geometric ability.

- The hypothesis holds for every configuration: chance-corrected recognition minus reasoning is +0.15 [+0.10, +0.22]
  for Claude, +0.71 for Qwen, +0.46 and +0.39 for Gemma.
- The strongest model's weakness is one capability: 100% on spatial questions, 98% on physical, 72% on clearance.
- Claude falls to the guessing level without the image; Gemma is only 6 to 7 points better with the image than
  without it.

## 9. What accuracy hides, and how we checked our own finding

- **Observed.** On "does the robot fit", Claude called 10 passable gaps too narrow and none of the 7 too-narrow gaps
  passable. Unquantized Gemma called all 7 passable. One accuracy figure does not show that difference.
- **Then we asked whether those answers are judgements.** 188 development questions were asked again in every order
  of their options, with the image and without it, changing nothing else: 4,458 requests to three open-weight
  configurations, none failed. Sent twice unchanged, every request returned the same reply (188 of 188), so the
  replies are reproducible.
- **Controlled result.** With the image, Gemma chose the first-listed option more often than a position-blind answer
  would: +14.8 points on yes/no questions [+10.9, +19.2] in 4-bit and +9.5 [+3.8, +15.8] in bf16. Qwen chose the
  second of two (first option -14.3 [-19.4, -9.2]). The 4-bit and Qwen figures survive Holm's adjustment over the
  experiment's 23 cells; the bf16 one passes the test (p = 0.006) and not the adjustment, so call it weaker. On the tagged-robot question, Gemma answered whatever was listed
  first and Qwen whatever was listed second, on every task answered in both orders.
- **Not one rule.** On the stated-width question the same models mostly kept their word when the order changed.
- **Interpretation.** The benchmark always lists "yes" first, so Gemma's "passable" on the held-out robot questions
  (22 of 22) is confounded with option position. The scores stay as measured; they are not evidence about how these
  models judge a gap, in either direction.

Say: a benchmark with a fixed option order would have reported this as a finding about gaps. The experiment was
designed before any request and it changed our own headline. For a warehouse robot the point is practical: a
"passable" that comes from the layout of the question is a collision risk the score does not reveal.

Do not say: that Gemma or Qwen cannot reason about geometry; that Claude is unaffected by option order (it was not
in the experiment; a small exploratory agent-harness probe observed no consistent direction and proves nothing about
the API path); that development-set figures are benchmark scores.

Visual: the Reliability error-direction table next to the permutation table.

## 10. Self-audit, limits, next steps

- An independent audit that shares no code with the pipeline reproduced 137 of 139 reported numbers from the stored
  replies and re-derived all 71 geometric references. Three earlier statements were withdrawn, among them one that
  called the difference between the two Gemma runs the cost of quantization.
- Protocols were frozen with code hashes before the first held-out request; simulated runs are labelled SIMULATED
  everywhere; 226 automated tests.
- **Limits, said out loud:** synthetic scenes with clean rendering and drawn tags; one still image; one run per
  model; the option-order experiment covers development tasks, three open-weight configurations and not Claude, and
  the held-out clearance results of those configurations are confounded with option position; no human baseline (two reviewers, reported by
  the owner as independent, checked the 71 geometric items: both support 54, 17 are split, disputed or ambiguous and
  stay in v3, and the two agree poorly on the references, kappa 0.21); three more Claude models are prepared and not run.
- Do not claim: anything about real warehouse footage, about model size, or about general reasoning.
- Next: the option-order experiment for Claude, a version 4 with random option order per task, a fresh held-out
  subset, and a test of transfer to real camera images.

Close with the application: for a robot, the question is not how often the model is right but which way it is wrong,
and whether it knows when it cannot see.
