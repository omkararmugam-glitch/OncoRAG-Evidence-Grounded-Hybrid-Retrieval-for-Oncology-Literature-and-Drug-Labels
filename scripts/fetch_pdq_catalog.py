"""
Fetch the whole PDQ summary catalogue - every cancer type NCI publishes - into
the patient_facing and clinical_reference tiers.

    python scripts/fetch_pdq_catalog.py
    python scripts/fetch_pdq_catalog.py --dry-run
    python scripts/fetch_pdq_catalog.py --kinds adult-treatment screening

WHY THIS IS A SECOND SCRIPT AND NOT A BIGGER SOURCES LIST IN fetch_pdq.py
-------------------------------------------------------------------------
scripts/fetch_pdq.py fetches eight hand-chosen cancer types as MATCHED PAIRS -
the patient and health-professional versions of the same summary - and verifies
each one, reporting a sourcing gap where PDQ no longer publishes the pair. That
pairing is the point of it, and the eight documents it produced are the corpus
every pre-scale result in evaluation/results/ was measured on.

This script has a different job: breadth. It discovers every summary PDQ
publishes from NCI's own index pages and takes whatever exists, paired or not.

They are kept separate for one hard reason: **the eight original documents must
stay byte-identical.** Part 4 of the scale-up re-runs the questions that worked
at 24 documents against 4,000+, and "is the previously correct chunk still
retrieved" is only a meaningful question if that chunk still exists unchanged.
So this script refuses to write any stem fetch_pdq.py owns (RESERVED_STEMS),
and every document it writes carries a `pdq_` prefix.

DISCOVERY, NOT A HARD-CODED LIST. The five PDQ index pages are parsed for
`*-pdq` links; `/hp/` goes to clinical_reference and everything else to
patient_facing, which is the same tier mapping fetch_pdq.py uses. A summary NCI
adds later is picked up by re-running this; a summary NCI retires stops being
discovered and is reported as a drop rather than silently kept.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import configure_stdout
from src.corpus_fetch import CachedSession, CorpusWriter, FetchError
from src.corpus_sources import classify_cancer_type
from src.logging_config import get_logger, setup_logging
from src.pdq_cleaner import parse_pdq_page, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

BASE = "https://www.cancer.gov"
SOURCE = "pdq_catalog"

INDEX_PAGES: dict[str, str] = {
    "adult-treatment": "/publications/pdq/information-summaries/adult-treatment",
    "pediatric-treatment": "/publications/pdq/information-summaries/pediatric-treatment",
    "supportive-care": "/publications/pdq/information-summaries/supportive-care",
    "screening": "/publications/pdq/information-summaries/screening",
    "prevention": "/publications/pdq/information-summaries/prevention",
}

# Stems owned by scripts/fetch_pdq.py. Never written here. See the module
# docstring for why this is enforced in code rather than left to convention.
RESERVED_STEMS: frozenset[str] = frozenset({
    "breast_cancer", "non_small_cell_lung_cancer", "colon_cancer",
    "prostate_cancer", "acute_myeloid_leukemia", "hodgkin_lymphoma",
    "pancreatic_cancer", "melanoma",
})

_LINK_RE = re.compile(r'href="(/[^"#?]*?-pdq)"')


def discover(session: CachedSession, kinds: list[str]) -> list[tuple[str, str]]:
    """Return [(kind, path)] for every PDQ summary link on the index pages."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kind in kinds:
        path = INDEX_PAGES[kind]
        try:
            raw = session.get(BASE + path, f"index__{kind}")
        except FetchError as exc:
            logger.error("PDQ index %s failed: %s", kind, exc)
            continue
        links = sorted(set(_LINK_RE.findall(raw.decode("utf-8", "replace"))))
        for link in links:
            if link not in seen:
                seen.add(link)
                found.append((kind, link))
        logger.info("PDQ index %s: %d summary links", kind, len(links))
    return found


def tier_and_version(path: str) -> tuple[str, str]:
    """Decide which tier a summary URL belongs to.

    PDQ marks the professional version three different ways depending on which
    part of cancer.gov the summary lives in:
      /types/breast/hp/breast-screening-pdq       - an /hp/ path segment
      /about-cancer/.../last-days-hp-pdq          - an -hp-pdq suffix
      /about-cancer/screening/hp-screening-overview-pdq - an hp- PREFIX
    The third form is the one that reads as patient content if you only check
    for the first two, which would file a health-professional summary in the
    patient tier - the exact mislabelling the tier split exists to prevent.
    """
    basename = path.rstrip("/").rsplit("/", 1)[-1]
    if "/hp/" in path or basename.endswith("-hp-pdq") or basename.startswith("hp-"):
        return "clinical_reference", "health professional"
    return "patient_facing", "patient"


def cache_key_for(path: str) -> str:
    """HTTP cache key for one summary URL. MUST distinguish patient from hp.

    THE BUG THIS FIXES. The key used to be `f"summary__{stem}"`, and
    `stem_for()` deliberately strips the `/patient/` and `/hp/` segment so the
    two versions of a summary can share a filename stem inside their different
    tiers. Reusing it as the HTTP cache key made the two versions collide:
    whichever was fetched first populated the cache, and the second read the
    first's HTML back out of it.

    The damage was silent and large. 115 of 197 `patient_facing` documents
    contained health-professional text. They were not byte-identical to their
    `clinical_reference` twins - the two tiers trim to different word budgets,
    2,500 against 7,000 - so the content-hash dedup could not see it either,
    and the two CorpusWriters hold separate hash sets in any case. The only
    visible symptom was an H1 reading "Health Professional Version" inside the
    patient tier.

    The key is therefore the full path, which is what actually identifies an
    HTTP request.
    """
    return "summary__" + re.sub(r"[^a-z0-9]+", "_", path.strip("/").lower())


def stem_for(path: str) -> str:
    """A stable, collision-free filename stem from the summary URL path.

    The path already uniquely identifies a summary, so it is used directly
    rather than derived from the title: two PDQ summaries can share a title
    across the patient/professional split, and the tier alone does not separate
    the screening and prevention summaries of the same cancer.

    NOTE: this intentionally DOES collide across the patient/hp split, because
    the two versions live in different tiers and share a name there. It must
    never be used as an HTTP cache key - see `cache_key_for`.
    """
    trimmed = path.strip("/")
    trimmed = re.sub(r"^(types|about-cancer)/", "", trimmed)
    trimmed = re.sub(r"/(hp|patient)/", "/", trimmed)
    trimmed = re.sub(r"-?(hp-)?pdq$", "", trimmed)
    slug = re.sub(r"[^a-z0-9]+", "_", trimmed.lower()).strip("_")
    return f"pdq_{slug}"[:90]


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch the full PDQ summary catalogue")
    parser.add_argument("--kinds", nargs="*", default=list(INDEX_PAGES),
                        choices=list(INDEX_PAGES))
    parser.add_argument("--patient-words", type=int, default=2500)
    parser.add_argument("--hp-words", type=int, default=7000)
    parser.add_argument("--min-words", type=int, default=200)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=0.6)
    args = parser.parse_args()

    print("=" * 104)
    print("  DomainRAG - full PDQ summary catalogue fetcher")
    print("=" * 104)
    print(f"  Index pages      : {', '.join(args.kinds)}")
    print(f"  Word budgets     : patient {args.patient_words}, professional {args.hp_words}")
    print(f"  Reserved stems   : {len(RESERVED_STEMS)} (owned by scripts/fetch_pdq.py, never written here)")
    print(f"  Dry run          : {args.dry_run}")
    print("=" * 104)
    print()

    session = CachedSession(source=SOURCE, delay=args.delay, refresh=args.refresh)
    summaries = discover(session, args.kinds)
    print(f"  Summaries discovered: {len(summaries)}")

    writers = {
        tier: CorpusWriter(
            source=SOURCE, tier=tier, min_words=args.min_words,
            require_english=True, require_oncology=True, dry_run=args.dry_run,
        )
        for tier in ("patient_facing", "clinical_reference")
    }
    for writer in writers.values():
        writer.seed_hashes_from_disk()

    gaps: list[tuple[str, str]] = []
    reserved_skipped: list[str] = []
    counts = {"patient_facing": 0, "clinical_reference": 0}

    print()
    print(f"  {'SUMMARY':<56} {'TIER':<20} {'WORDS':>7} {'SECTIONS':>9}  STATUS")
    print(f"  {'-' * 56} {'-' * 20} {'-' * 7} {'-' * 9}  {'-' * 24}")

    for kind, path in summaries:
        tier, version = tier_and_version(path)
        stem = stem_for(path)
        if stem.removeprefix("pdq_") in RESERVED_STEMS:
            reserved_skipped.append(stem)
            continue

        try:
            raw = session.get(BASE + path, cache_key_for(path))
        except FetchError as exc:
            gaps.append((path, str(exc)))
            print(f"  {path[:56]:<56} {tier:<20} {'-':>7} {'-':>9}  GAP: {exc}")
            continue

        page = raw.decode("utf-8", "replace")
        if "pdq-sections" not in page:
            gaps.append((path, "no PDQ section markup"))
            print(f"  {path[:56]:<56} {tier:<20} {'-':>7} {'-':>9}  GAP: not a PDQ summary")
            continue

        # The page must be the VERSION its URL claims. scripts/fetch_pdq.py
        # guards this by rejecting any redirected response, because cancer.gov
        # 301-redirects some retired patient summaries to general hub pages and
        # then serves a different document than the URL promised.
        #
        # This script checks the delivered CONTENT instead, which is strictly
        # stronger: it catches the redirect case AND any other way the two
        # versions can cross, including a poisoned cache entry. PDQ writes the
        # version into its own H1, so a /patient/ URL whose page says "Health
        # Professional Version" is not the document this tier promises, and a
        # tier heading that says "NCI Patient Version" over professional text
        # is exactly the mislabelling the tier split exists to prevent.
        version_marker = ("health professional" if tier == "clinical_reference"
                          else "patient")
        wrong_marker = ("patient" if tier == "clinical_reference"
                        else "health professional")
        head = page[:40000].lower()
        if (wrong_marker + " version" in head
                and version_marker + " version" not in head):
            gaps.append((path, f"page served is the {wrong_marker} version, "
                               f"not the {version_marker} version its URL claims"))
            print(f"  {path[:56]:<56} {tier:<20} {'-':>7} {'-':>9}  "
                  f"GAP: served the {wrong_marker} version")
            continue

        try:
            document = parse_pdq_page(page, BASE + path)
            budget = args.hp_words if tier == "clinical_reference" else args.patient_words
            markdown = to_markdown_document(document, budget)
        except (ValueError, AttributeError, IndexError, KeyError) as exc:
            gaps.append((path, f"parse failed: {type(exc).__name__}: {exc}"))
            print(f"  {path[:56]:<56} {tier:<20} {'-':>7} {'-':>9}  GAP: parse failed")
            continue

        # Final check, on the text actually written: the H1 the cleaner
        # produced must not name the other version. This is the assertion that
        # would have caught the cache collision on the day it happened, and it
        # is kept as a permanent guard rather than removed once fixed.
        first_line = markdown.split("\n", 1)[0].lower()
        if wrong_marker in first_line and version_marker not in first_line:
            gaps.append((path, f"cleaned title names the {wrong_marker} "
                               f"version: {markdown.splitlines()[0][:90]}"))
            print(f"  {path[:56]:<56} {tier:<20} {'-':>7} {'-':>9}  "
                  f"GAP: cleaned title is the {wrong_marker} version")
            continue

        kept_words = len(markdown.split())
        kept_sections = markdown.count("\n## ")
        classified = classify_cancer_type(document.title, markdown[:4000])
        if writers[tier].write(
            stem, markdown, url=BASE + path,
            license_string="public domain (U.S. Government work); PDQ is a registered trademark of NCI",
            cancer_type=classified,
            extra={"pdq_kind": kind, "pdq_version": version,
                   "pdq_updated": document.updated, "sections": kept_sections},
        ):
            counts[tier] += 1
            print(f"  {path[:56]:<56} {tier:<20} {kept_words:>7,} {kept_sections:>9}  ok")
        else:
            print(f"  {path[:56]:<56} {tier:<20} {kept_words:>7,} {kept_sections:>9}  "
                  "filtered")

    manifests = []
    for tier, writer in writers.items():
        manifests.append(writer.save_manifest(extra={
            "index_pages": {k: INDEX_PAGES[k] for k in args.kinds},
            "summaries_discovered": len(summaries),
            "reserved_stems_skipped": sorted(reserved_skipped),
            "gaps": [{"path": p, "reason": r} for p, r in gaps],
            "http": session.stats(),
        }))

    print()
    print("=" * 104)
    for tier, writer in writers.items():
        print(f"  {tier:<22}: {writer.report.kept} documents "
              f"({writer.unchanged} already on disk, unchanged)")
        for reason, count in sorted(writer.report.rejected.items()):
            print(f"      rejected {reason:<34} {count}")
    print(f"  Reserved stems skipped: {len(reserved_skipped)} "
          f"({', '.join(sorted(reserved_skipped)[:8])})")
    print(f"  Sourcing gaps         : {len(gaps)}")
    for path, reason in gaps[:12]:
        print(f"      {path} - {reason}")
    print(f"  HTTP                  : {session.stats()}")
    for manifest in manifests:
        print(f"  Manifest              : {manifest}")
    print("=" * 104)
    return 0 if sum(counts.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
