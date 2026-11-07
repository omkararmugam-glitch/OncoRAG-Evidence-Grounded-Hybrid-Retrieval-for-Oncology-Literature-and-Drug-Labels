"""
Fetch and clean a curated slice of medical Wikipedia into the third tier.

    python scripts/fetch_wikipedia.py
    python scripts/fetch_wikipedia.py --max-words 1200 --dry-run
    python scripts/fetch_wikipedia.py --titles "Vaccine" "Immune system"

Pulls raw WIKITEXT (not the pre-rendered plain-text extract) from the MediaWiki
API, cleans it with src/wikipedia_cleaner.py, and writes ordinary markdown into
data/documents/wikipedia_general/.

Two deliberate choices:

  * Wikitext, not `prop=extracts&explaintext`. The API can hand back clean plain
    text, which would make this script three lines long - and would skip the
    part actually worth demonstrating. Real ingestion pipelines meet messy
    sources, so the messy source is parsed here.

  * Curated and truncated. Each article is trimmed to a word budget at a section
    boundary. A full article contributes hundreds of chunks and would swamp the
    other two tiers, and exact FAISS search plus rank-bm25 are only the right
    tools at this scale.

Once the files are written, NOTHING else in the pipeline knows this tier is
different: it is markdown in a folder, exactly like the other two.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from src.config import CONFIG, configure_stdout
from src.logging_config import setup_logging, get_logger
from src.wikipedia_cleaner import clean_wikitext, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

API_URL = "https://en.wikipedia.org/w/api.php"
# The API requires a descriptive User-Agent; anonymous requests get throttled.
USER_AGENT = "ClinicalRAG-demo/1.0 (educational student project; hybrid RAG evaluation)"

TIER = "wikipedia_general"

# ONCOLOGY-ADJACENT CONCEPTS (the default since the corpus narrowed to
# oncology). The PDQ tiers are organised by CANCER TYPE; these are organised by
# CONCEPT - what chemotherapy is, what staging means, what a biomarker is - so
# the tier supplies the background a per-cancer summary assumes, and does not
# duplicate any of them. No article is about a specific cancer type.
DEFAULT_TITLES = [
    "Chemotherapy",
    "Radiation therapy",
    "Cancer immunotherapy",
    "Targeted therapy",
    "Cancer staging",
    "Cancer biomarker",
    "Metastasis",
    "Oncology",
]

# Sentences removed from the ONCOLOGY articles because they are about
# non-cancer uses. Found by auditing the kept text, not by assumption: the
# articles are about cancer, but "Chemotherapy" described chemotherapy for
# autoimmune disease and "Radiation therapy" its use for non-malignant
# conditions. A single-topic corpus should not answer "what else is radiation
# used for" from a cancer knowledge base. Applied only to DEFAULT_TITLES, and
# every removal is printed.
#
# The autoimmune pattern targets a treatment being USED for autoimmune disease,
# not any mention of autoimmunity: the bare word "autoimmun" also removed a
# Cancer immunotherapy sentence about autoimmune-like SIDE EFFECTS of checkpoint
# blockade - which is cancer content, and was a false positive.
ONCOLOGY_OFF_TOPIC_SENTENCES = (
    r"\b(?:find use|used|use)\b[^.]{0,120}\b(?:autoimmun|diseases other than cancer|noncancer)",
    r"rheumatoid arthritis|lupus erythematosus|lupus nephritis|multiple sclerosis"
    r"|ankylosing spondylitis|psoriasis",
    r"\bnon-?malignant conditions?\b",
)

# The general-medical v1 tier, now archived under
# data/documents/archived/general_medical_v1/. Kept so it can be regenerated:
#   python scripts/fetch_wikipedia.py --titles <these>
# Curated for breadth without overlap with that corpus's other two tiers.
GENERAL_MEDICAL_V1_TITLES = [
    "Vaccine",
    "Antimicrobial resistance",
    "Cardiovascular disease",
    "Mental health",
    "Public health",
    "Epidemiology",
    "Immune system",
    "Human nutrition",
    "Exercise",
    "Preventive healthcare",
]


def slugify(title: str) -> str:
    """Wikipedia title -> filename stem, matching the other tiers' convention."""
    slug = title.lower().replace(" ", "_").replace("-", "_")
    return "".join(ch for ch in slug if ch.isalnum() or ch == "_")


def fetch_wikitext(titles: list[str], session: requests.Session) -> dict[str, dict]:
    """Fetch raw wikitext for several titles in one API call.

    Returns {resolved_title: {"wikitext", "pageid", "revid", "url"}}. Redirects
    are followed, so "Antibiotic resistance" resolves to the article that
    actually holds the text.
    """
    response = session.get(
        API_URL,
        params={
            "action": "query",
            "prop": "revisions|info",
            "rvprop": "content|ids",
            "rvslots": "main",
            "titles": "|".join(titles),
            "format": "json",
            "formatversion": "2",
            "redirects": "1",
            "inprop": "url",
        },
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()

    if "error" in payload:
        raise RuntimeError(f"Wikipedia API error: {payload['error']}")

    results: dict[str, dict] = {}
    for page in payload.get("query", {}).get("pages", []):
        if page.get("missing"):
            logger.warning("Wikipedia article not found: %s", page.get("title"))
            continue
        revisions = page.get("revisions") or []
        if not revisions:
            logger.warning("No revision content for: %s", page.get("title"))
            continue
        results[page["title"]] = {
            "wikitext": revisions[0]["slots"]["main"]["content"],
            "pageid": page.get("pageid"),
            "revid": revisions[0].get("revid"),
            "url": page.get("fullurl")
            or f"https://en.wikipedia.org/wiki/{page['title'].replace(' ', '_')}",
        }

    # Report redirects so the mapping is visible rather than silent.
    for redirect in payload.get("query", {}).get("redirects", []):
        logger.info("Redirect: %s -> %s", redirect["from"], redirect["to"])
        print(f"  [redirect] {redirect['from']} -> {redirect['to']}")

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch curated medical Wikipedia articles")
    parser.add_argument("--titles", nargs="*", default=None, help="override the curated list")
    parser.add_argument(
        "--max-words", type=int, default=1300,
        help="word budget per article, trimmed at a section boundary (default 1300)",
    )
    parser.add_argument("--dry-run", action="store_true", help="do not write files")
    parser.add_argument(
        "--batch-size", type=int, default=5, help="titles per API request (default 5)"
    )
    args = parser.parse_args()

    titles = args.titles or DEFAULT_TITLES
    target_dir = Path(CONFIG.documents_dir) / TIER

    print("=" * 78)
    print("  DomainRAG - Wikipedia tier fetcher")
    print("=" * 78)
    print(f"  Articles requested : {len(titles)}")
    print(f"  Word budget each   : {args.max_words}")
    print(f"  Destination        : {target_dir}")
    print(f"  Dry run            : {args.dry_run}")
    print("=" * 78)
    print()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    fetched: dict[str, dict] = {}
    for start in range(0, len(titles), args.batch_size):
        batch = titles[start : start + args.batch_size]
        print(f"  Fetching batch {start // args.batch_size + 1}: {', '.join(batch)}")
        try:
            fetched.update(fetch_wikitext(batch, session))
        except (requests.RequestException, RuntimeError) as exc:
            # One failed batch must not lose the articles already retrieved.
            logger.error("Batch failed (%s): %s", batch, exc)
            print(f"    ERROR: {exc}")
            continue
        if start + args.batch_size < len(titles):
            time.sleep(1.0)   # be polite to the API

    if not fetched:
        print("\n  ERROR: no articles retrieved. Check network access.")
        return 1

    if not args.dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)

    print()
    print(f"  {'ARTICLE':<28} {'RAW':>9} {'CLEAN':>8} {'KEPT':>7} {'REDUCED':>8}  FILE")
    print(f"  {'-' * 28} {'-' * 9} {'-' * 8} {'-' * 7} {'-' * 8}  {'-' * 24}")

    total_raw = total_clean = total_kept = 0
    written = 0

    for title, data in sorted(fetched.items()):
        raw_words = len(data["wikitext"].split())
        cleaned = clean_wikitext(data["wikitext"])
        clean_words = len(cleaned.split())

        removed: list[str] = []
        document = to_markdown_document(
            title=title,
            url=data["url"],
            wikitext=data["wikitext"],
            max_words=args.max_words,
            revision_id=data.get("revid"),
            sentence_filters=ONCOLOGY_OFF_TOPIC_SENTENCES if titles == DEFAULT_TITLES else (),
            removed_sink=removed,
        )
        for sentence in removed:
            print(f"    [off-topic removed from {title}] {sentence[:110]}")
        kept_words = len(document.split())
        filename = f"{slugify(title)}.md"

        reduction = (1 - clean_words / raw_words) * 100 if raw_words else 0.0
        print(
            f"  {title[:28]:<28} {raw_words:>9,} {clean_words:>8,} "
            f"{kept_words:>7,} {reduction:>7.0f}%  {filename}"
        )

        total_raw += raw_words
        total_clean += clean_words
        total_kept += kept_words

        if not args.dry_run:
            (target_dir / filename).write_text(document, encoding="utf-8")
            written += 1
        logger.info(
            "Cleaned %s: %d raw words -> %d clean -> %d kept",
            title, raw_words, clean_words, kept_words,
        )

    print()
    print("=" * 78)
    print(f"  Articles      : {len(fetched)}")
    print(f"  Raw wikitext  : {total_raw:,} words")
    print(f"  After cleaning: {total_clean:,} words "
          f"({(1 - total_clean / total_raw) * 100:.0f}% removed as markup)")
    print(f"  After curation: {total_kept:,} words written")
    if args.dry_run:
        print("  DRY RUN - nothing written.")
    else:
        print(f"  Files written : {written} -> {target_dir}")
        print()
        print("  Next: python scripts/build_index.py   (the new tier needs no code change)")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
