#!/usr/bin/env python3
"""CLI entry point for the paired Standard-versus-Fast latency comparison.

Plain language:
    Start the small comparison of Standard and Fast response times from the terminal when its
    declared run is authorized.

Technical role:
    Add the checkout's backend source directory to the import path and delegate CLI handling to
    product_fast_latency_comparison.main. Scheduling, spending limits, and artifact rules live
    in that evaluation module.
"""

from __future__ import annotations

import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = BASE_DIR / "backend" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from archivist.evaluation.product_fast_latency_comparison import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
