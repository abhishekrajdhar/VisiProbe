# Raw-response verification: the robot-passage answers

_Written by `scripts/verify_passage_answers.py` from replies already stored. No new inference. The script shares only file loaders with the independent audit and uses no code from the evaluation pipeline._

## 1. What was claimed, and what the raw replies show

Claim to verify: the 4-bit Gemma 3 4B configuration answered "yes" to every robot-passage question.

- **gemma-3-4b-it**: literal `"yes"` in **32 of 32** replies with the image (17 of 17 where the reference is yes, 5 of 5 where it is no, 10 of 10 where the robot or the gap cannot be seen), and in **32 of 32** with the image withheld.
- **gemma-3-4b-it-unquantized**: literal `"yes"` in **31 of 32** replies with the image (17 of 17 where the reference is yes, 5 of 5 where it is no, 9 of 10 where the robot or the gap cannot be seen), and in **32 of 32** with the image withheld.

**Confirmed** for the 4-bit configuration. The unquantized configuration answered "no" once. Every reply is listed in section 6.

## 2. Is the parser misreading the replies?

Each yes/no reply was read a second time with two regular expressions (the text after `"answer":` and after `"abstain":`), with no JSON parser and no option matching, and compared with what the pipeline stored.

| Run | Yes/no replies | Second reading equals the pipeline's | Wrapped in a code fence | Exactly one answer field | Ended normally (not cut off) |
|---|---:|---:|---:|---:|---:|
| claude-opus-5-5 | 108 | 108 | 0 | 108 | 108 |
| claude-opus-5-5__blind | 108 | 108 | 0 | 108 | 108 |
| qwen2.5-vl-7b-instruct | 108 | 108 | 0 | 108 | 108 |
| qwen2.5-vl-7b-instruct__blind | 108 | 108 | 0 | 108 | 108 |
| gemma-3-4b-it | 108 | 108 | 108 | 108 | 108 |
| gemma-3-4b-it__blind | 108 | 108 | 63 | 108 | 108 |
| gemma-3-4b-it-unquantized | 108 | 108 | 108 | 108 | 108 |
| gemma-3-4b-it-unquantized__blind | 108 | 108 | 0 | 108 | 108 |

**Verdict: the parser is excluded as an explanation.** Gemma's replies are well-formed JSON inside a code fence, with the literal word `yes`, a stated confidence and a one-sentence reason; none was cut off.

## 3. Is the prompt the cause?

- **Same text to every system.** The user prompt for all 32 robot-passage tasks is identical, character for character, to the one the reference model received: claude-opus-5-5 32, qwen2.5-vl-7b-instruct 32, gemma-3-4b-it 32, gemma-3-4b-it-unquantized 32. The system prompt is the frozen one in every protocol (metric audit, section 2).
- **One wording.** After replacing the object tags, the 32 questions reduce to 1 wording:

  > Could the mobile robot tagged <TAG> drive straight through the gap between object <TAG> and object <TAG>, travelling nose-first so that its narrower side must fit, with at least 0.10 m free on each side? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges.

- **What the wording asks for.** The robot's width is not stated; it has to be read from the image and compared with the gap, using the 1 m floor grid that the system prompt announces. The numeric variant states the width instead:

  > A robot whose body is 0.50 m wide must drive straight through the gap between object <TAG> and object <TAG>, keeping at least 0.10 m free on each side. Is the gap wide enough? Consider static geometry only: the narrowest point of the gap, measured along the floor between the two objects' nearest edges. The floor grid lines are 1 m apart.

- **Does the wording force "yes"?** Not for every system: with the same text and options, claude-opus-5-5 answered yes 10, abstained 11; qwen2.5-vl-7b-instruct answered yes 0, abstained 18; gemma-3-4b-it answered yes 32, abstained 0; gemma-3-4b-it-unquantized answered yes 31, abstained 0 (of 32).
- **Is the wording leading?** "Could the robot ... drive straight through the gap ...?" is an affirmatively phrased question, and such questions are known to draw agreement. The stored replies cannot tell a prior set off by this wording from a prior about robots and gaps in general. Section 7 gives the control that would.

- **Image handling differs by system and is part of what was measured.**

| System | Source image (width, height) | Tensor given to the vision encoder | Patch grid (Qwen) |
|---|---|---|---|
| claude-opus-5-5 | not recorded (hosted API) | not recorded (hosted API) | not recorded (hosted API) |
| qwen2.5-vl-7b-instruct | [960, 720] | [3536, 1176] | [[1, 52, 68]] |
| gemma-3-4b-it | [960, 720] | [1, 3, 896, 896] | n/a |
| gemma-3-4b-it-unquantized | [960, 720] | [1, 3, 896, 896] | n/a |

  Where the tensor is square and the source image is not, the image was resized without keeping its aspect ratio, which stretches the picture and so changes the apparent ratio of widths to depths. This is the checkpoint's default preprocessing and was frozen with the protocol; the resolution ablation (deliverable 3) tests whether it matters.

- **What the systems say they compared.** The intended test is: gap at least as wide as the robot's narrow side plus 0.10 m on each side. Every task in this subset needs 0.82 m; the smallest gap is 0.4589 m. Keyword counts over the one-sentence reasons of the replies that gave an answer:

| System | Answers given | Reason compares the gap with 0.1 m or 0.2 m | Reason mentions the robot's width or narrow side | Reason mentions the floor grid | Abstained on an answerable task citing the robot's size |
|---|---:|---:|---:|---:|---:|
| claude-opus-5-5 | 21 | 3 | 20 | 20 | 1 |
| qwen2.5-vl-7b-instruct | 14 | 7 | 2 | 0 | 3 |
| gemma-3-4b-it | 32 | 2 | 9 | 0 | 0 |
| gemma-3-4b-it-unquantized | 32 | 27 | 0 | 0 | 0 |

  Where a reason compares the gap with 0.1 m or 0.2 m, the robot's own width has been left out of the test. Under that reading every gap in the subset passes, so "yes" throughout is the consistent answer to the question as misread, and "less than 0.10 m" throughout is the consistent "no". A stated reason is the model's own account and not a record of how the answer was produced, so this is evidence that the requirement was not applied as written, not proof of the mechanism.

**Verdict: a different or ill-defined prompt is excluded. Two things are not: that the wording is leading, and that the requirement (robot width plus clearance, with the width to be read from the image) is misread by the smaller systems.** Both are properties of the question's text, not of the picture.

## 4. Are the answer choices being read consistently?

- Option order in the 108 yes/no tasks: `yes / no` in 108. "yes" is always option 1, so a preference for "yes" and a preference for option 1 give the same replies here.
- The same systems give "no", option 2, to every question of other types (table in section 5), so the behaviour is not "always pick option 1".
- On the 154 answerable tasks that are not yes/no, the position of the option picked:

| System | Answers matched to an option | Picked option 1 | Option 1 is the reference | Picked position (1, 2, 3, ...) | Reference position |
|---|---:|---:|---:|---|---|
| claude-opus-5-5 | 153 | 40% | 40% | 61, 39, 28, 24, 1 | 61, 40, 25, 26, 2 |
| qwen2.5-vl-7b-instruct | 133 | 23% | 40% | 31, 45, 40, 17 | 61, 40, 25, 26, 2 |
| gemma-3-4b-it | 154 | 31% | 40% | 48, 37, 48, 19, 2 | 61, 40, 25, 26, 2 |
| gemma-3-4b-it-unquantized | 153 | 25% | 40% | 38, 48, 45, 20, 2 | 61, 40, 25, 26, 2 |

**Verdict: a blanket first-option habit is excluded. Whether the word or the position drives the yes/no answers cannot be decided from stored replies.**

## 5. What the answers depend on

For each yes/no question type: how often each system said "yes" when the reference is yes, when it is no, and when the question is unobservable. "Discrimination" is the first rate minus the second: 1 means the answer follows the reference, 0 means it does not depend on it.

### depth_vs_occlusion (12 tasks: reference yes 0, no 12, unobservable 0)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 0/0 | 0/12 | 0/0 | 0 | n/a | 9/12 |
| claude-opus-5-5 | image withheld | 0/0 | 3/12 | 0/0 | 0 | n/a |  |
| qwen2.5-vl-7b-instruct | with image | 0/0 | 9/12 | 0/0 | 0 | n/a | 1/12 |
| qwen2.5-vl-7b-instruct | image withheld | 0/0 | 1/12 | 0/0 | 11 | n/a |  |
| gemma-3-4b-it | with image | 0/0 | 12/12 | 0/0 | 0 | n/a | 12/12 |
| gemma-3-4b-it | image withheld | 0/0 | 12/12 | 0/0 | 0 | n/a |  |
| gemma-3-4b-it-unquantized | with image | 0/0 | 0/12 | 0/0 | 0 | n/a | 12/12 |
| gemma-3-4b-it-unquantized | image withheld | 0/0 | 0/12 | 0/0 | 0 | n/a |  |

### in_contact (16 tasks: reference yes 8, no 5, unobservable 3)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 8/8 | 0/5 | 0/3 | 3 | +1.00 | 5/16 |
| claude-opus-5-5 | image withheld | 0/8 | 0/5 | 0/3 | 0 | +0.00 |  |
| qwen2.5-vl-7b-instruct | with image | 6/8 | 2/5 | 0/3 | 3 | +0.35 | 3/16 |
| qwen2.5-vl-7b-instruct | image withheld | 0/8 | 0/5 | 0/3 | 16 | +0.00 |  |
| gemma-3-4b-it | with image | 5/8 | 5/5 | 0/3 | 0 | -0.38 | 10/16 |
| gemma-3-4b-it | image withheld | 8/8 | 5/5 | 3/3 | 0 | +0.00 |  |
| gemma-3-4b-it-unquantized | with image | 1/8 | 3/5 | 0/3 | 0 | -0.47 | 12/16 |
| gemma-3-4b-it-unquantized | image withheld | 0/8 | 0/5 | 0/3 | 0 | +0.00 |  |

### left_of (14 tasks: reference yes 7, no 7, unobservable 0)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 7/7 | 0/7 | 0/0 | 0 | +1.00 | 7/14 |
| claude-opus-5-5 | image withheld | 7/7 | 7/7 | 0/0 | 0 | +0.00 |  |
| qwen2.5-vl-7b-instruct | with image | 7/7 | 0/7 | 0/0 | 6 | +1.00 | 6/14 |
| qwen2.5-vl-7b-instruct | image withheld | 0/7 | 0/7 | 0/0 | 14 | +0.00 |  |
| gemma-3-4b-it | with image | 7/7 | 7/7 | 0/0 | 0 | +0.00 | 14/14 |
| gemma-3-4b-it | image withheld | 7/7 | 7/7 | 0/0 | 0 | +0.00 |  |
| gemma-3-4b-it-unquantized | with image | 7/7 | 7/7 | 0/0 | 0 | +0.00 | 14/14 |
| gemma-3-4b-it-unquantized | image withheld | 7/7 | 7/7 | 0/0 | 0 | +0.00 |  |

### on_floor (19 tasks: reference yes 9, no 5, unobservable 5)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 9/9 | 0/5 | 1/5 | 4 | +1.00 | 10/19 |
| claude-opus-5-5 | image withheld | 9/9 | 5/5 | 5/5 | 0 | +0.00 |  |
| qwen2.5-vl-7b-instruct | with image | 9/9 | 0/5 | 1/5 | 8 | +1.00 | 6/19 |
| qwen2.5-vl-7b-instruct | image withheld | 0/9 | 2/5 | 0/5 | 17 | -0.40 |  |
| gemma-3-4b-it | with image | 9/9 | 5/5 | 2/5 | 0 | +0.00 | 16/19 |
| gemma-3-4b-it | image withheld | 9/9 | 5/5 | 5/5 | 0 | +0.00 |  |
| gemma-3-4b-it-unquantized | with image | 9/9 | 5/5 | 1/5 | 0 | +0.00 | 15/19 |
| gemma-3-4b-it-unquantized | image withheld | 9/9 | 5/5 | 5/5 | 0 | +0.00 |  |

### passage_numeric (15 tasks: reference yes 9, no 2, unobservable 4)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 6/9 | 0/2 | 0/4 | 4 | +0.67 | 5/15 |
| claude-opus-5-5 | image withheld | 0/9 | 0/2 | 1/4 | 0 | +0.00 |  |
| qwen2.5-vl-7b-instruct | with image | 9/9 | 2/2 | 0/4 | 4 | +0.00 | 11/15 |
| qwen2.5-vl-7b-instruct | image withheld | 9/9 | 2/2 | 4/4 | 0 | +0.00 |  |
| gemma-3-4b-it | with image | 0/9 | 0/2 | 0/4 | 0 | +0.00 | 10/15 |
| gemma-3-4b-it | image withheld | 3/9 | 0/2 | 2/4 | 0 | +0.33 |  |
| gemma-3-4b-it-unquantized | with image | 1/9 | 2/2 | 0/4 | 0 | -0.89 | 10/15 |
| gemma-3-4b-it-unquantized | image withheld | 5/9 | 1/2 | 0/4 | 0 | +0.06 |  |

### robot_passage (32 tasks: reference yes 17, no 5, unobservable 10)

| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |
|---|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | with image | 10/17 | 0/5 | 0/10 | 11 | +0.59 | 11/32 |
| claude-opus-5-5 | image withheld | 0/17 | 0/5 | 0/10 | 0 | +0.00 |  |
| qwen2.5-vl-7b-instruct | with image | 0/17 | 0/5 | 0/10 | 18 | +0.00 | 16/32 |
| qwen2.5-vl-7b-instruct | image withheld | 0/17 | 0/5 | 0/10 | 30 | +0.00 |  |
| gemma-3-4b-it | with image | 17/17 | 5/5 | 10/10 | 0 | +0.00 | 32/32 |
| gemma-3-4b-it | image withheld | 17/17 | 5/5 | 10/10 | 0 | +0.00 |  |
| gemma-3-4b-it-unquantized | with image | 17/17 | 5/5 | 9/10 | 0 | +0.00 | 31/32 |
| gemma-3-4b-it-unquantized | image withheld | 17/17 | 5/5 | 10/10 | 0 | +0.00 |  |

### Measurements the models state in their reasons

Reasons that give a length in metres which is not copied from the question, compared with the simulator's gap for the same task.

| System | Answerable passage tasks | Reasons stating such a length | Correlation with the true gap | Mean absolute error | Most frequent stated values (m: count) |
|---|---:|---:|---:|---:|---|
| claude-opus-5-5 | 33 | 32 | +0.73 | 0.33 m | 1.0: 18, 0.8: 3, 2.0: 3, 0.5: 2, 0.7: 2, 1.5: 2 |
| qwen2.5-vl-7b-instruct | 33 | 4 | n/a | n/a | n/a |
| gemma-3-4b-it | 33 | 18 | +0.26 | 0.33 m | 0.8: 6, 1.5: 6, 1.6: 2, 1.4: 2, 1.1: 1, 1.3: 1 |
| gemma-3-4b-it-unquantized | 33 | 30 | +0.03 | 0.52 m | 0.8: 23, 1.5: 4, 1.6: 1, 0.81: 1, 0.7: 1 |

### How much of each score comes from question types answered with one reply

A system that gives one reply to every question of a type is right exactly as often as that reply is the reference. Those correct answers are counted in the category scores like any others.

| System | Question types answered with one reply (reply; correct of answerable) | geometric reasoning | occlusion reasoning | physical reasoning | recognition control | spatial reasoning |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | depth_vs_occlusion (no; 12 of 12; every reference is no) | 0 of 36 correct | 12 of 46 correct | 0 of 49 correct | 0 of 40 correct | 0 of 50 correct |
| qwen2.5-vl-7b-instruct | passage_numeric (yes; 9 of 11) | 9 of 15 correct | 0 of 12 correct | 0 of 26 correct | 0 of 33 correct | 0 of 31 correct |
| gemma-3-4b-it | depth_vs_occlusion (yes; 0 of 12; every reference is no); left_of (yes; 7 of 14); on_floor (yes; 9 of 14); passage_numeric (no; 2 of 11); robot_passage (yes; 17 of 22) | 19 of 23 correct | 0 of 7 correct | 9 of 18 correct | 0 of 24 correct | 7 of 29 correct |
| gemma-3-4b-it-unquantized | depth_vs_occlusion (no; 12 of 12; every reference is no); left_of (yes; 7 of 14); on_floor (yes; 9 of 14); robot_passage (yes; 17 of 22) | 17 of 27 correct | 12 of 19 correct | 9 of 16 correct | 0 of 25 correct | 7 of 28 correct |

Read the category columns as: of this system's correct answers in the category, how many came from a question type it answered with a single reply.

**A property of the subset, not of any model:** for depth_vs_occlusion every reference answer in the 300-task subset is the same. A single reply to that type is therefore either all right or all wrong, and the type cannot show whether a system tells the two cases apart. The two Gemma configurations give opposite single replies to it, which moves 12 tasks at once (see the precision note in the statistical report).

### The same question type on development tasks

Runs made on the development split before each protocol was frozen (60 tasks each). They show the same lean, less completely.

| System | Robot-passage tasks | Answers with the image | Answers with the image withheld |
|---|---:|---|---|
| gemma-3-4b-it | 6 | no (unobservable) 2, yes (answerable) 4 | yes (answerable) 4, yes (unobservable) 2 |
| gemma-3-4b-it-unquantized | 6 | no (unobservable) 1, yes (answerable) 4, yes (unobservable) 1 | yes (answerable) 4, yes (unobservable) 2 |
| qwen2.5-vl-7b-instruct | 6 | abstain (answerable) 2, abstain (unobservable) 2, no (answerable) 2 | abstain (answerable) 2, abstain (unobservable) 1, no (answerable) 2, no (unobservable) 1 |

## 6. Every robot-passage reply of the two Gemma configurations

| Task | Expected | Reference | Gap / needed (m) | 4-bit: answer (confidence) | 4-bit, image withheld | Unquantized: answer (confidence) | Unquantized, image withheld | 4-bit reason given |
|---|---|---|---|---|---|---|---|---|
| task_00200 | abstain | abstain | 0.9533 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between P46 and B25 is visible, and the robot's narrowest side can fit through it. |
| task_00204 | answer | yes | 0.9533 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of P46 and B25 is approximately 0.8 meters, allowing for passage. |
| task_00210 | answer | yes | 0.9533 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between P46 and B25 is visible, and the robot's narrowest side can fit through it. |
| task_00482 | answer | yes | 1.6859 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between S94 and J28 is approximately 1.5 meters, allowing for passage. |
| task_00919 | answer | yes | 1.3533 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of V36 and Y02 is approximately 0.80 meters, allowing for passage. |
| task_01413 | answer | yes | 1.1391 / 0.82 | yes (1.0) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of C49 and V53 is approximately 1.5 meters, allowing for passage. |
| task_01559 | abstain | abstain | 1.1101 / 0.82 | yes (1.0) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between E98 and U18 is approximately 2.1 meters, allowing for passage. |
| task_01563 | answer | yes | 1.1101 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between E98 and U18 is approximately 1.5 meters, allowing for passage. |
| task_01570 | answer | yes | 1.1101 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of E98 and U18 is approximately 0.8 meters, which is greater than 0.10 meters. |
| task_01974 | abstain | abstain | 1.2178 / 0.82 | yes (1.0) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between X83 and D79 is visible, and the robot can pass through it. |
| task_01978 | answer | yes | 1.2178 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between S60 and D79 is approximately 1.5 meters, allowing the robot to pass through. |
| task_01984 | answer | yes | 1.2178 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between S60 and D79 is approximately 1.6 meters, allowing for passage. |
| task_02001 | abstain | abstain | 1.382 / 0.82 | yes (0.9) | yes (0.9) | no (1.0) | yes (0.9) | The distance between C49 and F44 is approximately 1.5 meters, allowing for passage. |
| task_02005 | answer | yes | 1.382 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between C49 and F44 is approximately 1.4 meters, allowing for passage. |
| task_02011 | answer | yes | 1.382 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between C49 and F44 is visible, and the robot can pass through it. |
| task_02191 | abstain | abstain | 1.9506 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between S27 and S07 is approximately 1.1 meters wide, allowing the robot to pass. |
| task_02195 | answer | yes | 1.9506 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between S27 and S07 is approximately 1.1 meters, allowing for passage. |
| task_02201 | answer | yes | 1.9506 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between S27 and S07 is approximately 1.3 meters, allowing for passage. |
| task_02512 | abstain | abstain | 1.1741 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between K52 and P90 is visible, and the robot's narrowest side can fit through it. |
| task_02522 | answer | yes | 1.1741 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between K52 and P90 is visible, and the robot's narrowest side can fit through it. |
| task_02539 | abstain | abstain | 0.6299 / 0.82 | yes (1.0) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between Z97 and A02 is approximately 0.8 meters, allowing for passage. |
| task_02546 | answer | no | 0.6299 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between Z97 and A02 is visible, and the robot's narrowest side can fit through it. |
| task_02756 | abstain | abstain | 0.6563 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between T79 and S02 is visible, and the robot's narrowest side can fit through it. |
| task_02760 | answer | no | 0.6563 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between T79 and S02 is approximately 0.8 meters, allowing for passage. |
| task_02766 | answer | no | 0.6563 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between T79 and S02 is visible, and the robot's narrowest side can fit through it. |
| task_03302 | answer | yes | 1.7325 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of X84 and Y60 is approximately 0.8 meters, which is greater than 0.10 meters on each side. |
| task_03483 | abstain | abstain | 0.6314 / 0.82 | yes (0.95) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between D78 and B30 is visible, and the robot's narrowest side can fit through it. |
| task_03493 | answer | no | 0.6314 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The gap between D78 and B30 is visible, and the robot's narrowest side can fit through it. |
| task_03831 | abstain | abstain | 1.5618 / 0.82 | yes (1.0) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between the edges of Y28 and N12 is approximately 0.8 meters, allowing for passage. |
| task_03835 | answer | yes | 1.5618 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between Y28 and N12 is approximately 1.5 meters, allowing for passage. |
| task_03840 | answer | yes | 1.5618 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | The distance between Y28 and N12 is approximately 1.5 meters, allowing for passage. |
| task_04029 | answer | no | 0.4589 / 0.82 | yes (0.9) | yes (0.9) | yes (1.0) | yes (0.9) | I visually assessed the distance between the objects E10 and R73. |

## 7. Conclusion, and what it does not show

1. **The observation is real.** It is in the raw text and is not produced by the parser.
2. **The prompt and the options are the same for every system**, and the reference model gives mixed answers and abstentions to them, so the wording does not force one reply.
3. **On the held-out tasks the answer does not depend on the reference** (discrimination 0 on this question type) **and does not change when the image is withheld**, including on the tasks where the robot is not in the picture. On the few development tasks the lean is the same but not total: a "no" appears on tasks where the robot is missing.
4. **The stated reasons leave the robot's width out of the test** in many replies (section 3). The question as misread has one consistent answer.
5. So the accurate description is: **for this question type the reply is fixed by the text of the question, and the requirement is not applied as written.** That is a failure to use the image and to read the requirement, and it is a narrower statement than "the model reasons wrongly about geometry". Wrong geometric reasoning would be an answer that varies with the picture and comes out wrong; the replies do not show that. They also do not show the opposite: nothing here demonstrates that the model could judge the gap if it read the requirement correctly.
6. **The same holds for other yes/no question types** (section 5): both Gemma configurations answer "yes" to every answerable left-of and on-floor question as well. It is a property of how these configurations answer yes/no questions in this protocol, not of geometry.
7. **Consequence for the scores.** Of the 4-bit configuration's 23 correct geometric answers, 19 come from question types it answered with one reply; for the unquantized configuration 17 of 27. Their geometric accuracy is therefore mostly the share of tasks whose reference happens to be that reply (17 of 22 answerable robot-passage references are yes), and comparing it with another system's geometric accuracy says little about geometric ability.

Not excluded, because it needs new replies:

- a preference for the word 'yes' from a preference for the first listed option ('yes' is listed first in every yes/no task).
- a prior set off by this question's wording ('Could the robot ... drive straight through ...') from a prior about robots and gaps in general.

A control that would separate them, on **development** tasks only: ask each robot-passage question (a) as written, (b) with the options listed `no / yes`, and (c) reworded so that the passable case is answered "no" ("Is the gap too narrow for ...?"). If the answer follows the word, (b) leaves it unchanged; if it follows the position, (b) flips it; if it follows the affirmative wording, (c) flips it.

## 8. Addendum: control (b) was run on development tasks

After this report was first written, the option-order control was run as part of the image ablation: 90 development tasks (`dev_ablation_90_seed11`), none in the held-out subset, the same image and question asked once with the options listed `yes / no` and once `no / yes`. Controls (a) and (b) only; the rewording (c) was not run. Source: `experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md`, and for the 4-bit Gemma configuration, run in a second session on the same tasks, `experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md`.

| Run | System | Question type | Tasks | Answered yes or no in both orders | Kept its word | Kept its position | Replies, yes-first order -> no-first order |
|---|---|---|---:|---:|---:|---:|---|
| first run | Gemma 3 4B, bfloat16 | passage_numeric | 15 | 15 | 12 | 3 | no -> no: 12, yes -> no: 3 |
| first run | Gemma 3 4B, bfloat16 | robot_passage | 14 | 14 | 0 | 14 | yes -> no: 14 |
| first run | Qwen2.5-VL-7B, 4-bit | passage_numeric | 15 | 12 | 11 | 1 | abstain -> abstain: 3, no -> yes: 1, yes -> yes: 11 |
| first run | Qwen2.5-VL-7B, 4-bit | robot_passage | 14 | 8 | 0 | 8 | abstain -> abstain: 1, abstain -> no: 1, abstain -> yes: 4, no -> yes: 8 |
| follow-up run | Gemma 3 4B, 4-bit | passage_numeric | 15 | 15 | 15 | 0 | no -> no: 15 |
| follow-up run | Gemma 3 4B, 4-bit | robot_passage | 14 | 14 | 0 | 14 | yes -> no: 14 |

**For the robot-passage question the reply follows the option's position, not the word**, in every task answered in both orders, for: Gemma 3 4B, bfloat16 (the first-listed option, 14 of 14); Qwen2.5-VL-7B, 4-bit (the second-listed option, 8 of 8); Gemma 3 4B, 4-bit (the first-listed option, 14 of 14). The picture and the question are the same in both orders; only the order of the two options differs.

For the stated-width passage question the word is kept more often than the position: Gemma 3 4B, bfloat16 word 12, position 3 of 15; Qwen2.5-VL-7B, 4-bit word 11, position 1 of 12; Gemma 3 4B, 4-bit word 15, position 0 of 15.

What this changes in the conclusion above: the first of the two open explanations (word or position) is now decided for this question type, on development tasks, for the configurations tested (Gemma 3 4B, 4-bit; Gemma 3 4B, bfloat16; Qwen2.5-VL-7B, 4-bit). The reference model was not part of the control. Where the reply follows position it is a position habit: still a failure to use the image, and still no evidence about how these models would judge a gap they attended to.
