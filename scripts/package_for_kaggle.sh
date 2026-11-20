#!/usr/bin/env bash
# Zip the source tree (no datasets, results or environments) for upload as a Kaggle dataset named "visiprobe-src".
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
rm -f dist/visiprobe-src.zip
zip -qr dist/visiprobe-src.zip pyproject.toml requirements.txt README.md Makefile .env.example configs src tests scripts notebooks docs protocol \
  -x '*/__pycache__/*' '*.egg-info/*' '*.pyc'
ls -lh dist/visiprobe-src.zip
