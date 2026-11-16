"""
Run the ingestion quality gate on the real corpus, on its own.

  python scripts/run_quality_gate.py

Exit status 0 when the gate passes, 3 when it fails: usable as a pre-index check
and as a CI step wherever data/documents exists. A check that cannot run (no raw
cache) prints SKIPPED and does not pass silently.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.corpus_lint import Corpus  # noqa: E402
from src.quality_gate import run_gate  # noqa: E402


def main() -> int:
    corpus = Corpus.load(with_chunks=False)
    result = run_gate(corpus)
    print(result.summary())
    return 0 if result.passed else 3


if __name__ == "__main__":
    raise SystemExit(main())
