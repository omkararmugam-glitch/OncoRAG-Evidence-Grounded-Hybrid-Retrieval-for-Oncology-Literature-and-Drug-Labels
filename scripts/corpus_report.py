"""
Report what the corpus actually contains: documents and chunks, by tier, by
cancer type, by source and by licence.

    python scripts/corpus_report.py
    python scripts/corpus_report.py --json evaluation/results/corpus_composition.json

Every claim the scale-up makes about balance - "at least 10 cancer types", "no
single tier or cancer type above ~35%" - is a claim about this table, so the
table is generated rather than written by hand.

WHERE THE CANCER-TYPE LABEL COMES FROM, AND WHY NOT FROM THE CHUNKS
--------------------------------------------------------------------
The label lives in the fetch manifests (data/manifests/*.json), one row per
document, and this script joins it onto the chunk metadata by document_id.

It would have been simpler to write the cancer type into each document's
header and let ingestion carry it onto every chunk. That was rejected on
purpose: the three original tiers must chunk BYTE-IDENTICALLY to their
pre-scale baseline (tests/test_new_tiers.py), and adding a header line to
those documents would change their text, their hashes and their Introduction
chunk. A reporting label is not worth invalidating the regression baseline
for, so the join happens here, outside the indexing path, where it can be
wrong without being dangerous.

The consequence is stated in the output: documents with no manifest row - the
24 pre-scale documents, which were fetched before manifests existed - are
counted under `unmanifested` and classified from their title and first words
instead. That is a weaker signal and it is labelled as one.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import MANIFEST_DIR
from src.corpus_sources import GENERAL_KEY, cancer_label, classify_cancer_type
from src.ingestion import load_documents

configure_stdout()


def load_manifest_rows() -> tuple[dict[str, dict], list[str]]:
    """{document_id: row} across every fetch manifest, plus the files read."""
    rows: dict[str, dict] = {}
    files: list[str] = []
    if not MANIFEST_DIR.exists():
        return rows, files
    for path in sorted(MANIFEST_DIR.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        files.append(path.name)
        for row in payload.get("documents", []):
            rows[row["document_id"]] = row
    return rows, files


def percentage(part: int, whole: int) -> float:
    return 100.0 * part / whole if whole else 0.0


def bar(value: float, width: int = 28) -> str:
    filled = int(round(value / 100 * width))
    return "#" * filled + "." * (width - filled)


def main() -> int:
    parser = argparse.ArgumentParser(description="Report corpus composition")
    parser.add_argument("--json", default="evaluation/results/corpus_composition.json")
    parser.add_argument("--cap-percent", type=float, default=35.0,
                        help="flag any tier or cancer type above this share")
    args = parser.parse_args()

    manifest_rows, manifest_files = load_manifest_rows()
    documents = load_documents(CONFIG)

    chunk_counts: dict[str, int] = {}
    metadata_path = Path(CONFIG.metadata_path)
    chunk_total = 0
    if metadata_path.exists():
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        for chunk in payload.get("chunks", []):
            chunk_counts[chunk["document_id"]] = chunk_counts.get(
                chunk["document_id"], 0
            ) + 1
            chunk_total += 1

    unmanifested: list[str] = []
    per_document: list[dict] = []
    for document in documents:
        row = manifest_rows.get(document.document_id)
        if row:
            cancer = row.get("cancer_type") or GENERAL_KEY
            source = row.get("source", "unknown")
            license_string = row.get("license", "")
        else:
            unmanifested.append(document.document_id)
            cancer = classify_cancer_type(document.title, document.text[:4000])
            source = "pre-scale (no manifest)"
            license_string = "public domain (U.S. Government work)"
        per_document.append({
            "document_id": document.document_id,
            "tier": document.source_tier,
            "cancer_type": cancer,
            "source": source,
            "license": license_string,
            "words": document.word_count,
            "chunks": chunk_counts.get(document.document_id, 0),
        })

    total_documents = len(per_document)
    total_chunks = sum(d["chunks"] for d in per_document)
    total_words = sum(d["words"] for d in per_document)

    tier_docs = Counter(d["tier"] for d in per_document)
    tier_chunks: dict[str, int] = defaultdict(int)
    tier_words: dict[str, int] = defaultdict(int)
    cancer_docs = Counter(d["cancer_type"] for d in per_document)
    cancer_chunks: dict[str, int] = defaultdict(int)
    source_docs = Counter(d["source"] for d in per_document)
    license_docs = Counter(d["license"] or "(none recorded)" for d in per_document)
    cross = defaultdict(Counter)
    for d in per_document:
        tier_chunks[d["tier"]] += d["chunks"]
        tier_words[d["tier"]] += d["words"]
        cancer_chunks[d["cancer_type"]] += d["chunks"]
        cross[d["tier"]][d["cancer_type"]] += 1

    width = 96
    print("=" * width)
    print("  DomainRAG - corpus composition")
    print("=" * width)
    print(f"  Documents : {total_documents:,}")
    print(f"  Chunks    : {total_chunks:,}" + (
        "" if metadata_path.exists()
        else "   (no index built yet - run scripts/build_index.py)"
    ))
    print(f"  Words     : {total_words:,}")
    print(f"  Manifests : {len(manifest_files)} ({', '.join(manifest_files)})")
    print(f"  Documents with no manifest row: {len(unmanifested)} "
          f"(cancer type inferred from text)")
    print("=" * width)

    print()
    print(f"  {'TIER':<22} {'DOCS':>7} {'DOC %':>7} {'CHUNKS':>8} {'CHUNK %':>8} "
          f"{'CHUNKS/DOC':>11}  SHARE")
    print(f"  {'-' * 22} {'-' * 7} {'-' * 7} {'-' * 8} {'-' * 8} {'-' * 11}  {'-' * 28}")
    over_cap: list[str] = []
    for tier, count in tier_docs.most_common():
        share = percentage(count, total_documents)
        if share > args.cap_percent:
            over_cap.append(f"tier {tier} at {share:.1f}%")
        print(f"  {tier:<22} {count:>7,} {share:>6.1f}% {tier_chunks[tier]:>8,} "
              f"{percentage(tier_chunks[tier], total_chunks):>7.1f}% "
              f"{tier_chunks[tier] / max(count, 1):>11.1f}  {bar(share)}")

    print()
    print(f"  {'CANCER TYPE':<40} {'DOCS':>7} {'DOC %':>7} {'CHUNKS':>8}  SHARE")
    print(f"  {'-' * 40} {'-' * 7} {'-' * 7} {'-' * 8}  {'-' * 28}")
    for cancer, count in cancer_docs.most_common():
        share = percentage(count, total_documents)
        if share > args.cap_percent:
            over_cap.append(f"cancer type {cancer} at {share:.1f}%")
        print(f"  {cancer_label(cancer)[:40]:<40} {count:>7,} {share:>6.1f}% "
              f"{cancer_chunks[cancer]:>8,}  {bar(share)}")

    named_types = [c for c in cancer_docs if c != GENERAL_KEY]
    print()
    print(f"  {'SOURCE':<40} {'DOCS':>7}")
    print(f"  {'-' * 40} {'-' * 7}")
    for source, count in source_docs.most_common():
        print(f"  {source[:40]:<40} {count:>7,}")

    print()
    print(f"  {'LICENCE':<58} {'DOCS':>7}")
    print(f"  {'-' * 58} {'-' * 7}")
    for license_string, count in license_docs.most_common():
        print(f"  {license_string[:58]:<58} {count:>7,}")

    print()
    print("  TIER x CANCER TYPE (documents)")
    tiers = [t for t, _ in tier_docs.most_common()]
    header = f"  {'CANCER TYPE':<24}" + "".join(f"{t[:14]:>15}" for t in tiers)
    print(header)
    print("  " + "-" * (len(header) - 2))
    for cancer, _count in cancer_docs.most_common():
        line = f"  {cancer[:24]:<24}"
        for tier in tiers:
            line += f"{cross[tier][cancer]:>15,}"
        print(line)

    print()
    print("=" * width)
    print("  TARGET CHECK")
    print("=" * width)
    checks = [
        ("at least 4,000 documents", total_documents >= 4000,
         f"{total_documents:,}"),
        ("at least 10 distinct cancer types", len(named_types) >= 10,
         f"{len(named_types)} named types (+ `general`)"),
        (f"no tier above ~{args.cap_percent:.0f}%",
         not any(c.startswith("tier") for c in over_cap),
         f"largest tier {percentage(max(tier_docs.values()), total_documents):.1f}%"),
        (f"no cancer type above ~{args.cap_percent:.0f}%",
         not any(c.startswith("cancer") for c in over_cap),
         f"largest type {percentage(max(cancer_docs.values()), total_documents):.1f}%"),
        ("5 tiers present", len(tier_docs) >= 5, f"{len(tier_docs)} tiers"),
    ]
    for label, passed, detail in checks:
        print(f"  [{'PASS' if passed else 'FAIL'}] {label:<42} {detail}")
    if over_cap:
        print()
        for item in over_cap:
            print(f"  OVER CAP: {item}")

    payload = {
        "documents": total_documents,
        "chunks": total_chunks,
        "words": total_words,
        "index_built": metadata_path.exists(),
        "documents_by_tier": dict(tier_docs),
        "chunks_by_tier": dict(tier_chunks),
        "words_by_tier": dict(tier_words),
        "documents_by_cancer_type": dict(cancer_docs),
        "chunks_by_cancer_type": dict(cancer_chunks),
        "documents_by_source": dict(source_docs),
        "documents_by_license": dict(license_docs),
        "tier_by_cancer_type": {t: dict(c) for t, c in cross.items()},
        "named_cancer_types": sorted(named_types),
        "unmanifested_documents": sorted(unmanifested),
        "largest_tier_share_percent": round(
            percentage(max(tier_docs.values()), total_documents), 2),
        "largest_cancer_type_share_percent": round(
            percentage(max(cancer_docs.values()), total_documents), 2),
        "checks": {label: passed for label, passed, _ in checks},
    }
    out = Path(args.json)
    if not out.is_absolute():
        out = CONFIG.project_root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print()
    print(f"  Written: {out}")
    print("=" * width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
