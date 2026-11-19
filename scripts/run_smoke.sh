#!/usr/bin/env bash
# Fast self-check: unit tests, then a tiny end-to-end run in a temporary directory.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
"$PY" -m pytest -q
"$PY" -m visiprobe.cli smoke --scenes 2
