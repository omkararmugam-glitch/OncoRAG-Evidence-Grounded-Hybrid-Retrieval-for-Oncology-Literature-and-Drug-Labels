"""
Fetch MedlinePlus cancer health topics into the patient_facing tier.

    python scripts/fetch_medlineplus.py
    python scripts/fetch_medlineplus.py --dry-run
    python scripts/fetch_medlineplus.py --refresh

MedlinePlus is the NLM's general-reader health library: public domain, written
for patients, and organised by TOPIC rather than by cancer type. That makes it
the right complement to the PDQ patient summaries already in this tier, which
are organised by cancer type - MedlinePlus covers chemotherapy, radiation
therapy, cancer screening, palliative care, living with cancer and cancer
in children, which no per-disease summary covers.

HOW TOPICS ARE FOUND
--------------------
There is no "list every cancer topic" endpoint, so the topic set is discovered
by running the health-topics search across a fixed list of oncology query terms
and taking the union of the topic URLs returned. That has a consequence worth
stating: the topic set depends on the query list, so it is a defined slice and
not "all of MedlinePlus oncology".

Every discovered topic is then filtered: it must be oncology (by the shared
oncology-term test, not by having matched the query - the search engine returns
"Acupuncture" for "cancer"), and it must clear the minimum word count. Topics
rejected for either reason are counted by reason in the manifest.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import CachedSession, CorpusWriter, FetchError, slugify
from src.corpus_sources import (
    CANCER_TYPES,
    ONCOLOGY_TERM_PATTERNS as ONCOLOGY_PATTERNS,
    classify_cancer_type,
    is_oncology_text,
)
from src.logging_config import get_logger, setup_logging
from src.medlineplus_cleaner import (
    MedlinePlusParseError,
    parse_topic,
    strip_markup,
    to_markdown_document,
)

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

API = "https://wsearch.nlm.nih.gov/ws/query"
# How many DISTINCT oncology terms a summary must name for a topic whose
# title and MeSH say nothing about cancer to be kept. See the comment at the
# filter for the measured curve behind this number.
SUMMARY_ONCOLOGY_TERMS = 4

TIER = "patient_facing"
SOURCE = "medlineplus"

# Query terms. The per-disease terms come from the registry's topic hints; these
# are the cross-cutting ones, which are the reason this source is here at all.
GENERAL_TERMS: tuple[str, ...] = (
    "cancer", "cancer treatment", "chemotherapy", "radiation therapy",
    "immunotherapy", "cancer surgery", "tumor", "cancer screening",
    "cancer prevention", "cancer genetics", "cancer in children",
    "cancer survivorship", "living with cancer", "palliative care",
    "hospice care", "cancer pain", "cancer nutrition",
    "cancer and fertility", "bone marrow transplant", "stem cell transplant",
    "blood transfusion", "clinical trials", "biopsy", "tumor markers",
    "metastatic cancer", "benign tumors", "carcinoid tumors",
    "neuroendocrine tumors", "cancer fatigue", "hair loss",
    "nausea and vomiting", "mouth sores", "lymphedema",
    "cancer alternative therapies", "mammography", "colonoscopy",
    "pap test", "hpv", "smoking and cancer", "sun exposure",
    "cancer statistics", "anemia", "neutropenia",
)


def discover_topics(session: CachedSession, terms: list[str], per_term: int) -> dict:
    """Return {url: document element} for every topic any term returned."""
    found: dict[str, ET.Element] = {}
    for term in terms:
        try:
            raw = session.get(
                API, f"search__{slugify(term, 40)}",
                {"db": "healthTopics", "term": term, "retmax": per_term},
            )
        except FetchError as exc:
            logger.warning("MedlinePlus search for %r failed: %s", term, exc)
            continue
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            logger.warning("MedlinePlus search for %r returned bad XML: %s", term, exc)
            continue
        for document in root.findall(".//document"):
            url = document.get("url") or ""
            if url and url not in found:
                found[url] = document
    return found


def content_values(document: ET.Element, name: str) -> list[str]:
    return [
        "".join(element.itertext())
        for element in document.findall("content")
        if element.get("name") == name
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch MedlinePlus cancer topics")
    parser.add_argument("--per-term", type=int, default=60,
                        help="topics requested per query term (default 60)")
    parser.add_argument("--min-words", type=int, default=120)
    parser.add_argument("--max-words", type=int, default=2200)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--delay", type=float, default=0.5)
    args = parser.parse_args()

    terms = list(GENERAL_TERMS)
    for cancer in CANCER_TYPES:
        terms.extend(cancer.topic_hints)
    terms = list(dict.fromkeys(terms))

    print("=" * 96)
    print("  DomainRAG - MedlinePlus cancer topic fetcher")
    print("=" * 96)
    print(f"  Query terms      : {len(terms)}")
    print(f"  Destination      : {CONFIG.documents_dir / TIER}")
    print(f"  Dry run          : {args.dry_run}")
    print("=" * 96)
    print()

    session = CachedSession(source=SOURCE, delay=args.delay, refresh=args.refresh)
    writer = CorpusWriter(
        source=SOURCE, tier=TIER, min_words=args.min_words,
        require_english=True, require_oncology=True, dry_run=args.dry_run,
    )
    # Seeds the PDQ patient summaries already in this tier, so they cannot be
    # duplicated and are never touched.
    writer.seed_hashes_from_disk()

    topics = discover_topics(session, terms, args.per_term)
    print(f"  Topics discovered : {len(topics)} unique URLs")

    unparseable = off_topic = 0
    for url, document in sorted(topics.items()):
        titles = content_values(document, "title")
        summaries = content_values(document, "FullSummary")
        if not titles or not summaries:
            unparseable += 1
            continue

        title_text = strip_markup(titles[0])
        mesh = tuple(content_values(document, "mesh"))
        groups = tuple(content_values(document, "groupName"))
        # The search engine returns loosely related topics - "Acupuncture",
        # "Fatigue" and "Menopause" all come back for "cancer" - so matching
        # the query is not evidence of anything. A topic is kept when it is
        # oncology on its own terms:
        #
        #   (a) its title, MeSH terms or topic groups name cancer, or
        #   (b) its summary names cancer in at least SUMMARY_ONCOLOGY_TERMS
        #       distinct ways.
        #
        # MEASURED on the 506 discovered topics: (a) alone keeps 61. Adding (b)
        # keeps 63 at a threshold of 5, 65 at 4, 73 at 3 and 97 at 2. The jump
        # at 2 is where it breaks - that band is "Dry Mouth", "Fatigue",
        # "Menopause", "Hair Loss": real side-effect topics that are not cancer
        # documents. 4 is the value used, which admits "Mastectomy", "Tumors
        # and Pregnancy", "Pheochromocytoma" and "Adrenal Gland Disorders" and
        # stops before the side-effect band.
        #
        # The real finding here is the CEILING: MedlinePlus has on the order of
        # 65 oncology topics, not hundreds. No filter setting changes that, so
        # this source contributes tens of documents and the PDQ patient
        # summaries carry the tier.
        summary_text = strip_markup(summaries[0])
        oncology_by_metadata = is_oncology_text(
            title_text, strip_markup(" ".join(mesh)), strip_markup(" ".join(groups))
        )
        if not oncology_by_metadata:
            distinct_terms = sum(
                1 for pattern in ONCOLOGY_PATTERNS if pattern.search(summary_text[:6000])
            )
            if distinct_terms < SUMMARY_ONCOLOGY_TERMS:
                off_topic += 1
                continue

        try:
            topic = parse_topic(
                url, titles[0], summaries[0],
                tuple(content_values(document, "altTitle")), mesh, groups,
            )
        except MedlinePlusParseError as exc:
            logger.info("Skipping %s: %s", url, exc)
            unparseable += 1
            continue

        markdown = to_markdown_document(topic, max_words=args.max_words)
        classified = classify_cancer_type(
            topic.title, " ".join(topic.mesh_terms), " ".join(topic.alt_titles)
        )
        stem = f"mplus_{slugify(topic.title, 60)}"
        writer.write(
            stem, markdown, url=url,
            license_string="public domain (U.S. Government work)",
            cancer_type=classified,
            extra={"mesh_terms": list(topic.mesh_terms[:8]),
                   "groups": list(topic.groups[:6]),
                   "sections": [h for h, _ in topic.sections]},
        )

    manifest = writer.save_manifest(extra={
        "query_terms": terms,
        "topics_discovered": len(topics),
        "rejected_off_topic": off_topic,
        "unparseable": unparseable,
        "http": session.stats(),
    })

    print()
    print("=" * 96)
    print(f"  Topics written     : {writer.report.kept}")
    print(f"  Rejected off-topic : {off_topic}")
    print(f"  Rejected by filter : {writer.report.total_rejected}")
    for reason, count in sorted(writer.report.rejected.items()):
        print(f"      {reason:<38} {count}")
    print(f"  Unparseable        : {unparseable}")
    print(f"  HTTP               : {session.stats()}")
    print(f"  Manifest           : {manifest}")
    print("=" * 96)
    return 0 if writer.report.kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
