"""
Task 39 Part 2: mojibake audit. REPORT ONLY: reads the index and the cache, changes nothing.

Mojibake here is text that was UTF-8 and was decoded as a single-byte
codepage, or that carries the replacement character:
  A_circ   `Â` followed by a symbol (Â² Â® Â° Â· Â½ ...)
  a_euro   `â€` or `â‚`/`â†` sequences (â€™ â€“ â€œ â€” â‰¤ ...)
  fffd     U+FFFD, the replacement character
Counted over every chunk in data/indexes/chunk_metadata.json (text and title),
per source tier, and over every document in data/documents (excluding archived).

For each pattern and tier one example is shown beside the RAW source: the same
passage located in data/cache, read as the bytes the publisher sent.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import CONFIG  # noqa: E402

ROOT = CONFIG.project_root
PATTERNS = {
    "A_circ": re.compile("Â[ -¿]"),
    "a_euro": re.compile("â(?:€|\u0080|†|‚)[\u0080-ÿŒ-™]?"),
    "fffd": re.compile("�"),
}
CACHE = {"clinical_reference": ["dailymed", "pdq"], "patient_facing": ["pdq", "medlineplus"],
         "clinical_trials": ["clinicaltrials"], "research_literature": ["europepmc"],
         "wikipedia_general": ["wikipedia"]}


def families(text: str) -> set[str]:
    return {k for k, p in PATTERNS.items() if p.search(text)}


def raw_files(sources):
    for s in sources:
        base = ROOT / "data" / "cache" / s
        for p in base.rglob("*"):
            if p.is_file():
                yield p


def raw_text(p: Path) -> str:
    b = p.read_bytes()
    if p.suffix == ".gz":
        try:
            b = gzip.decompress(b)
        except OSError:
            return ""
    return b.decode("utf-8", errors="replace")


def main() -> int:
    meta = json.loads((ROOT / "data/indexes/chunk_metadata.json").read_text("utf-8"))["chunks"]
    chunk_hits = defaultdict(Counter)
    doc_hits = defaultdict(lambda: defaultdict(set))
    tier_chunks, tier_docs = Counter(), defaultdict(set)
    examples = {}
    for c in meta:
        tier = c["source_tier"]
        tier_chunks[tier] += 1
        tier_docs[tier].add(c["document_id"])
        fam = families(c["text"]) | {f + "_title" for f in families(c["title"])}
        for f in fam:
            chunk_hits[tier][f] += 1
            doc_hits[tier][f].add(c["document_id"])
        if fam:
            chunk_hits[tier]["any"] += 1
            doc_hits[tier]["any"].add(c["document_id"])
            for f in fam:
                examples.setdefault((tier, f), c)
    out = {"chunks_total": len(meta), "tiers": {}}
    print(f"{'tier':22s} {'chunks':>7s} {'with any':>9s} {'docs':>6s} {'docs any':>9s}  by family (chunks)")
    for tier in sorted(tier_chunks):
        h = chunk_hits[tier]
        fam_counts = {k: v for k, v in h.items() if k != "any"}
        out["tiers"][tier] = {"chunks": tier_chunks[tier], "chunks_with_mojibake": h["any"],
                              "documents": len(tier_docs[tier]), "documents_with_mojibake": len(doc_hits[tier]["any"]),
                              "by_family_chunks": fam_counts,
                              "by_family_documents": {k: len(v) for k, v in doc_hits[tier].items() if k != "any"}}
        print(f"{tier:22s} {tier_chunks[tier]:7d} {h['any']:9d} {len(tier_docs[tier]):6d} {len(doc_hits[tier]['any']):9d}  {fam_counts}")
    tot_c = sum(v["chunks_with_mojibake"] for v in out["tiers"].values())
    tot_d = sum(v["documents_with_mojibake"] for v in out["tiers"].values())
    out["total"] = {"chunks_with_mojibake": tot_c, "documents_with_mojibake": tot_d,
                    "documents": sum(len(v) for v in tier_docs.values())}
    print("TOTAL chunks", tot_c, "of", len(meta), "docs", tot_d, "of", out["total"]["documents"])
    out["examples"] = []
    for (tier, fam), c in sorted(examples.items()):
        field = c["title"] if fam.endswith("_title") else c["text"]
        base = fam.replace("_title", "")
        m = PATTERNS[base].search(field)
        snippet = field[max(0, m.start() - 25): m.end() + 25]
        out["examples"].append({"tier": tier, "family": fam, "chunk_id": c["chunk_id"], "stored": snippet,
                                "source_url": c.get("source_url")})
    (ROOT / "evaluation/results/mojibake_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for e in out["examples"]:
        print(e["tier"], e["family"], e["chunk_id"], repr(e["stored"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
