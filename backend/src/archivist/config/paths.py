"""Stable checkout locations, independent of the caller's working directory.

Plain language:
    Find the checkout and source directories reliably even when a command is launched from a
    different working folder.

Technical role:
    Derive repository, backend, and source-root Path constants from this module location.
    Runtime modules remain responsible for their supported ARCHIVIST_DATA_ROOT overrides.

Implementation notes:
Runtime modules continue applying their existing ARCHIVIST_DATA_ROOT overrides.
Moving Python files must not move the manuscript, index, .env, or runtime stores.
"""

from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
BACKEND_ROOT = REPOSITORY_ROOT / "backend"
SOURCE_ROOT = BACKEND_ROOT / "src"
