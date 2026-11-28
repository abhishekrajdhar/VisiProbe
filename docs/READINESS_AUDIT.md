# Final readiness audit (2026-11-22)

A verification pass before submission: no new features. Every result below was obtained on 2026-11-22 against the
code after commit `f292ac2` plus the fixes listed at the end. Headless rendering, browser interaction and live model
inference were tested separately.

## 1. The product, end to end in a browser

| Step | Result |
|---|---|
| Launch | `streamlit run src/visiprobe/dashboard/app.py` from the repository; Home shows the pipeline and the frozen-benchmark tiles |
| Demo workspace | listed as "precomputed demo"; a demo job cannot be re-run (refused) |
| Generate | Task Factory, 2 scenes, defaults: `gen-20261122-123026-133c` completed in 57 s: 10 images, 334 candidates, 321 passed validation, 13 rejected, 58 accepted tasks, 423/423 injected faults caught, 0 clean controls rejected, all 7 integrity checks passed |
| Inspect accepted and rejected tasks | Validation page on the new dataset: rejection reasons, observability histogram, fault-injection control; *Why was this candidate rejected?* shows the candidate, the simulator's answer (marked as never shown to a model) and the reason (*gap floor not visible*) with the objects outlined; Task Explorer shows accepted tasks with the reference behind *Reveal* |
| Evaluate with a real model | Evaluate page: 4 test tasks, *Simulated oracle* and *Claude Opus 5.5*, with and without the image. Without the cost confirmation the job is refused and nothing is created; with it, `eval-20261122-124140-bcb1` completed in 23 s: exactly 4 tasks, provider check passed, 8 Claude requests, 0 failed, about $0.07 |
| Inspect results and replies | *Open these results in the analysis pages* switches the sidebar; Task Explorer shows each run's reply labelled REAL or SIMULATED, correct or wrong, with the raw reply |
| Export | dataset archive: 60 files, 3.3 MB, "checksums verified"; unpacked separately: all 59 listed files present and matching SHA256SUMS, 58 tasks, 10 images, no key, home path or `.env`. Evaluation archive: 36 of 36 files match |

## 2. Claude integration

| Check | Evidence |
|---|---|
| Key accessible | provider check step *credentials*: "present" (the value is never printed or stored) |
| Model identifier | confirmed by the API: `claude-opus-5-5`, "Claude Opus 5.5" |
| Image transmission | the provider check's probe can only be answered by reading a tag in the image (answered T65, correct); requests with the image use about 1,380 input tokens, without it about 500; each stored request records the image's SHA-256, which matches the dataset file for all 4 tasks |
| Request construction | each prompt is exactly the question and its numbered options (checked by string equality); no simulator field is sent |
| Response collection and parsing | 8 of 8 replies stored with request id, latency, token use and finish reason; all parsed |
| Scoring | an independent re-scoring from the raw reply text agrees with the pipeline on 8 of 8 |
| Error handling | live, with a deliberately invalid key (no cost): the job stops at the provider check before any task request, status `failed`, nothing scored; the error now carries the provider's message (HTTP 401 `invalid x-api-key`); the key's value appears in no file |
| Failure logging per request | covered by `test_failed_requests_are_logged_not_scored` (a request that fails is stored and never scored as wrong) |

Spend on live requests during these checks: about $0.07 (plus about $0.30 for the earlier demo run on 21 tasks).

## 3. Dashboard compatibility (headless)

`scripts/check_dashboard_pages.py`: **101 renders, 0 exceptions, exit 0**
([`logs/23_dashboard_pages.txt`](logs/23_dashboard_pages.txt)): all 15 pages on the v3, sample and demo datasets, and
the result pages with every results folder (sample simulated runs written by an earlier metrics version, the v3 Claude
pilot, the development-split runs, the simulated pilot, the open-weight runs, and both demo evaluations), each with the
dataset it was made on.

## 3b. Automated tests

`.venv/bin/python -m pytest`: **204 passed, 0 failed** in 3 min 6 s ([`logs/22_product_pytest.txt`](logs/22_product_pytest.txt)).
That is the earlier 200 plus 4 regression tests for the defects below. Two of the new tests first failed in the full
run while passing alone (the module's fixture hides the demo workspace, and an earlier test gives the generated dataset
its own results); each now sets what it depends on explicitly. No existing test was changed or weakened.

## 4. Portability

A clean clone of the commit in a new folder, with a new virtual environment installed from `requirements.txt`, no `.env`,
an empty home directory and the demo folder made read-only:

* every page renders; the only gap is the frozen v3 dataset (git-ignored, 472 MB), whose tiles and task images are then
  not shown (the page says so) while its results, reports and protocols are present;
* the test suite: 180 passed, 20 skipped (they need v3), 0 failed;
* the demo files are byte-identical after all renders and the whole test suite; re-running a demo job is refused;
* the same clone with v3 downloaded from the public Kaggle dataset (and the working tree's current files): **204 passed,
  0 skipped**; 85 page renders (two git-ignored results folders are absent from a clone), 0 exceptions;
* Claude is reported unavailable without a key and the open-weight models unavailable without CUDA, with the reason;
* no tracked file contains a key-like string; one tracked log line contains a local path
  (`docs/logs/19_phase6_audit.txt`, text only, read by nothing).

## 5. Kaggle experiment separation

* Version 1.4.3 in `pyproject.toml` and `visiprobe/__init__.py`, unchanged.
* The Kaggle source dataset `visiprobe-src` was last updated 2026-11-21 20:53 UTC, matching the local 1.4.3 package;
  it differs from the working tree only in product files (`dashboard/`, `dataset.py`, `factory/`), none of which the
  permutation notebook or `evaluation/permutation.py` imports. Protocols, configs and `permutation.yaml` are identical.
* The permutation kernel's last run is the version 5 preflight (2026-11-21 20:55 UTC); the experiment has not been run.
  *Added 2026-11-28:* it ran on 2026-11-27 as version 8 (`experiments/phase6_order_and_review/permutation/results/`); what
  it changed in the project's claims is in [`PHASE6_CLAIM_AUDIT.md`](PHASE6_CLAIM_AUDIT.md).
* Request manifests: regenerated into a separate folder, byte-identical to the stored ones.
* Frozen assets: `dataset_v3/questions/tasks.jsonl` still `e047b38b…`; the files pinned by protocols v1, v3, v4 and v5
  match their hashes; nothing under `dataset/`, `protocol/`, `results_real/`, `results/` or `experiments/` differs from
  the commit.

## 6. Defects found and fixed in this audit

| Defect | Effect | Fix | Test |
|---|---|---|---|
| Task Explorer, Reliability and Failure Analysis joined replies to tasks by task id across datasets | with a generated dataset and the v3 results selected (the sidebar's default for a dataset without evaluations), Claude's v3 replies were shown against unrelated tasks with the same id | join only when the results were made on the selected dataset; otherwise say why | `test_replies_are_never_joined_to_another_datasets_tasks` |
| The open-weight results folder (`.../results`) was labelled "Sample dataset · simulated runs" | real results listed as simulated in the results selector | labels by full path | `test_results_folders_are_labelled_by_their_full_path` |
| *Explore this dataset* and *Open these results* did not change the sidebar | the button appeared to do nothing | pending selection applied to the widgets before they are drawn | `test_job_buttons_switch_the_sidebar_dataset_and_results` |
| `.gitignore` `MANIFEST` matched `permutation/manifest/` on a case-insensitive file system | the Phase 6 request manifests were never committed | anchored to `/MANIFEST` | regenerated byte-identically |
| A refused evaluation said only "see the log", and the log named the failed step, not the cause | a rejected key looked like a wrong model id | the job's error includes the provider check's own message | `test_a_refused_evaluation_reports_the_providers_own_error` |
| A finished job's progress bar read "0 of 1" (demo evaluations "0 of 240") | looked unfinished | completed jobs show "all stages finished" | browser |
| The language-prior audit on small datasets showed, for example, 87% blind accuracy with "Flagged templates: none" | read as a validity failure | a warning when templates are below the 30-task flagging minimum | page renders on 2-scene, sample and v3 data |
| The demo Claude job's title said 20 tasks; the sampler drew 21 | inaccurate label | title corrected (record only; results untouched) | |

## 7. Requires manual action

1. **Commit** the fixes and the newly visible `experiments/phase6_order_and_review/permutation/manifest/`.
2. ~~Make the v3 dataset available to judges~~ **done**: published as the public Kaggle dataset
   [`abhishekrajdhardubey/visiprobe-v3`](https://www.kaggle.com/datasets/abhishekrajdhardubey/visiprobe-v3) (CC BY-NC 4.0). The page answers without signing in
   (HTTP 200); a download compared against the local build: all 3,439 files byte-identical to `dataset_v3/`, `tasks.jsonl` `e047b38b…`. The README
   gives the download command.
3. **Run the Phase 6 permutation experiment** from the Kaggle editor if its results are wanted (approved; not started).
4. **Human review v2** needs two people (not run). *Added 2026-11-29:* two reviewers have since done it;
   the results are in `experiments/phase6_order_and_review/human_review_v2/results/`.
5. Present from the machine that has `dataset_v3/`, an Anthropic key in `.env` for the live step, and network access;
   [`DEMO.md`](DEMO.md) has the five-minute script and a no-network fallback.
