#!/bin/bash
# Phase 7: evaluate the rest of the frontier Claude family on the identical 300 held-out tasks.
# Sends real, paid API requests. Run from the repository root:   bash experiments/phase7_frontier_family/run.sh
# Steps follow the procedure of the pilot (README, "Evaluating real models"); each must pass before the next.
set -euo pipefail
cd "$(dirname "$0")/../.."
V=.venv/bin/visiprobe
E=experiments/phase7_frontier_family
CFG="--config configs/v3.yaml --eval-config $E/eval_frontier.yaml"
MODELS=${MODELS:-claude-fable-5-2,claude-sonnet-5-5,claude-haiku-5-5}
PROTO=protocol/eval_protocol_v6_frontier_family.json
mkdir -p $E/logs

echo "== 1. provider check: one small real request per model (credentials, model id, image transmission, parsing)"
$V check-providers $CFG --results $E/results_dev --models $MODELS 2>&1 | tee $E/logs/01_check_providers.txt

echo "== 2. 60 development tasks, with and without the image (settings may only be changed at this stage)"
$V evaluate $CFG --results $E/results_dev --subset protocol/subsets/dev_debug_60_seed7.json --models $MODELS --also-blind 2>&1 | tee $E/logs/02_dev_60.txt

echo "== 3. gate: every model must give replies the frozen parser can read on at least 90% of the development tasks"
.venv/bin/python - "$E/results_dev" "$MODELS" <<'PY' 2>&1 | tee $E/logs/03_dev_gate.txt
import json, sys
from pathlib import Path
root, models = Path(sys.argv[1]), sys.argv[2].split(",")
ok = True
for m in models:
    for run in (m, f"{m}__blind"):
        rows = [json.loads(l) for l in (root / "predictions" / f"{run}.jsonl").read_text().splitlines() if l.strip()]
        readable = sum(1 for r in rows if r.get("outcome") not in ("invalid", "no_response", None))   # scored as an answer or an abstention
        share = readable / max(len(rows), 1)
        print(f"{run:32} {readable}/{len(rows)} readable ({share:.0%})")
        ok &= share >= 0.9 and len(rows) > 0
print("GATE", "PASSED" if ok else "NOT PASSED: stopping before any held-out request")
sys.exit(0 if ok else 3)
PY

echo "== 4. freeze the protocol (never overwritten): dataset hash, prompt, model settings, subset, pinned code"
if [ ! -f $PROTO ]; then
  $V freeze-protocol $CFG --models $MODELS --subset protocol/subsets/test_pilot_300_seed7.json --out $PROTO \
     --notes "Phase 7: frontier Claude family on the 300 held-out tasks of protocol v1; same prompt, settings and scoring." 2>&1 | tee $E/logs/04_freeze.txt
else
  echo "protocol already frozen: $PROTO" | tee $E/logs/04_freeze.txt
fi

echo "== 5. the 300 held-out tasks, with the image and with it withheld (stored replies are reused on a re-run)"
$V check-providers $CFG --models $MODELS 2>&1 | tee $E/logs/05_check_providers_heldout_root.txt
$V evaluate $CFG --subset protocol/subsets/test_pilot_300_seed7.json --protocol $PROTO --models $MODELS --also-blind 2>&1 | tee $E/logs/06_heldout_300.txt

echo "== 6. metrics, failure classes, report"
$V metrics  $CFG 2>&1 | tee $E/logs/07_metrics.txt
$V failures $CFG 2>&1 | tee $E/logs/08_failures.txt
$V report   $CFG 2>&1 | tee $E/logs/09_report.txt

echo "== 7. all evaluated systems against the reference on the same task ids"
R=$E/results
$V cross-model --config configs/v3.yaml --reference "claude-opus-5-5=results_real:claude-opus-5-5" \
   --model "claude-fable-5-2=$R:claude-fable-5-2" --model "claude-sonnet-5-5=$R:claude-sonnet-5-5" --model "claude-haiku-5-5=$R:claude-haiku-5-5" \
   --model "qwen2.5-vl-7b-instruct=experiments/phase4_open_weight/results:qwen2.5-vl-7b-instruct" \
   --model "gemma-3-4b-it=experiments/phase4_open_weight/results:gemma-3-4b-it" \
   --model "gemma-3-4b-it-unquantized=experiments/phase4_open_weight/results:gemma-3-4b-it-unquantized" \
   --out $E/comparison 2>&1 | tee $E/logs/10_cross_model.txt
echo "done: results in $R, comparison in $E/comparison"
