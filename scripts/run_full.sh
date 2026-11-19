#!/usr/bin/env bash
# Full benchmark build. Resumable: re-run the same command after an interruption.
#   scripts/run_full.sh [workers] [dataset-config] [eval-config]
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
WORKERS="${1:-4}"
CONFIG="${2:-configs/kaggle_full.yaml}"
EVAL="${3:-configs/eval.yaml}"
"$PY" -m visiprobe.cli generate --config "$CONFIG" --workers "$WORKERS"
"$PY" -m visiprobe.cli selftest --config "$CONFIG" --scenes 3
"$PY" -m visiprobe.cli validate --config "$CONFIG"
"$PY" -m visiprobe.cli evaluate --config "$CONFIG" --eval-config "$EVAL"
"$PY" -m visiprobe.cli report   --config "$CONFIG" --eval-config "$EVAL"
