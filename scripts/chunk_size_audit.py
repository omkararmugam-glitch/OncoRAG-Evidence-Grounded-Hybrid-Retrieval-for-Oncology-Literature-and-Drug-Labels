"""
Audit the chunk-size distribution, and in particular the very small chunks.

    python scripts/chunk_size_audit.py
    python scripts/chunk_size_audit.py --threshold 25 --examples 8

WHY THIS EXISTS
---------------
`scripts/build_index.py` reported "tokens per chunk: min 1" on the 4,000-
document corpus, against a `MIN_CHUNK_TOKENS` of 25. That is not a bug in the
merge rule - `src/chunking.py` deliberately keeps a short section rather than
losing its text in two cases:

  1. a short section at the END of a document has nothing to merge forward
     into (chunking.py: "trailing small section: keep it rather than lose the
     text");
  2. a short section merges into the next one only when the next is a
     SUB-section of it, so a short section followed by an unrelated sibling is
     emitted on its own.

Both are the right call for not silently dropping text. But a one-token chunk
is still a retrievable unit that can match a query and answer nothing, and at
85,000 chunks "how many of these are there" stopped being a question anyone
could answer by looking. This script answers it per tier, so the cost of that
design decision is a number rather than an impression.

It changes nothing. It reports.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.measure import percentile

configure_stdout()


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the chunk-size distribution")
    parser.add_argument("--threshold", type=int, default=CONFIG.min_chunk_tokens,
                        help="count chunks below this many tokens "
                             f"(default MIN_CHUNK_TOKENS = {CONFIG.min_chunk_tokens})")
    parser.add_argument("--examples", type=int, default=6)
    parser.add_argument("--json", default="evaluation/results/chunk_size_audit.json")
    args = parser.parse_args()

    path = Path(CONFIG.metadata_path)
    if not path.exists():
        raise SystemExit(f"No chunk metadata at {path}. Run build_index.py first.")

    payload = json.loads(path.read_text(encoding="utf-8"))
    chunks = payload["chunks"]

    tokens = [c.get("token_count", 0) for c in chunks]
    by_tier: dict[str, list[int]] = defaultdict(list)
    tiny_by_tier: Counter = Counter()
    tiny_examples: dict[str, list[dict]] = defaultdict(list)
    is_last_chunk: dict[str, int] = {}
    for chunk in chunks:
        document = chunk["document_id"]
        index = int(chunk["chunk_id"].rsplit("::", 1)[1])
        is_last_chunk[document] = max(is_last_chunk.get(document, -1), index)

    tiny_trailing = 0
    for chunk in chunks:
        count = chunk.get("token_count", 0)
        by_tier[chunk["source_tier"]].append(count)
        if count < args.threshold:
            tiny_by_tier[chunk["source_tier"]] += 1
            index = int(chunk["chunk_id"].rsplit("::", 1)[1])
            if index == is_last_chunk[chunk["document_id"]]:
                tiny_trailing += 1
            if len(tiny_examples[chunk["source_tier"]]) < args.examples:
                tiny_examples[chunk["source_tier"]].append({
                    "chunk_id": chunk["chunk_id"],
                    "section": chunk["section"][:70],
                    "tokens": count,
                    "text": " ".join(chunk["text"].split())[:160],
                })

    width = 100
    print("=" * width)
    print("  Chunk-size audit")
    print("=" * width)
    print(f"  Chunks            : {len(chunks):,}")
    print(f"  MIN_CHUNK_TOKENS  : {CONFIG.min_chunk_tokens}  "
          f"(CHUNK_SIZE_TOKENS {CONFIG.chunk_size_tokens})")
    print(f"  Threshold audited : {args.threshold}")
    print("=" * width)
    print()
    print(f"  {'TIER':<24} {'CHUNKS':>8} {'MIN':>5} {'P05':>6} {'MED':>6} "
          f"{'P95':>6} {'MAX':>5} {'< THRESHOLD':>12} {'%':>7}")
    print(f"  {'-' * 24} {'-' * 8} {'-' * 5} {'-' * 6} {'-' * 6} {'-' * 6} "
          f"{'-' * 5} {'-' * 12} {'-' * 7}")
    rows = {}
    for tier in sorted(by_tier):
        values = [float(v) for v in by_tier[tier]]
        tiny = tiny_by_tier[tier]
        rows[tier] = {
            "chunks": len(values),
            "min": int(min(values)),
            "p05": round(percentile(values, 0.05), 1),
            "median": round(percentile(values, 0.50), 1),
            "p95": round(percentile(values, 0.95), 1),
            "max": int(max(values)),
            "below_threshold": tiny,
            "below_threshold_percent": round(100 * tiny / len(values), 2),
        }
        r = rows[tier]
        print(f"  {tier:<24} {r['chunks']:>8,} {r['min']:>5} {r['p05']:>6.0f} "
              f"{r['median']:>6.0f} {r['p95']:>6.0f} {r['max']:>5} "
              f"{tiny:>12,} {r['below_threshold_percent']:>6.2f}%")

    total_tiny = sum(tiny_by_tier.values())
    all_values = [float(v) for v in tokens]
    print()
    print(f"  TOTAL below {args.threshold} tokens: {total_tiny:,} / {len(chunks):,} "
          f"= {100 * total_tiny / len(chunks):.2f}%")
    print(f"  Of those, {tiny_trailing:,} are the LAST chunk of their document "
          f"({100 * tiny_trailing / max(total_tiny, 1):.0f}%), which is the case "
          f"chunking.py keeps deliberately rather than lose the text.")
    print(f"  Whole corpus: min {int(min(all_values))}, "
          f"median {percentile(all_values, 0.5):.0f}, "
          f"p95 {percentile(all_values, 0.95):.0f}, max {int(max(all_values))}")

    print()
    print("  EXAMPLES of chunks below the threshold")
    for tier in sorted(tiny_examples):
        print(f"\n  {tier}")
        for example in tiny_examples[tier]:
            print(f"    [{example['tokens']:>3} tok] {example['chunk_id'][:58]}")
            print(f"              section: {example['section']}")
            print(f"              text   : {example['text']}")

    out = Path(args.json)
    if not out.is_absolute():
        out = CONFIG.project_root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "chunks": len(chunks),
        "min_chunk_tokens_config": CONFIG.min_chunk_tokens,
        "threshold_audited": args.threshold,
        "by_tier": rows,
        "total_below_threshold": total_tiny,
        "total_below_threshold_percent": round(100 * total_tiny / len(chunks), 2),
        "below_threshold_that_are_trailing": tiny_trailing,
        "corpus": {
            "min": int(min(all_values)),
            "median": round(percentile(all_values, 0.5), 1),
            "p95": round(percentile(all_values, 0.95), 1),
            "max": int(max(all_values)),
        },
        "examples": {tier: items for tier, items in tiny_examples.items()},
        "note": "Small chunks are a deliberate consequence of not dropping "
                "text: chunking.py keeps a trailing short section and emits a "
                "short section that has no sub-section to merge into. This "
                "audit reports the cost; it changes nothing.",
    }, indent=2), encoding="utf-8")
    print()
    print(f"  Written: {out}")
    print("=" * width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
