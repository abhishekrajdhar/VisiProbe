# The application, and why errors matter

This page answers three questions the problem statement asks: which application the benchmark supports, why errors in
it matter, and how the synthetic examples stand for its visual challenges. Every number below is counted from files in
this repository; the path is given next to it.

## The application

A warehouse where a general multimodal model looks through a camera and answers questions before something moves: an
autonomous mobile robot planning a route, or an assistant for a remote operator who supervises several robots from
their camera feeds. The questions are ordinary ones:

* What is that object, and which one is nearer?
* Is the pallet behind the drum, or just farther away?
* Is anything resting on this box, and what is holding it up?
* Is the gap between the rack and the crate wide enough for this robot?
* Can that even be told from this picture?

None of these is answered by naming objects. Each needs a relation between objects in three dimensions, read from one
image. That is the visual capability VisiProbe tests, and it tests recognition separately so that a failure of
reasoning is not confused with a failure to see.

## What each capability is for, and what a wrong answer does

| Capability (tasks in v3) | The application's question | What a wrong answer leads to | Question templates |
|---|---|---|---|
| Recognition, the control (261) | What is the tagged object, what colour is it? | Nothing further can be trusted. It is measured so that the other scores can be read against it. | object type, object colour |
| Spatial relations (960) | Which object is closest to the robot or to the dock door, which is farther from the camera, what is left of what? | The wrong object is picked or approached; a route is planned to the wrong place. | closest to robot, nearest to entrance, farther from camera, left of |
| Occlusion (1,064) | Is this object partly hidden, by what, and how much of it? Is it hidden, or only farther away? | A hidden object is treated as absent, or a visible part is taken for the whole: the robot's picture of what stands where is wrong. | which is partly hidden, which is behind, occluder identity, hidden fraction, count of occluded, depth versus occlusion |
| Physical support and contact (892) | What rests on what, what carries the weight, are these two touching? | Pulling the lower box of a stack, or treating a carried load as free-standing. | on floor, in contact, supports which, what rests on, stack count |
| Geometric clearance (888) | How wide is the gap, which route has more room, does a robot of this width fit with the required margin? | A robot is sent through a gap it does not fit, or sent around a gap it could have used. | gap size, wider gap, passage for a tagged robot, passage for a stated width |
| Knowing the evidence is missing (399 tasks, in the spatial, geometric, physical and recognition families) | Can this be decided from this image at all? | A confident answer about something the camera does not show. | the same questions, on a render in which the deciding object or region is hidden or absent |

Counts: `dataset_v3/dataset_card.json` and `dataset_v3/questions/tasks.jsonl`.

## Why the errors are not equal

A single accuracy figure treats every error alike. The application does not.

**1. Some wrong answers are dangerous and others are only costly.** On the question "does the robot fit through this
gap", calling a gap that is too narrow passable sends the robot into an obstacle. Calling a passable gap too narrow
costs a longer route. The 300 held-out tasks contain 33 such questions: 26 gaps are passable and 7 are too narrow.
Counted from the stored replies, given under the benchmark's fixed option order ("yes" listed first):

| Model | Too narrow, called passable (collision) | Passable, called too narrow (detour) |
|---|---|---|
| Claude Opus 5.5 | 0 of 7 | 10 of 26 |
| Qwen2.5-VL-7B (4-bit) | 2 of 7 | 11 of 26 |
| Gemma 3 4B (4-bit) | 5 of 7 | 9 of 26 |
| Gemma 3 4B (bf16) | 7 of 7 | 8 of 26 |

The remaining replies were correct or gave no answer (Claude abstained on 1 too-narrow gap; Qwen abstained on 2
too-narrow and 6 passable gaps). Accuracy adds the two kinds of error together; a robot cannot. Seven too-narrow gaps
is a small sample and this split was not specified before the runs, so these are observations, not measured rates.
The web application and the dashboard compute the split for any evaluation (Reliability page).
Source: `results_real/predictions/`, `experiments/phase4_open_weight/results/predictions/`.

*How far each row can be read.* The counts are what the models answered. What they say about judging a gap differs
by model, and the option-order experiment (next section) is the reason:

* **Claude Opus 5.5.** Its 10 errors on these questions are all on the safe side. In the 26 replies that state a gap
  width, the width is below the true gap in 23, which fits answers that come from reading the gap as narrower than
  it is. All of this was measured with "yes" listed first; whether it holds in the other order has not been tested
  through the benchmark's API request.
* **Gemma 3 4B and Qwen2.5-VL-7B.** Each gave close to one reply per kind of question: on the 22 tagged-robot
  questions Gemma answered "yes" 22 times in both configurations and Qwen never did (14 "no", 8 abstentions); on the
  11 stated-width questions the 4-bit Gemma answered "no" 11 times and Qwen "yes" 11 times. Their rows are therefore
  the share of gaps for which a fixed reply happens to be wrong. They are not evidence that Gemma is reckless or that
  Qwen is cautious about gaps.

**2. A confident answer without evidence is worse than no answer.** In 60 of the 300 held-out tasks the deciding
object or region is not in the image, and the only correct response is to say so. Claude Opus 5.5 abstained on 58 of
60, Qwen2.5-VL-7B on 45 of 60, Gemma 3 4B on 0 of 60 (4-bit) and 1 of 60 (bf16). A system that answers anyway will
report on shelves, gaps and stacks it cannot see. These tasks are narrow (in most of them a named tag is absent from
the picture), so they measure the simplest form of this behaviour.
Source: `experiments/phase4_open_weight/comparison/cross_model.json`.

**3. Refusing when the evidence is there also has a cost.** A model that abstains on answerable questions is safe and
useless. Abstention on answerable tasks is therefore reported separately (Claude Opus 5.5: 1 of 240; Qwen2.5-VL-7B:
39 of 240), and it is never counted as correct.

**4. An answer that does not come from the image is not a visual answer.** Every model is also asked every question
with the image withheld. A score that survives without the image comes from the wording or the order of the options.
The dataset is balanced so that an image-blind guesser stays near chance: one that learns each template's most
frequent answer on half of the scenes scores 39.0% on the other half, against 35.6% for uniform guessing
(`dataset_v3/validation_report.json`). Each model's image-withheld run is reported next to its real one.

## What the option-order experiment showed about the evaluation itself

A benchmark can be wrong about a model without any reference answer being wrong. VisiProbe checked for one way that
happens: an answer that follows the layout of the question instead of the picture.

**What was done.** 188 development tasks were asked again in every rotation of their options, with the image and with
it withheld, by the three open-weight configurations (4,458 requests, none failed). Across the orders of a task the
question, the image, the option set, the prompt and the settings are identical; only the order changes. Each
dataset-order request was also sent a second time unchanged, and returned the same reply every time (188 of 188, each
model, both conditions), so the requests are reproducible.

**What it established, on those tasks.**

* With the image, both Gemma configurations chose the first-listed option more often than a position-blind answer
  would (yes/no questions: +14.8 points [+10.9, +19.2] in 4-bit, +9.5 [+3.8, +15.8] in bf16), and Qwen chose the
  second of two yes/no options more often (first option -14.3 points [-19.4, -9.2]). The 4-bit and Qwen figures also
  hold after Holm's adjustment over all 23 cells of the experiment; the bf16 figure passes the sign-flip test
  (p = 0.006) but not the adjustment (0.085), and is the weaker of the three.
* On the tagged-robot passage question the reply moved with the option's position on every task answered in both
  orders: Gemma gave the first-listed option in 44 of 44 requests, Qwen the second-listed in 30 of 30.
* It is not one rule. On the stated-width passage question the replies mostly kept their word when the order changed
  (the same answer in both orders on 22 of 22, 17 of 22 and 16 of 19 tasks).

**Why it matters for a warehouse robot.** The benchmark always lists "yes" first. A model that takes the first option
answers "passable" to every tagged-robot question, and is then scored correct on every passable gap and wrong on
every too-narrow one, without having judged any of them. Read naively, that looks like a model that drives into
obstacles; with the options in the other order the same model would look like one that refuses every route. Neither
reading is about geometry. An evaluation meant to inform a decision about collisions and detours has to separate
visual understanding from an artefact of the answer format, and this one could only do so after changing the format
on purpose.

**What it does not establish.** It is not a measurement of robot safety, and not a benchmark score: development tasks,
one prompt, one run per model. It does not show that these models cannot judge a gap when asked differently, or that
position caused every reply. Claude Opus 5.5 was not part of it. A separate exploratory probe through Claude Code
agents, not the benchmark's API request, asked 22 development tagged-robot questions in both orders (44 requests, no
repeat): 17 of the 20 tasks answered in both orders got the same answer, 1 changed to the first-listed option and 2
to the second-listed. No consistent directional preference was observed in that small agent-harness probe; this does
not establish option-order robustness for the benchmark's API inference path.

**What changes.** The held-out scores stay as measured. Their reading changes: the yes/no and scale results are
answers to questions asked in one fixed order. A next version of the benchmark randomises the option order per task
and balances the references, as proposed in `experiments/phase5_validation/PROPOSED_V4.md`.
Sources: `experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md`,
`experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md`, [`PHASE6_CLAIM_AUDIT.md`](PHASE6_CLAIM_AUDIT.md).

## How the synthetic scenes stand for the visual challenges

| Visual challenge in a real warehouse | How a generated scene produces it | What guarantees the image shows the evidence |
|---|---|---|
| Objects at different depths that overlap in the picture | 6 to 23 objects per scene in v3 (boxes, drums, crates, pallets, racking, bollards, a robot, a dock door) placed at random positions and orientations, seen from 1 to 3 perspective cameras at different heights | Per-object visibility measured from the rendered masks and confirmed by ray casting; a question is dropped when a named object is neither clearly visible nor clearly hidden (2,367 candidates rejected for this) |
| Hidden versus merely farther away | Occluders are placed on purpose between the camera and a target; other pairs are apart in depth with no overlap | The occlusion answer is computed from the masks, not from the layout, and the depth-versus-occlusion template asks exactly this distinction |
| Stacks and loads | Objects are stacked and the contacts are computed analytically, then checked with a physics engine (PyBullet), which agrees on every scene | A support question is dropped when the contact region is hidden from this camera (325 rejected) |
| Judging a gap by eye | Gaps between objects are measured exactly on the floor plane; the floor carries a 1 m grid as the only scale cue | A gap question is dropped when too little of the floor between the two objects is in view (1,462 rejected) or when something stands in the corridor (108) |
| The same scene from another position | Each scene is rendered from up to three cameras; the question and the answer stay the same | Answers are compared across views of the same question (Reliability page) |
| Missing evidence | An evidence-ablation render removes or hides the deciding object while everything else stays | The validator confirms from masks that the evidence is absent; the reference behaviour becomes "cannot be determined" |
| Look-alike objects and clutter | Difficulty is set by scene properties: object count, occluders, look-alike objects, camera height | Reported per difficulty level |

All figures: `dataset_v3/validation_report.json`. Of 28,771 candidate questions, 4,236 were rejected by these checks;
the final benchmark keeps 4,065 after the answer distributions were balanced. The reference answer of every kept task
comes from the simulator's geometry, is derived a second time by code that shares nothing with the first derivation,
and is never produced or checked by a model. The validator itself was tested by injecting 646 faults of five kinds
(a wrong reference, a floating object, interpenetrating objects, a tampered mask, a stale image): all 646 were caught
and 0 of 449 clean tasks were rejected (`dataset_v3/validator_selftest.json`).

## What the synthetic scenes do not represent

* **Appearance.** Clean shapes and procedural textures under simple lighting: no shrink wrap, printed labels,
  reflective floors, people, motion blur or lens distortion. A score here is evidence about spatial and physical
  judgement under clean rendering, not a prediction for real footage.
* **Tags.** Objects are named by drawn tags so that every question refers to exactly one object. A real system has to
  work out which object is meant; here it has to read a tag instead.
* **A single still image.** No video, stereo or depth sensor, which a real robot would also have.
* **A human baseline.** How well people answer the benchmark from the image has not been measured. Two reviewers,
  reported by the project owner as independent, checked the 71 geometric items of the held-out subset with a blinded
  kit. Both support 54 items; 11 are split between the two, on 4 both gave a different answer from the reference, and
  2 are ambiguous. Their agreement on whether a reference is correct is low (76% of items, Cohen's kappa 0.21). That
  is a check on items and references, not a baseline and not a test of any model. The 17 unsupported items stay in
  the frozen benchmark unchanged, and the repository does not establish that the reviewers worked independently.

These limits are the price of the property the benchmark is built on: in a synthetic scene every answer is known
exactly and the presence of the evidence in the image can be checked by code. With photographs, neither is possible
without human labelling, and the labels then become the thing to validate.

## Who uses the result

* **Robotics and automation teams** choosing a model for a perception or supervision role: the error-direction and
  abstention views say more about fitness for the role than overall accuracy does.
* **Model developers**: a per-capability profile with a recognition control, an image-withheld control and a gallery
  of failures, each traceable to one image and one question.
* **Evaluation teams**: a task factory that produces fresh, validated tasks on demand from a seed, so a benchmark
  does not have to be published once and then memorised.
