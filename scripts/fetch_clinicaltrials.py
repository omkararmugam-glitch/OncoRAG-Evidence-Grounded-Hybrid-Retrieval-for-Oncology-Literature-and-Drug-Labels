"""
Fetch ClinicalTrials.gov oncology study records into the clinical_trials tier.

    python scripts/fetch_clinicaltrials.py                  # default target
    python scripts/fetch_clinicaltrials.py --target 1400
    python scripts/fetch_clinicaltrials.py --dry-run
    python scripts/fetch_clinicaltrials.py --refresh         # ignore the cache

ClinicalTrials.gov is a U.S. Government work and in the public domain, so the
records can be redistributed without a licence filter - which is why this tier
carries a quota as large as the literature tier while needing none of its
licence machinery.

BALANCE IS ENFORCED, NOT HOPED FOR. The target is split evenly across the 16
cancer types in src/corpus_sources.py and each type is paged until its own
quota is met. Searching "cancer" once and taking the first 1,400 records would
return whatever the registry's relevance ranking favours - in practice heavily
breast and lung - and the corpus-balance cap in the brief would be missed by
construction rather than by accident.

RECORDS ARE PAGED, CACHED PER PAGE, AND RESUMABLE. One cache entry per
(condition, page token) means an interrupted run re-reads the pages it already
had and continues from the first one it is missing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import (
    CachedSession,
    CorpusWriter,
    FetchError,
    balanced_quota,
    slugify,
)
from src.corpus_sources import CANCER_TYPES, classify_cancer_type
from src.logging_config import get_logger, setup_logging
from src.trials_cleaner import TrialParseError, parse_study, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

API = "https://clinicaltrials.gov/api/v2/studies"
TIER = "clinical_trials"
SOURCE = "clinicaltrials"
PAGE_SIZE = 100

# The registry holds observational records, expanded-access records and
# withdrawn studies alongside interventional trials. All are kept: "what does
# the registry hold about this disease" is the question this tier answers, and
# filtering to interventional-only would quietly narrow it. The record's own
# status and study type are written into the document body so a retrieval can
# see them.


def fetch_condition(
    session: CachedSession,
    writer: CorpusWriter,
    condition: str,
    cancer_key: str,
    quota: int,
    min_words: int,
) -> tuple[int, int, int]:
    """Page one condition until its quota is filled.

    Returns (written, skipped_parse, seen).
    """
    written = skipped = seen = 0
    page_token: str | None = None
    page_number = 0

    while written < quota and page_number < 60:
        params = {
            "query.cond": condition,
            "pageSize": PAGE_SIZE,
            "format": "json",
            "countTotal": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        key = f"{slugify(condition, 40)}__page{page_number:03d}"

        try:
            payload = session.get_json(API, key, params)
        except FetchError as exc:
            logger.warning("%s: page %d failed (%s); stopping this condition.",
                           condition, page_number, exc)
            break

        studies = payload.get("studies") or []
        if not studies:
            break

        for study in studies:
            seen += 1
            if written >= quota:
                break
            try:
                record = parse_study(study)
            except TrialParseError as exc:
                logger.info("Skipping a %s record: %s", condition, exc)
                skipped += 1
                continue

            markdown = to_markdown_document(record)
            # Classify from the record's OWN condition list and title, not from
            # the query that found it: a breast-cancer query returns records
            # whose primary condition is NSCLC, and filing those under breast
            # would make the balance report a fiction.
            classified = classify_cancer_type(
                record.title, " ".join(record.conditions), " ".join(record.keywords)
            )
            stem = f"{classified}_{slugify(record.title, 54)}_{record.nct_id.lower()}"
            if writer.write(
                stem, markdown,
                url=f"https://clinicaltrials.gov/study/{record.nct_id}",
                license_string="public domain (U.S. Government work)",
                cancer_type=classified,
                extra={
                    "nct_id": record.nct_id,
                    "status": record.status,
                    "phases": list(record.phases),
                    "study_type": record.study_type,
                    "queried_condition": condition,
                    "queried_cancer_type": cancer_key,
                },
            ):
                written += 1

        page_token = payload.get("nextPageToken")
        page_number += 1
        if not page_token:
            break

    return written, skipped, seen


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch ClinicalTrials.gov oncology records")
    parser.add_argument("--target", type=int, default=1400,
                        help="total records to write (default 1400)")
    parser.add_argument("--min-words", type=int, default=150,
                        help="reject records shorter than this (default 150)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache")
    parser.add_argument("--delay", type=float, default=0.4,
                        help="seconds between network requests (default 0.4)")
    args = parser.parse_args()

    quotas = balanced_quota(args.target, len(CANCER_TYPES))

    print("=" * 96)
    print("  DomainRAG - ClinicalTrials.gov oncology fetcher")
    print("=" * 96)
    print(f"  Target records   : {args.target} across {len(CANCER_TYPES)} cancer types "
          f"({quotas[0]} each)")
    print(f"  Destination      : {CONFIG.documents_dir / TIER}")
    print(f"  Minimum words    : {args.min_words}")
    print(f"  Dry run          : {args.dry_run}")
    print("=" * 96)
    print()

    session = CachedSession(source=SOURCE, delay=args.delay, refresh=args.refresh)
    writer = CorpusWriter(
        source=SOURCE, tier=TIER, min_words=args.min_words,
        require_english=True, require_oncology=True, dry_run=args.dry_run,
    )
    writer.seed_hashes_from_disk()

    print(f"  {'CANCER TYPE':<34} {'QUOTA':>6} {'WRITTEN':>8} {'SEEN':>7} {'SKIPPED':>8}")
    print(f"  {'-' * 34} {'-' * 6} {'-' * 8} {'-' * 7} {'-' * 8}")

    totals = {"written": 0, "seen": 0, "skipped": 0}
    for cancer, quota in zip(CANCER_TYPES, quotas):
        written, skipped, seen = fetch_condition(
            session, writer, cancer.ctgov_condition, cancer.key, quota, args.min_words
        )
        totals["written"] += written
        totals["seen"] += seen
        totals["skipped"] += skipped
        flag = "" if written >= quota else "  <- short of quota"
        print(f"  {cancer.label[:34]:<34} {quota:>6} {written:>8} {seen:>7} "
              f"{skipped:>8}{flag}")

    manifest = writer.save_manifest(extra={
        "target": args.target,
        "http": session.stats(),
        "parse_skipped": totals["skipped"],
        "records_seen": totals["seen"],
    })

    print()
    print("=" * 96)
    print(f"  Documents written : {writer.report.kept}")
    print(f"  Records seen      : {totals['seen']}")
    print(f"  Rejected by filter: {writer.report.total_rejected}")
    for reason, count in sorted(writer.report.rejected.items()):
        print(f"      {reason:<38} {count}")
    print(f"  Unparseable       : {totals['skipped']}")
    print(f"  HTTP              : {session.stats()}")
    print(f"  Manifest          : {manifest}")
    print("=" * 96)
    return 0 if writer.report.kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
