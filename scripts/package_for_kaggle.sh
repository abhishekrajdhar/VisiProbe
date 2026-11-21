#!/usr/bin/env bash
# Zip the source tree (no datasets, results or environments) for upload as a Kaggle dataset named "visiprobe-src".
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
rm -f dist/visiprobe-src.zip
zip -qr dist/visiprobe-src.zip pyproject.toml requirements.txt README.md Makefile .env.example configs src tests scripts notebooks docs protocol \
  experiments/phase3_cross_model/eval_gemini.yaml experiments/phase4_open_weight/*.yaml \
  experiments/phase5_validation/ablation/*.yaml experiments/phase5_validation/ablation/dev_ablation_subset.json \
  experiments/phase6_order_and_review/permutation/*.yaml experiments/phase6_order_and_review/permutation/dev_permutation_subset.json \
  -x '*/__pycache__/*' '*.egg-info/*' '*.pyc'
ls -lh dist/visiprobe-src.zip
