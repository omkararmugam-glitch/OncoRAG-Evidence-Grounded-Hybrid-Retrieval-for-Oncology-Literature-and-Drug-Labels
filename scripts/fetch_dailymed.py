"""
Fetch FDA oncology drug labels from DailyMed into the clinical_reference tier.

    python scripts/fetch_dailymed.py
    python scripts/fetch_dailymed.py --per-drug 4 --target 800
    python scripts/fetch_dailymed.py --dry-run
    python scripts/fetch_dailymed.py --drugs trastuzumab pembrolizumab

DailyMed is the NLM's archive of FDA Structured Product Labeling. It is a U.S.
Government work, public domain, and it is the authoritative text of what a drug
label actually says - which is exactly the kind of claim this project exists to
keep an LLM honest about.

WHY A PER-DRUG CAP
------------------
A widely genericised agent has dozens of SPLs, one per labeler, and they are
near-identical: paclitaxel alone would contribute more labels than the entire
targeted-therapy group. Taking at most `--per-drug` labels per molecule keeps
the tier broad across AGENTS rather than deep across LABELERS, which is what
makes it useful for retrieval. Content-hash dedup in the writer then removes
the labels that are byte-identical anyway.

Labels are taken NEWEST FIRST (DailyMed returns them in published-date order),
so when the cap bites, the label kept is the most recently published one.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import CachedSession, CorpusWriter, FetchError, slugify
from src.corpus_sources import classify_cancer_type
from src.dailymed_cleaner import SPLParseError, parse_spl_xml, to_markdown_document
from src.logging_config import get_logger, setup_logging
from src.oncology_drugs import ALL_DRUGS, DRUG_GROUP_OF

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

LIST_API = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"
SPL_API = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}.xml"
TIER = "clinical_reference"
SOURCE = "dailymed"


def list_setids(
    session: CachedSession, drug: str, limit: int
) -> list[tuple[str, str]]:
    """Return [(setid, listing title)] for one drug name, newest first."""
    try:
        payload = session.get_json(
            LIST_API, f"list__{slugify(drug, 50)}",
            {"drug_name": drug, "pagesize": max(limit * 3, 10)},
        )
    except FetchError as exc:
        logger.warning("DailyMed listing for %s failed: %s", drug, exc)
        return []
    out: list[tuple[str, str]] = []
    for record in payload.get("data") or []:
        setid = (record.get("setid") or "").strip()
        title = (record.get("title") or "").strip()
        if setid:
            out.append((setid, title))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch FDA oncology labels from DailyMed")
    parser.add_argument("--target", type=int, default=760,
                        help="stop after this many labels (default 760)")
    parser.add_argument("--per-drug", type=int, default=3,
                        help="max labels per molecule (default 3)")
    parser.add_argument("--min-words", type=int, default=250,
                        help="reject labels shorter than this (default 250)")
    parser.add_argument("--max-words", type=int, default=4000,
                        help="word budget per label (default 4000)")
    parser.add_argument("--drugs", nargs="*", default=None,
                        help="override the drug list (for testing)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=0.4)
    args = parser.parse_args()

    drugs = args.drugs or list(ALL_DRUGS)

    print("=" * 100)
    print("  DomainRAG - DailyMed FDA oncology label fetcher")
    print("=" * 100)
    print(f"  Molecules        : {len(drugs)}")
    print(f"  Labels per drug  : up to {args.per_drug}")
    print(f"  Target labels    : {args.target}")
    print(f"  Destination      : {CONFIG.documents_dir / TIER}")
    print(f"  Dry run          : {args.dry_run}")
    print("=" * 100)
    print()

    session = CachedSession(source=SOURCE, delay=args.delay, refresh=args.refresh)
    writer = CorpusWriter(
        source=SOURCE, tier=TIER, min_words=args.min_words,
        require_english=True, require_oncology=False, dry_run=args.dry_run,
    )
    # The existing PDQ health-professional summaries live in this tier. Seeding
    # their hashes means a label can never be written as a duplicate of one,
    # and - more importantly - that re-running this fetcher cannot touch them.
    writer.seed_hashes_from_disk()

    no_labels: list[str] = []
    unparseable = 0
    group_counts: dict[str, int] = {}

    for index, drug in enumerate(drugs, start=1):
        if writer.report.kept >= args.target:
            logger.info("Target of %d labels reached; stopping at %s.", args.target, drug)
            break

        setids = list_setids(session, drug, args.per_drug)
        if not setids:
            no_labels.append(drug)
            continue

        written_for_drug = 0
        for setid, listing_title in setids:
            if written_for_drug >= args.per_drug or writer.report.kept >= args.target:
                break
            try:
                raw = session.get(SPL_API.format(setid=setid), f"spl__{setid}")
            except FetchError as exc:
                logger.warning("SPL %s (%s) download failed: %s", setid, drug, exc)
                continue
            try:
                label = parse_spl_xml(raw, setid, listing_title)
            except SPLParseError as exc:
                logger.info("Skipping SPL %s (%s): %s", setid, drug, exc)
                unparseable += 1
                continue

            markdown = to_markdown_document(label, max_words=args.max_words)
            group = DRUG_GROUP_OF.get(drug, "unclassified")
            # A label's cancer type comes from its INDICATIONS text, which is
            # where a label names the diseases it is approved for. Many
            # oncology agents are approved across several, and a supportive-care
            # agent names none - both land as "general", correctly.
            indications = next(
                (body for heading, body in label.sections
                 if heading == "Indications and Usage"), ""
            )
            classified = classify_cancer_type(label.title, indications[:3000])
            stem = f"label_{slugify(drug, 32)}_{slugify(label.title, 36)}_{setid[:8]}"
            if writer.write(
                stem, markdown,
                url=f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={setid}",
                license_string="public domain (U.S. Government work)",
                cancer_type=classified,
                extra={
                    "set_id": setid,
                    "drug": drug,
                    "drug_group": group,
                    "labeler": label.labeler,
                    "label_effective_date": label.effective_date,
                    "sections": [heading for heading, _ in label.sections],
                },
            ):
                written_for_drug += 1
                group_counts[group] = group_counts.get(group, 0) + 1

        if index % 20 == 0 or index == len(drugs):
            print(f"  {index:>4}/{len(drugs)} molecules examined; "
                  f"{writer.report.kept} labels written")

    manifest = writer.save_manifest(extra={
        "target": args.target,
        "per_drug_cap": args.per_drug,
        "molecules_requested": len(drugs),
        "molecules_with_no_label": no_labels,
        "unparseable": unparseable,
        "by_drug_group": group_counts,
        "http": session.stats(),
    })

    print()
    print("=" * 100)
    print(f"  Labels written       : {writer.report.kept}")
    print("  By drug group        : " + ", ".join(
        f"{group} {count}" for group, count in sorted(group_counts.items())
    ))
    print(f"  Rejected by filter   : {writer.report.total_rejected}")
    for reason, count in sorted(writer.report.rejected.items()):
        print(f"      {reason:<38} {count}")
    print(f"  Unparseable SPLs     : {unparseable}")
    print(f"  Molecules with none  : {len(no_labels)}")
    if no_labels:
        print(f"      {', '.join(no_labels[:25])}" + (" ..." if len(no_labels) > 25 else ""))
    print(f"  HTTP                 : {session.stats()}")
    print(f"  Manifest             : {manifest}")
    print("=" * 100)
    return 0 if writer.report.kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
