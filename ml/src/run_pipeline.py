"""Run the full ML + ingestion pipeline end to end.

Usage (from repo root):
  .venv/bin/python ml/src/run_pipeline.py            # Linux/macOS
  .venv\\Scripts\\python ml\\src\\run_pipeline.py      # Windows
Add --refresh to re-geocode and re-fetch weather instead of using caches.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ingest  # noqa: E402
import prepare_data  # noqa: E402
import train  # noqa: E402


def main() -> None:
    prepare_data.main(refresh="--refresh" in sys.argv)
    train.main()
    print(ingest.ingest())


if __name__ == "__main__":
    main()
