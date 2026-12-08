"""Vercel serverless entrypoint for the VisiProbe Starlette JSON API."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Vercel's deployment filesystem is read-only; direct workspace writes to /tmp when running on Vercel.
if os.environ.get("VERCEL") and not os.environ.get("VISIPROBE_WORKSPACE"):
    os.environ["VISIPROBE_WORKSPACE"] = "/tmp/visiprobe_workspace"

from visiprobe.api.app import create_app  # noqa: E402

app = create_app()
