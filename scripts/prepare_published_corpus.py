"""Prepare the hash-verified published PDF locally, without provider calls."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from published_pdf import DEFAULT_REVIEW, PdfPreparationError, write_prepared_corpus  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--review", type=Path, default=DEFAULT_REVIEW)
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = write_prepared_corpus(
            args.pdf, args.target, review_path=args.review, inspect_only=args.inspect_only
        )
    except (PdfPreparationError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 2 if result["status"] == "review_required" else 0


if __name__ == "__main__":
    raise SystemExit(main())
