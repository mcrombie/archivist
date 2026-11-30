#!/usr/bin/env python3
"""CLI entry point for the bounded product latency smoke.

Plain language:
    Start the fixed three-question product timing diagnostic from the terminal when its declared
    run is authorized.

Technical role:
    Add the checkout's backend source directory to the import path and delegate CLI handling to
    product_latency_smoke.main. The evaluation module owns attempt, usage, and reporting
    behavior.
"""

from __future__ import annotations

import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = BASE_DIR / "backend" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from archivist.evaluation.product_latency_smoke import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
