# VisiProbe audit before real-model evaluation

Date: 2026-11-21. Scope: the repository at version 1.0.0 (commit `d2bca37` plus uncommitted v3 doc updates) and the v3
dataset build (`dataset_v3/`, `tasks.jsonl` SHA-256 `e047b38b333b4231…`). Method: reading the code, running the test
suite, recomputing statistics from the v3 files, reading current provider documentation, and running the provider
check. No ground-truth definition and no file of the v3 dataset was changed.

**Bottom line.** The benchmark side is in good shape. The evaluation side had never met a real model: the three
provider integrations were untested code, two of them written against request shapes the providers' current
documentation no longer leads with, and several design choices would have made a real comparison weaker or
misleading. Those are fixed in version 1.1.0 (section 5). One thing cannot be fixed from here: **no API credentials
are available on this machine**, so no real request has been sent and Phases 2 to 5 have produced no real results.

## 1. What is implemented

| Area | State at audit |
|---|---|
| Scene generation, rendering, ground truth, question templates, validation, dataset assembly | implemented; v3 build verified (150 scenes, 745 images, 4,065 tasks, 0 duplicates) |
| Scene-level dev / test split | implemented; 30 dev scenes (821 tasks), 120 test scenes (3,244 tasks), no scene in both |
| Prompt and response protocol | implemented (prompt v1): fixed system prompt, numbered options, JSON reply with answer, confidence, abstain flag |
| Response parser and deterministic scorer | implemented |
| Providers: Anthropic, OpenAI, Gemini, OpenAI-compatible, simulated | implemented as code |
| Runner: caching, retries, rate limiting, failure log, run manifests | implemented |
| Metrics: accuracy with intervals, abstention, calibration, risk–coverage, controlled experiments, paired comparison | implemented |
| Figures, report generator, six-page dashboard | implemented |

## 2. What is actually tested

| Component | Evidence | Strength |
|---|---|---|
| Geometry, generator, renderer, ground truth, physics | 40 tests; analytic and Bullet results agree on all 745 views of v3 | strong |
| Questions and validation | 18 tests; fault injection (646 of 646 injected faults caught, 0 of 449 clean tasks rejected); 4,164 of 4,164 verdicts reproduced from disk on Kaggle | strong |
| Dataset assembly, splits, resumability, determinism | 7 end-to-end tests; byte-identical rebuild on one machine; masks, depth and tasks identical across Mac and Kaggle | strong |
| Prompt, parser and scorer | 13 tests on hand-written strings | **weak**: never run on a real model reply |
| Runner (cache, retry, failure log) | 4 tests with in-process fake providers | medium at audit; raised by HTTP-level tests added in 1.1.0 |
| Metrics | 5 tests on synthetic predictions with known answers | medium: arithmetic verified, never applied to real outputs |
| Report, figures, dashboard | generated from simulated runs; all pages opened in a browser | medium: correct plumbing, no real content |
| Providers (Anthropic, OpenAI, Gemini) | **none**: no test imported any real provider class | none at audit |

## 3. What remains unverified

1. **Every real API call.** Connectivity, authentication, image transmission, model identifiers, the response shapes
   this code expects, rate-limit behaviour of the real services. `visiprobe check-providers` now tests all of these
   in one request per model; it currently stops at the credentials step for all three providers.
2. **The parser on real replies.** Real models wrap JSON in prose, emit reasoning blocks, refuse, or truncate. The
   parser must be exercised on the dev subset before the protocol is frozen.
3. **Model identifiers on this account.** `claude-opus-5-5`, `gpt-6.2-astra` and `gemini-4-carbon` come from provider
   documentation read on 2026-11-21 (section 6). Documentation does not prove an account may call a model.
4. **Tag legibility.** Whether each provider's image preprocessing keeps the 15-pixel tags readable. If it does
   not, every score measures tag reading first. The recognition control partly covers this; nothing else does.
5. **Run-to-run variance.** One sample per task. Models that do not accept a fixed temperature will not give the
   same answers twice; that spread is unmeasured.
6. **Cost.** Token counts per request are estimates; flagship prices for OpenAI and Google were not looked up.
7. **A human baseline and real images.** Neither exists.

## 4. Leakage and evaluation-design concerns

Severity: **high** changes what a headline number means; **medium** weakens a comparison; **low** is worth knowing.

| # | Concern | Evidence | Severity | Status |
|---|---|---|---|---|
| 1 | **"Abstention" mostly measures noticing a missing tag after being told to look for one.** | 310 of 322 unobservable test tasks are unobservable because a named object has no tag in the image; 10 because the contact region is blocked; 3 because a supporter is hidden. The system prompt gives "an object named in the question has no tag anywhere in the image" as its example of when to abstain. 176 of the 322 come from two templates (`closest_to_robot`, `nearest_to_entrance`). | high | Disclosed, not changed (changing it means changing the benchmark). Report abstention as *instructed detection of a missing referent*, never as general awareness of uncertainty. |
| 2 | **Recognition and reasoning are not on the same scale.** | Chance is 25% for the recognition control (always 4 options) and 30–41% for the reasoning capabilities (2–5 options). A raw gap mixes ability with chance level. | high | Fixed: chance-corrected accuracy and chance-corrected gaps with scene-clustered intervals are computed next to the raw ones. |
| 3 | **The recognition control is small and easy by construction.** | 211 test tasks (6.5%); it names a tag and asks for class or colour. A ceiling there makes any gap look like a reasoning deficit. | medium | Disclosed. The pilot over-samples it to 40 tasks. A harder recognition control would be a benchmark change. |
| 4 | **A random 300-task sample would have starved the abstention and paired analyses.** | Unobservable tasks are 10% of the test split; the old sampler stratified only by capability and expected behaviour and ignored question groups. | medium | Fixed: frozen subset with explicit quotas per capability, difficulty and answerability, 40 paired evidence-removal groups, and design weights. |
| 5 | **Truncated and refused replies were scored as wrong answers.** | The runner treated only transport errors as failures; a reply cut off by the token limit became `invalid`. | medium | Fixed: API errors, refusals, truncations and fallback-served replies are `no_response`, typed, counted separately, and a strict score (failures as wrong) is shown beside the scored one. |
| 6 | **Nothing stopped the test split from being used while prompts were still changing.** | `evaluate` defaulted to `split: test`. | medium | Fixed: sending test-split tasks to a real model requires a frozen protocol file that matches the live settings exactly, and a passing provider check. |
| 7 | **Answer priors.** | An image-blind guesser scores 39.0% against 35.6% chance on v3; up to 9 points on single templates. | medium | Known. Each model is also run with the image withheld; image-minus-blind differences are reported per capability. |
| 8 | **Models skipped for missing credentials vanished from the results.** | The runner returned without writing anything. | low | Fixed: a "not run" record with the reason is written and shown. |
| 9 | **Settings cannot be equal across providers.** | Current models differ in whether they accept a temperature and in how reasoning depth is set. | low | Disclosed. Each runs at its provider's medium or default setting; the exact request parameters are stored per run. |
| 10 | **Many comparisons, no correction.** | Dozens of cells per model. | low | One pre-specified primary analysis (recognition minus reasoning, chance-corrected, per model); everything else is labelled exploratory. Cells under 30 samples are flagged. |
| 11 | **A phantom tag appears among the options of support questions.** | By design, so hidden-support tasks cannot be solved by elimination. | low | Disclosed. Choosing a tag that is not in the image is now its own failure class. |
| 12 | **Benchmark design decisions looked at the whole dataset, including test scenes.** | Answer balancing used v1–v3 statistics over all 150 scenes. | low | This is dataset construction, not model tuning: no model output existed. Prompt v1 was written before any model was run. |

No path was found by which a reference answer reaches a model: the request contains only the system prompt, the
question, the numbered options and the PNG; evidence fields, task ids and file names are not sent; the image carries
no metadata; and a test asserts that the prompt never singles out the correct option.

## 5. Changes made in response (version 1.1.0)

Nothing in `dataset_v3/` or in the ground-truth and validation code changed. All changes are in `evaluation/`,
the CLI, tests and configuration.

- **Providers** rewritten against the documented shapes: OpenAI Responses API (Chat Completions kept for compatible
  servers), Gemini `generateContent` with corrected field names plus the Interactions API, a model-registry lookup for
  each, and correct detection of missing Anthropic credentials (the SDK resolves them lazily, so the old check
  reported "present" with none).
- **`visiprobe check-providers`**: one real request per model about a generated probe image whose answer cannot be
  known without reading it, plus model-id, parsing, cache and failure-log checks.
- **Failure handling** as in item 5; skip records as in item 8.
- **Frozen subsets** (`visiprobe subset`) and **frozen protocol** (`visiprobe freeze-protocol`), enforced by `evaluate`.
- **Metrics**: chance-corrected accuracy, recognition-versus-each-capability gaps, strict and design-weighted overall
  scores, coverage and selective accuracy, accuracy by view and by observability, image-versus-blind differences,
  and a flag on every model comparison saying whether both ran the same task ids.
- **Failure taxonomy** with fixed rules and a gallery builder.
- **Tests**: 20 new ones, including a local HTTP server that imitates each provider (request bodies, headers,
  parsing, 429/500 retries with `Retry-After`, truncation and refusal mapping). These verify this repository's
  client code. They do not verify the real services.

## 6. Model identifiers

| Provider | Identifier | Source | Verified against the live registry |
|---|---|---|---|
| Anthropic | `claude-opus-5-5` | Anthropic model table shipped with the Claude API reference, cached 2026-11-03 | no (no credentials) |
| OpenAI | `gpt-6.2-astra` | developers.openai.com/api/docs/models, read 2026-11-21: "our flagship model" | no |
| Google | `gemini-4-carbon` | aistudio.google.com/docs/models, read 2026-11-21: "our strongest reasoning model" | no |

Two caveats from the documentation. OpenAI's model page says its models are available "via the Responses API" and
does not mention Chat Completions for them, which is why the provider now defaults to Responses. Google's reference
calls the Interactions API "the recommended standard API for all new projects" while still documenting
`generateContent`; the provider tries `generateContent` first and has an `interactions` mode, whose request layout was
pieced together from fragments and is the least certain code in the repository.

## 7. Can this support a defensible model comparison?

**Yes, conditionally, and not yet.**

It can, because reference answers are derived twice and checked against the image, the task set and prompt are fixed
and hashed, every model sees identical bytes, scoring is deterministic, intervals respect scene clustering, failures
are reported apart from wrong answers, and a blind control exists.

The conditions:

1. Every provider passes `check-providers`.
2. The parser is exercised on real replies from the dev subset and any change to it is made before freezing.
3. Claims stay inside what the design supports: abstention as in item 1, the recognition gap in chance-corrected
   form with the control's ceiling stated, differences between conditions as associations within a synthetic
   benchmark, not as causal effects and not as statements about real warehouses.
4. The 300-task pilot is treated as a pilot. With 50 answerable tasks per capability and 40 controls, a single
   accuracy has a 95% interval of roughly ±13 points, and the recognition-versus-reasoning gap roughly ±16, so only
   large gaps are detectable. Paired differences between models on the same 300 tasks are tighter (about ±5 points
   at 20% discordance). A confirmatory run needs the full test split.

## 8. What is needed to continue

- API keys, by any one of: a `.env` file in the project root (template in `.env.example`, git-ignored), exported
  environment variables, or Kaggle Secrets attached to the evaluation notebook.
- Confirmation of the three model identifiers, or replacements.
- A go-ahead for the pilot once the dev-subset run looks clean.

## 9. Update after the first real requests (2026-11-21, later the same day)

Sections 1 to 8 describe the state before any request was sent and are left as written. Since then an Anthropic
key was supplied; OpenAI and Gemini keys were not.

| Item | Result |
|---|---|
| `check-providers`, `claude-opus-5-5` | passed 7 of 7 steps: credentials, model id (registry returned "Claude Opus 5.5"), request, parsing, image transmission (read tag `A35` from the probe image), cache, failure log (404 for a deliberately invalid id was logged and recorded as *no response*) |
| `check-providers`, `gpt-6.2-astra` and `gemini-4-carbon` | stopped at credentials; no request sent |
| Dev subset, 60 tasks, `claude-opus-5-5` | 60 of 60 calls succeeded on the first attempt, all ended with `end_turn`, none refused or truncated |
| Parser on real replies (with image) | 60 of 60 parsed. 58 replies were a single JSON object; 2 were one sentence followed by a fenced JSON block; 4 omitted the `abstain` key while giving an answer. An independent `json.loads` of every raw reply agreed with the parser on answer, abstain flag and confidence. |
| Token use (with image) | 82,245 input and 10,988 output for 60 tasks; largest reply 553 output tokens against a 16,000 limit |
| Dev subset with the image withheld, 60 tasks | 60 of 60 calls succeeded; the stored request records confirm no image was sent; 59 of 60 replies parsed. The one that did not was a count question answered as `"3) 2"`, the option line echoed back with its number. |
| Parser change before freezing | One rule added: for count questions, an echoed option line is accepted when its number and its text name the same option (`"3) 2"` with options 0,1,2,3,4 is `2`; `"3) 1"` stays unmatched). After the change the image-withheld run parses 60 of 60 and no answer or outcome of the with-image run changed. Prompt and request settings were not changed. |
| Protocol | Frozen as `protocol/eval_protocol_v1.json` (sha256 `fe6dd7fd89d33b7c`) for `claude-opus-5-5` only, after all of the above and before any held-out request. It pins the dataset hash, prompt, model settings, scoring thresholds, the 300-task subset, the pre-specified primary analysis, and a hash of each source file that builds requests, parses replies, scores them and computes metrics. `evaluate` refuses to run if any of them differs. |

What this changes in sections 2 and 3: the Anthropic integration, and the parser on Anthropic replies, are now
verified against the live service. Items 1 to 3 of section 3 remain open for OpenAI and Gemini. Items 4 to 7 remain
open for everything (the probe shows 30-pixel tags are read; it does not prove the dataset's smaller tags always are).

**A defect found by this run.** The run manifest copied the configuration's default split (`test`) even when the
tasks came from the dev subset, and neither the report nor the dashboard said that the real results on screen were
development-split results. Fixed: the manifest records the split of the tasks actually sent, leaderboard rows carry
`task_split` and `held_out`, and the report and dashboard open with a "development-split results, not held-out"
notice. A test covers it.

Accuracy on the dev subset is deliberately not reported in this document. It is 60 tasks from the split reserved
for debugging and it is not evidence about the model.

A second, smaller defect: the first copy of the protocol file recorded `uncommitted_changes: false` because the
check looked in the wrong directory. It was replaced before use; the frozen content hash is the same in both copies.

At the time this section was written, no held-out test task had been sent to any model. The pilot that followed is
described in the README and in the generated report, not here.

## 10. The held-out pilot (2026-11-21) and what departs from a clean pre-registration

`claude-opus-5-5` was evaluated on the frozen 300-task test subset under protocol v1, with and without the image:
600 calls, none failed, refused or truncated; 599 replies parsed. Results and their limits are in the README
("Pilot results") and in `results_real/report/VISIPROBE_REPORT.md`. This section records only what a reader auditing
the process should know.

| Point | Detail |
|---|---|
| Code pinned by the protocol | Unchanged from freeze to report: the report prints "identical to the frozen hashes", computed at report time. |
| Primary analysis | The protocol specifies the pooled, chance-corrected recognition-minus-reasoning difference with a scene-clustered interval. The frozen `metrics.py` produced that interval per capability only. The pooled interval was implemented in `evaluation/primary.py` **after the freeze and before any held-out result was read**, reusing the frozen resampling routine, with a test that it reproduces the frozen per-capability value. A design-weighted sensitivity estimate was added at the same time. |
| Report wording changed after results were seen | `report.py` is not pinned. After reading the pilot output, an automatic sentence that declared the hypothesis "supported" from the raw gap was removed in favour of the pre-specified chance-corrected test; the abstention sentence gained its caveat; a zero-count viewpoint sentence was replaced by "not measured". No number changed. |
| Post hoc analysis | The table on the direction of geometric errors was added after reading the errors. It is labelled post hoc in the report and the README and tests nothing. |
| Unscored reply | One count question (options 0 to 4) was answered `5`; the reply's summary says all four objects are hidden, which is the reference. The frozen parser treats a digit as the count itself, so this is scored incorrect. It was not re-scored. |
| Viewpoint consistency | Not measured: the frozen subset contains no question asked from more than one camera. This is a design gap in the subset, found only when the result came back empty. |
| Not done | Other models; repeated runs for variance; a human baseline; the full test split. |
