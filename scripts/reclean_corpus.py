"""
Re-clean cached raw downloads with the CURRENT cleaners.

  python scripts/reclean_corpus.py --verify            how many stored documents the
                                                       current cleaners reproduce byte for byte
  python scripts/reclean_corpus.py --apply             rewrite the documents that differ
  python scripts/reclean_corpus.py --repair-text       apply the text-level repairs
                                                       (src/corpus_repair.py) to stored documents

Run --verify BEFORE changing a cleaner: the baseline must be reproducible, or a
later difference cannot be attributed to the change. --apply and --repair-text
write a change report (evaluation/results/reclean_report.json) listing, per
class of change, the words removed and the documents touched.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_lint import Corpus  # noqa: E402
from src.reclean import regenerate  # noqa: E402

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"


def verify(sources: set[str]) -> dict:
    corpus = Corpus.load(with_chunks=False)
    stats: dict[str, Counter] = defaultdict(Counter)
    first_diff: dict[str, str] = {}
    for doc in corpus.docs:
        if doc.source not in sources:
            continue
        new = regenerate(doc)
        if new is None:
            stats[doc.source]["not_regenerable"] += 1
        elif new == doc.text:
            stats[doc.source]["identical"] += 1
        else:
            stats[doc.source]["differs"] += 1
            if doc.source not in first_diff:
                diff = list(difflib.unified_diff(doc.text.split("\n"), new.split("\n"), lineterm="", n=0))[:12]
                first_diff[doc.source] = doc.doc_id + "\n" + "\n".join(diff)
    out = {s: dict(c) for s, c in stats.items()}
    (RESULTS / "reclean_baseline.json").write_text(json.dumps({"counts": out, "first_diff": first_diff}, indent=1),
                                                   encoding="utf-8")
    return {"counts": out, "first_diff": first_diff}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--repair-text", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="apply + repair in memory, write nothing, report")
    ap.add_argument("--sources", nargs="*", default=["dailymed", "wikipedia"])
    args = ap.parse_args()
    if args.verify:
        result = verify(set(args.sources))
        print(json.dumps(result["counts"], indent=1))
        for source, diff in result["first_diff"].items():
            print(f"\n--- first difference, {source}:\n{diff}")
        return 0
    from src.corpus_repair_cli import apply_changes

    if args.dry_run:
        return apply_changes(apply=True, repair_text=True, sources=set(args.sources), write=False)
    return apply_changes(apply=args.apply, repair_text=args.repair_text, sources=set(args.sources))


if __name__ == "__main__":
    raise SystemExit(main())
