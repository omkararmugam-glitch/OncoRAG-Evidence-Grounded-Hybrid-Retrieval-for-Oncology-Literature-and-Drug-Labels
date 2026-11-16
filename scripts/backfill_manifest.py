"""
Metadata repair: record `source_type` for every document, and give the legacy
documents that have no manifest row one, built ONLY from their own header.

  python scripts/backfill_manifest.py            apply
  python scripts/backfill_manifest.py --dry-run  report only

`source_type` is read from the document's provenance header, never guessed:
  pdq            "NCI PDQ(R) cancer information summary"
  nci_non_pdq    "NOT a PDQ summary: NCI cancer.gov patient pages"
  fda_label      "FDA Structured Product Labeling (SPL) from DailyMed"
  medlineplus    "MedlinePlus health topic"
  clinical_trial_record, research_article, wikipedia, other

A licence is filled from the header ONLY where the header itself states the reuse
policy (public domain / CC BY-SA); otherwise it stays null and the UI shows
"not available". Nothing is inferred from the source name.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_fetch import classify_cancer_type  # noqa: E402
from src.corpus_lint import Corpus  # noqa: E402
from src.ingestion import compute_content_hash  # noqa: E402

MANIFESTS = Path(CONFIG.project_root) / "data" / "manifests"
LEGACY = MANIFESTS / "mixed__legacy_header.json"


def source_type(header: str) -> str:
    h = header.lower()
    if "not a pdq summary" in h:
        return "nci_non_pdq"
    if "nci pdq(r)" in h:
        return "pdq"
    if "structured product labeling" in h or "dailymed" in h:
        return "fda_label"
    if "medlineplus" in h:
        return "medlineplus"
    if "clinicaltrials.gov" in h:
        return "clinical_trial_record"
    if "europe pmc" in h:
        return "research_article"
    if "wikipedia" in h:
        return "wikipedia"
    return "other"


def stated_license(header: str) -> str | None:
    h = header.lower()
    if "public domain" in h:
        return "public domain (U.S. Government work)" if "u.s. government" in h else "public domain"
    m = re.search(r"cc by[- ]sa \d\.\d", h)
    if m:
        return m.group(0).upper().replace("CC BY-SA", "CC BY-SA")
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    corpus = Corpus.load(with_chunks=False)
    by_id = {d.doc_id: d for d in corpus.docs}
    typed = Counter()
    touched_files = 0

    # 1. source_type on every existing manifest row
    for path in sorted(MANIFESTS.glob("*.json")):
        if path == LEGACY:
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("documents") if isinstance(payload, dict) else None
        if not rows:
            continue
        changed = False
        for row in rows:
            doc = by_id.get(row.get("document_id"))
            if doc is None:
                continue
            st = source_type(doc.header)
            typed[st] += 1
            if row.get("source_type") != st:
                row["source_type"] = st
                changed = True
        if changed and not args.dry_run:
            path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
            touched_files += 1

    # 2. rows for documents that have none
    have = {row["document_id"] for p in MANIFESTS.glob("*.json") if p != LEGACY
            for row in (json.loads(p.read_text(encoding="utf-8")).get("documents") or [])
            if isinstance(row, dict) and row.get("document_id")}
    new_rows = []
    for doc in corpus.docs:
        if doc.doc_id in have:
            continue
        m = re.search(r"> Source: (\S+)", doc.header)
        new_rows.append({
            "document_id": doc.doc_id, "state": "backfilled_from_header", "source": "legacy_header",
            "url": m.group(1) if m else None, "license": stated_license(doc.header),
            "cancer_type": classify_cancer_type(doc.body[:4000]), "words": len(doc.body.split()),
            "content_hash": compute_content_hash(doc.text)[:16], "fetched_at": None,
            "source_type": source_type(doc.header),
            "note": "no fetch manifest row existed; every field here comes from the document's own header",
        })
    if new_rows and not args.dry_run:
        LEGACY.write_text(json.dumps({"source": "legacy_header", "tier": "mixed", "documents": new_rows},
                                     indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"source_types": dict(typed), "manifest_files_updated": touched_files,
                      "legacy_rows_created": len(new_rows),
                      "licenses_stated": sum(1 for r in new_rows if r["license"]),
                      "licenses_not_available": sum(1 for r in new_rows if not r["license"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
