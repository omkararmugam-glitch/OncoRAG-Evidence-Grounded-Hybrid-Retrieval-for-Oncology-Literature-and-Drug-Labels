"""
Run every corpus_lint detector over the indexed corpus and write the report.

  python scripts/corpus_lint.py                    full run, writes the report
  python scripts/corpus_lint.py --limit 300        a quick smoke run
  python scripts/corpus_lint.py --only encoding    one class

Outputs
  evaluation/results/corpus_lint.json       counts per class x tier x source, notes
  evaluation/results/corpus_lint_report.md  the table plus 10 examples per class
                                            beside the raw source text
  data/cache/corpus_lint_hits.json.gz       every hit (for labelling; not committed)
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import sys
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_lint import Corpus, run_all  # noqa: E402
from src.corpus_raw import locate_raw, strip_markup  # noqa: E402

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"


def raw_beside(corpus: Corpus, doc_id: str, match: str) -> str:
    doc = next((d for d in corpus.docs if d.doc_id == doc_id), None)
    if doc is None or doc.row is None:
        return "(raw not located: no manifest row)"
    raw, how = locate_raw(doc.source, doc.row)
    if raw is None:
        return f"(raw not located: {how})"
    raw = strip_markup(raw)
    toks = re.findall(r"[^\W_]+", match)[:4]
    if not toks:
        return "(no word to anchor on)"
    pat = r"[\W_]*".join(re.escape(t) for t in toks)
    m = re.search(pat, raw, re.I) or re.search(re.escape(toks[0]), raw, re.I)
    if not m:
        return "(match not found in raw: this text is not in the raw download)"
    seg = raw[max(0, m.start() - 70): m.end() + 110]
    return re.sub(r"\s+", " ", seg)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--no-report", action="store_true")
    ap.add_argument("--out-suffix", default="")
    args = ap.parse_args()

    t0 = time.time()
    corpus = Corpus.load(limit=args.limit)
    den = corpus.denominators()
    print(f"loaded {len(corpus.docs):,} documents, {len(corpus.chunks):,} chunks in {time.time() - t0:.0f}s", flush=True)
    results = run_all(corpus, args.only)
    print(f"detectors done in {time.time() - t0:.0f}s", flush=True)

    summary: dict = {"documents": len(corpus.docs), "chunks": len(corpus.chunks),
                     "denominators": {k: dict(v) for k, v in den.items()}, "classes": {}}
    for name, res in results.items():
        kinds = Counter(h.kind for h in res.hits)
        summary["classes"][name] = {
            "description": res.description, "hits": len(res.hits), "documents_affected": res.docs(),
            "by_kind": dict(kinds), "by_tier": dict(res.by("tier")), "by_source": dict(res.by("source")),
            "documents_affected_by_source": {
                s: len({h.doc_id for h in res.hits if h.source == s}) for s in den["docs_by_source"]},
            "notes": {k: v for k, v in res.notes.items() if not isinstance(v, list) or len(v) <= 200},
        }
    suffix = args.out_suffix
    (RESULTS / f"corpus_lint{suffix}.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    hits_path = Path(CONFIG.project_root) / "data" / "cache" / f"corpus_lint_hits{suffix}.json.gz"
    with gzip.open(hits_path, "wt", encoding="utf-8") as fh:
        json.dump({n: [asdict(h) for h in r.hits] for n, r in results.items()}, fh)
    cand = results.get("boilerplate")
    if cand:
        (RESULTS / f"boilerplate_candidates{suffix}.json").write_text(
            json.dumps(cand.notes.get("frequency_candidates", []), indent=1), encoding="utf-8")

    if not args.no_report:
        write_report(corpus, results, summary, suffix)
    for name, c in summary["classes"].items():
        top = dict(sorted(c["by_kind"].items(), key=lambda x: -x[1])[:5])
        print(f"  {name:13} hits {c['hits']:>7,}  documents {c['documents_affected']:>5,}  {top}")
    return 0


def write_report(corpus: Corpus, results: dict, summary: dict, suffix: str) -> None:
    den = summary["denominators"]
    tiers = sorted(den["docs_by_tier"])
    sources = sorted(den["docs_by_source"])
    rng = random.Random(42)
    L = ["# Corpus lint report", "",
         f"{summary['documents']:,} indexed documents, {summary['chunks']:,} chunks (archived documents are not "
         "indexed and are not linted). Counts are hits; the rate is documents with at least one hit over "
         "documents in that tier or source.", "",
         "## Defect class by tier (documents affected / documents, hits)", "",
         "| Class | " + " | ".join(tiers) + " | Total hits |", "|---|" + "---:|" * (len(tiers) + 1)]
    for name, res in results.items():
        cells = []
        for t in tiers:
            ids = {h.doc_id for h in res.hits if h.tier == t}
            hits = sum(1 for h in res.hits if h.tier == t)
            pct = 100 * len(ids) / max(1, den["docs_by_tier"][t])
            cells.append(f"{len(ids)}/{den['docs_by_tier'][t]} ({pct:.1f}%), {hits:,}")
        L.append(f"| {name} | " + " | ".join(cells) + f" | {len(res.hits):,} |")
    L += ["", "## Defect class by source (documents affected / documents)", "",
          "| Class | " + " | ".join(sources) + " |", "|---|" + "---:|" * len(sources)]
    for name, res in results.items():
        cells = []
        for s in sources:
            ids = {h.doc_id for h in res.hits if h.source == s}
            pct = 100 * len(ids) / max(1, den["docs_by_source"][s])
            cells.append(f"{len(ids)}/{den['docs_by_source'][s]} ({pct:.1f}%)")
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    for name, res in results.items():
        c = summary["classes"][name]
        kinds_txt = ", ".join(f"`{k}` {v:,}" for k, v in sorted(c["by_kind"].items(), key=lambda x: -x[1])) or "none"
        L += ["", f"## {name}", "", res.description, "",
              f"Hits {len(res.hits):,} in {res.docs():,} documents. By kind: {kinds_txt}", ""]
        for key, value in res.notes.items():
            if isinstance(value, (int, float)):
                L.append(f"- {key}: {value:,}")
            elif isinstance(value, dict) and len(json.dumps(value)) < 1500:
                L.append(f"- {key}: `{json.dumps(value)}`")
        by_kind: dict[str, list] = {}
        for h in res.hits:
            by_kind.setdefault(h.kind, []).append(h)
        picks = []
        kinds = list(by_kind)
        i = 0
        while len(picks) < 10 and kinds:
            k = kinds[i % len(kinds)]
            pool = by_kind[k]
            picks.append(pool.pop(rng.randrange(len(pool))))
            if not pool:
                kinds.remove(k)
                i -= 1
            i += 1
        if picks:
            L += ["", "Examples (cleaned text beside the raw source):", ""]
            for n, h in enumerate(picks, 1):
                raw = raw_beside(corpus, h.doc_id, h.extra.get("match") or h.example.strip("…"))
                L += [f"{n}. `{h.kind}` · `{h.doc_id}`" + (f" · chunk `{h.chunk_id}`" if h.chunk_id else ""),
                      f"   - cleaned: {h.example[:230]}", f"   - raw: {raw[:230]}"]
    (RESULTS / f"corpus_lint_report{suffix}.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
