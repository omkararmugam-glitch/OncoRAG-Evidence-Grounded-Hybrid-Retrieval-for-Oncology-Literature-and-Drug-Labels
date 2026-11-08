"""
Fetch open-access oncology research articles from Europe PMC / PMC OA into the
research_literature tier.

    python scripts/fetch_europepmc.py
    python scripts/fetch_europepmc.py --target 1400
    python scripts/fetch_europepmc.py --dry-run
    python scripts/fetch_europepmc.py --cancer-types breast lung

THE LICENCE FILTER IS THE POINT OF THIS SCRIPT
----------------------------------------------
"Open access" is not one thing. Europe PMC's OPEN_ACCESS:Y covers everything
from CC0 to CC BY-NC-ND, and the ND and NC variants do not permit what this
corpus does to an article: clean it, excerpt it, and redistribute the result.
So the licence is filtered TWICE, deliberately:

  1. In the search query (LICENSE:"cc by" OR LICENSE:"cc0"), so the API does
     not send candidates that can only be thrown away.
  2. Again per record, in Python, against the whitelist in
     src/corpus_fetch.license_is_reuse_permitting - which excludes nc, nd and
     sa. The second check exists because the index field is free text: records
     carry "cc by", "cc by 4.0" and "cc by-nc" in the same column, and a query
     for "cc by" matches the third.

A record whose licence string is empty, unrecognised, or carries a restrictive
modifier is SKIPPED and counted. The licence string that was actually checked
is stored on every document, in the manifest and in the document header.

RETRACTIONS ARE DROPPED ON THREE SIGNALS. The query excludes
PUB_TYPE:"Retracted Publication"; then each record is re-checked for a
retraction publication type, a retraction-shaped title, and a
commentCorrectionList entry of type Retraction. Three checks because the
publication type alone lags: Europe PMC indexes the retraction notice promptly
and re-types the original article later.

BALANCE. The target is split evenly across the 16 cancer types, each queried on
its own terms, for the same reason as the trials fetcher: one "cancer" query
would return a breast-and-lung-heavy slice and the corpus-balance cap would be
missed by construction.

SHARDING, AND WHY IT IS NEEDED HERE AND NOWHERE ELSE
----------------------------------------------------
MEASURED: the fullTextXML endpoint responds in 0.3s when the article is warm
in Europe PMC's cache and in 20-27s when it is not. Over a sample of five the
mean was 9.7s, and essentially all of it is server-side wait rather than
bandwidth or local CPU. At that rate 1,400 articles is close to four hours in
one process, and no amount of local optimisation changes it.

So this script can be run as several processes over disjoint --cancer-types,
each with --source-suffix so their manifests do not overwrite one another:

    python scripts/fetch_europepmc.py --cancer-types breast lung colorectal         prostate --target 350 --source-suffix _s1 &
    python scripts/fetch_europepmc.py --cancer-types leukemia lymphoma         pancreatic melanoma --target 350 --source-suffix _s2 &
    ...

They share the on-disk HTTP cache, and the per-cancer-type quotas mean they
write disjoint sets of documents. This is concurrency against an idle remote
service, not a way to send more requests per second than one process would:
each shard keeps its own politeness delay.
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
    is_retracted,
    license_is_reuse_permitting,
    slugify,
)
from src.corpus_sources import BY_KEY, CANCER_TYPES, classify_cancer_type
from src.logging_config import get_logger, setup_logging
from src.pmc_cleaner import PMCParseError, parse_fulltext_xml, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

SEARCH_API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
FULLTEXT_API = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
TIER = "research_literature"
SOURCE = "europepmc"
PAGE_SIZE = 100

# Licence values asked for in the query. Kept narrow on purpose; the Python-side
# whitelist is what actually decides.
_LICENSE_CLAUSE = '(LICENSE:"cc by" OR LICENSE:"cc0" OR LICENSE:"cc-by")'


def build_query(cancer_key: str) -> str:
    """Topic-scoped, licence-filtered, English, full-text-available query."""
    cancer = BY_KEY[cancer_key]
    topic = " OR ".join(
        f'TITLE_ABS:"{term}" OR KW:"{term}"' for term in cancer.epmc_terms
    )
    return (
        f"({topic})"
        " AND (OPEN_ACCESS:Y) AND (IN_EPMC:Y) AND (LANG:\"eng\")"
        f" AND {_LICENSE_CLAUSE}"
        " NOT (PUB_TYPE:\"Retracted Publication\")"
        " NOT (PUB_TYPE:\"Retraction of Publication\")"
    )


def record_is_retracted(record: dict) -> bool:
    """Three independent retraction signals; any one is enough to drop."""
    pub_types = [
        str(t).lower() for t in ((record.get("pubTypeList") or {}).get("pubType") or [])
    ]
    if any("retract" in t for t in pub_types):
        return True
    if is_retracted(record.get("title") or ""):
        return True
    for comment in ((record.get("commentCorrectionList") or {}).get("commentCorrection") or []):
        if "retract" in str(comment.get("type") or "").lower():
            return True
    return False


def fetch_cancer_type(
    session: CachedSession,
    writer: CorpusWriter,
    cancer_key: str,
    quota: int,
    max_words: int,
) -> dict[str, int]:
    """Page one cancer type's search until its quota is filled."""
    stats = {
        "written": 0, "seen": 0, "no_license": 0, "retracted": 0,
        "no_pmcid": 0, "download_failed": 0, "unparseable": 0,
    }
    query = build_query(cancer_key)
    cursor = "*"
    page_number = 0

    while stats["written"] < quota and page_number < 40:
        key = f"search__{cancer_key}__page{page_number:03d}"
        try:
            payload = session.get_json(SEARCH_API, key, {
                "query": query, "format": "json", "pageSize": PAGE_SIZE,
                "resultType": "core", "cursorMark": cursor,
            })
        except FetchError as exc:
            logger.warning("%s: search page %d failed (%s).", cancer_key, page_number, exc)
            break
        if "hitCount" not in payload:
            logger.warning("%s: search page %d returned an error payload: %s",
                           cancer_key, page_number, str(payload)[:160])
            break

        records = (payload.get("resultList") or {}).get("result") or []
        if not records:
            break

        for record in records:
            if stats["written"] >= quota:
                break
            stats["seen"] += 1

            pmcid = (record.get("pmcid") or "").strip()
            if not pmcid or (record.get("inEPMC") or "").upper() != "Y":
                stats["no_pmcid"] += 1
                continue

            license_string = (record.get("license") or "").strip()
            if not license_is_reuse_permitting(license_string):
                stats["no_license"] += 1
                logger.info("Skipping %s: licence %r not reuse-permitting.",
                            pmcid, license_string)
                continue

            if record_is_retracted(record):
                stats["retracted"] += 1
                logger.info("Skipping %s: flagged as retracted.", pmcid)
                continue

            try:
                raw = session.get(FULLTEXT_API.format(pmcid=pmcid), f"ft__{pmcid}")
            except FetchError as exc:
                stats["download_failed"] += 1
                logger.info("Full text for %s unavailable: %s", pmcid, exc)
                continue

            try:
                article = parse_fulltext_xml(raw, pmcid)
            except PMCParseError as exc:
                stats["unparseable"] += 1
                logger.info("Skipping %s: %s", pmcid, exc)
                continue

            # A retraction notice can be the article itself, which the record
            # metadata will not say. The cleaned text is the last check.
            if is_retracted(article.title, article.abstract[:600]):
                stats["retracted"] += 1
                logger.info("Skipping %s: cleaned text reads as a retraction notice.", pmcid)
                continue

            markdown = to_markdown_document(article, license_string, max_words=max_words)
            classified = classify_cancer_type(
                article.title,
                " ".join(
                    (record.get("keywordList") or {}).get("keyword") or []
                ),
                article.abstract[:2500],
            )
            stem = f"{classified}_{slugify(article.title, 52)}_{pmcid.lower()}"
            if writer.write(
                stem, markdown,
                url=f"https://europepmc.org/article/PMC/{pmcid}",
                license_string=license_string,
                cancer_type=classified,
                extra={
                    "pmcid": pmcid,
                    "pmid": record.get("pmid") or "",
                    "doi": article.doi,
                    "journal": article.journal,
                    "year": article.year,
                    "license_url": article.license_url,
                    "queried_cancer_type": cancer_key,
                    "sections_kept": [h for h, _ in article.sections],
                    "sections_dropped": article.dropped_sections,
                },
            ):
                stats["written"] += 1

        cursor = payload.get("nextCursorMark") or ""
        page_number += 1
        if not cursor:
            break

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch open-access oncology literature from Europe PMC"
    )
    parser.add_argument("--target", type=int, default=1400)
    parser.add_argument("--min-words", type=int, default=350,
                        help="reject articles shorter than this (default 350)")
    parser.add_argument("--max-words", type=int, default=3200)
    parser.add_argument("--cancer-types", nargs="*", default=None,
                        help="restrict to these registry keys")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=0.55,
                        help="seconds between network requests (default 0.55)")
    parser.add_argument("--source-suffix", default="",
                        help="appended to the manifest source name, so several "
                             "sharded runs over disjoint --cancer-types can run "
                             "in parallel without overwriting each other's "
                             "manifest. See the note on sharding below.")
    args = parser.parse_args()

    keys = args.cancer_types or [c.key for c in CANCER_TYPES]
    quotas = balanced_quota(args.target, len(keys))

    print("=" * 112)
    print("  DomainRAG - Europe PMC open-access oncology literature fetcher")
    print("=" * 112)
    print(f"  Target articles  : {args.target} across {len(keys)} cancer types ({quotas[0]} each)")
    print(f"  Licence filter   : CC BY / CC0 / public domain only (nc, nd, sa excluded)")
    print(f"  Destination      : {CONFIG.documents_dir / TIER}")
    print(f"  Word budget      : {args.max_words} per article, minimum {args.min_words}")
    print(f"  Dry run          : {args.dry_run}")
    print("=" * 112)
    print()

    # The HTTP cache is shared across shards (one directory, keyed by request),
    # so a shard that re-requests something another shard already fetched pays
    # nothing. Only the MANIFEST is per-shard.
    session = CachedSession(source=SOURCE, delay=args.delay, refresh=args.refresh)
    writer = CorpusWriter(
        source=SOURCE + args.source_suffix, tier=TIER, min_words=args.min_words,
        require_english=True, require_oncology=True, dry_run=args.dry_run,
    )
    writer.seed_hashes_from_disk()

    header = (f"  {'CANCER TYPE':<34} {'QUOTA':>6} {'WRITTEN':>8} {'SEEN':>6} "
              f"{'LICENCE':>8} {'RETRACT':>8} {'NOFULL':>7} {'BADXML':>7}")
    print(header)
    print("  " + "-" * (len(header) - 2))

    totals: dict[str, int] = {}
    for key, quota in zip(keys, quotas):
        stats = fetch_cancer_type(session, writer, key, quota, args.max_words)
        for name, value in stats.items():
            totals[name] = totals.get(name, 0) + value
        flag = "" if stats["written"] >= quota else "  <- short"
        print(f"  {BY_KEY[key].label[:34]:<34} {quota:>6} {stats['written']:>8} "
              f"{stats['seen']:>6} {stats['no_license']:>8} {stats['retracted']:>8} "
              f"{stats['no_pmcid'] + stats['download_failed']:>7} "
              f"{stats['unparseable']:>7}{flag}")

    manifest = writer.save_manifest(extra={
        "target": args.target,
        "query_template": build_query(keys[0]),
        "pipeline_counts": totals,
        "http": session.stats(),
    })

    print()
    print("=" * 112)
    print(f"  Articles written        : {writer.report.kept} "
          f"({writer.unchanged} already on disk, unchanged)")
    print(f"  Candidates examined     : {totals.get('seen', 0)}")
    print(f"  Rejected - licence      : {totals.get('no_license', 0)}")
    print(f"  Rejected - retracted    : {totals.get('retracted', 0)}")
    print(f"  Rejected - no full text : {totals.get('no_pmcid', 0) + totals.get('download_failed', 0)}")
    print(f"  Rejected - unparseable  : {totals.get('unparseable', 0)}")
    print(f"  Rejected by quality     : {writer.report.total_rejected}")
    for reason, count in sorted(writer.report.rejected.items()):
        print(f"      {reason:<38} {count}")
    print(f"  HTTP                    : {session.stats()}")
    print(f"  Manifest                : {manifest}")
    print("=" * 112)
    return 0 if writer.report.kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
