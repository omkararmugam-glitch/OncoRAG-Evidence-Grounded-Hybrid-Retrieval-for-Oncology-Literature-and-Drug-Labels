"""
Fetch a curated slice of real U.S. case law into the legal_case_law tier.

    python scripts/fetch_courtlistener.py
    python scripts/fetch_courtlistener.py --dry-run
    python scripts/fetch_courtlistener.py --per-topic 4 --max-words 1200

WHERE THE DATA COMES FROM, AND WHY IT COMES FROM TWO PLACES
-----------------------------------------------------------
SELECTION is done by the CourtListener search API
(https://www.courtlistener.com/help/api/). That is the part of the job worth
outsourcing: CourtListener has indexed the full text of every opinion, so
asking it for "arbitration agreement enforceable contract" returns cases that
are actually about that, which is what makes this a COHERENT corpus rather than
a random one.

TEXT is fetched from whichever source is available:

  * CourtListener's own `/api/rest/v4/opinions/<id>/` endpoint when
    COURTLISTENER_API_TOKEN is set. Their search endpoint is open to anonymous
    callers, but the full-text endpoints return 401 without a token - a free
    one takes a minute to register and is the preferred path.

  * The Caselaw Access Project's static files (https://static.case.law/)
    otherwise. Same opinions, same public-domain text, no credential required.
    CAP is organised by print reporter, so a case is located by its official
    citation: "537 U.S. 79" -> reporter `us`, volume 537, first page 79.

Both paths produce the identical markdown, so which one ran is recorded in each
document's provenance header rather than being invisible. CAP's `us` reporter
ends at volume 572, so on the fallback path the search is restricted to cases
that have an official U.S. citation inside that range.

Once the files are written, NOTHING downstream knows this tier is different: it
is markdown in a folder, exactly like the other four.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from src.config import CONFIG, configure_stdout
from src.legal_cleaner import to_markdown_document
from src.logging_config import setup_logging, get_logger

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

TIER = "legal_case_law"

COURTLISTENER_SEARCH_URL = "https://www.courtlistener.com/api/rest/v4/search/"
COURTLISTENER_OPINION_URL = "https://www.courtlistener.com/api/rest/v4/opinions/{id}/"
CAP_BASE = "https://static.case.law"
# CAP's U.S. Reports coverage ends here. Cases above it exist on CourtListener
# but have no CAP text, so they are filtered out unless a token is configured.
CAP_MAX_US_VOLUME = 572
# Below this, what came back is an order or a per curiam note rather than a
# reasoned opinion: too short to carry the five sections, and not worth a file.
MIN_OPINION_WORDS = 400

USER_AGENT = (
    "DomainRAG-demo/1.0 (educational student project; cross-domain RAG evaluation)"
)

# Curated for TOPICAL COHERENCE. Three neighbouring areas of private law, not a
# random sample of the U.S. Reports: a leakage measurement is only meaningful if
# the legal corpus is about something, the way the medical corpus is about a
# specific set of conditions and drugs.
#
# THE ANCHOR IS THE PART THAT MATTERS. A relevance-ranked search returns its
# best twenty hits whether or not any of them is on topic, so ranking alone
# produced a "contract" corpus containing a sovereign-immunity case, a
# copyright case and an interstate-compact case - all genuinely responsive to
# the words in the query, none of them about contracts. The anchor is a
# REQUIRED phrase that must appear in the opinion's own text: a case that never
# says "Fair Debt Collection Practices Act" is not a Fair Debt Collection case,
# however highly it ranks. This turns a ranked list into a filtered one, and it
# is why the corpus can be described as being about three topics rather than
# about whatever the search engine felt like returning.
TOPICS: list[tuple[str, str, str]] = [
    (
        "contract formation and arbitration",
        "arbitration agreement enforceable contract",
        r"arbitrat",
    ),
    (
        "contract formation and arbitration",
        "Federal Arbitration Act contract clause enforcement",
        r"Federal Arbitration Act",
    ),
    (
        "breach of contract and damages",
        "breach of contract damages remedy",
        r"breach of (?:the |a |that |their )?contract",
    ),
    (
        "breach of contract and damages",
        "contractual obligation performance breach remedy",
        r"contractual obligation|breach of (?:the |a |that |their )?contract",
    ),
    (
        "consumer protection",
        "Fair Debt Collection Practices Act debt collector",
        r"Fair Debt Collection Practices Act",
    ),
    (
        "consumer protection",
        "Truth in Lending Act disclosure creditor",
        r"Truth in Lending",
    ),
    (
        "consumer protection",
        "unfair or deceptive acts or practices consumer statute",
        r"unfair or deceptive|deceptive (?:acts|practices|trade)",
    ),
]

# "537 U.S. 79" - the official reporter citation, which is what CAP is keyed on.
_US_CITE_RE = re.compile(r"^(?P<volume>\d{1,3}) U\.S\. (?P<page>\d{1,4})$")


def slugify(name: str) -> str:
    """Case name -> filename stem, matching the other tiers' convention."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug[:70].rstrip("_")


# --------------------------------------------------------------------------
# Selection: CourtListener search
# --------------------------------------------------------------------------
def search_courtlistener(
    session: requests.Session, query: str, *, cap_only: bool, page_size: int = 20
) -> list[dict]:
    """Run one topical query and return candidates that can actually be fetched.

    A candidate is usable only if it carries an official "N U.S. M" citation:
    that citation is both the stable identifier used for dedupe and the key CAP
    is organised by. Parallel citations (S. Ct., L. Ed.) are ignored.
    """
    params: dict[str, str] = {
        "q": query,
        "type": "o",
        "court": "scotus",
        "order_by": "score desc",
    }
    if cap_only:
        # CAP volume 572 is roughly the 2013 Term, so this keeps the search
        # inside the range whose text the fallback path can actually retrieve.
        params["filed_before"] = "2013-12-31"

    response = session.get(COURTLISTENER_SEARCH_URL, params=params, timeout=60)
    response.raise_for_status()
    payload = response.json()

    candidates: list[dict] = []
    for result in payload.get("results", [])[:page_size]:
        official = None
        for citation in result.get("citation") or []:
            match = _US_CITE_RE.match(citation.strip())
            if match:
                official = match
                break
        if official is None:
            continue

        volume = int(official.group("volume"))
        if cap_only and volume > CAP_MAX_US_VOLUME:
            continue

        opinions = result.get("opinions") or []
        lead = next(
            (o for o in opinions if o.get("type") in ("lead-opinion", "combined-opinion")),
            opinions[0] if opinions else None,
        )

        candidates.append({
            "case_name": result.get("caseName") or "",
            "court": result.get("court") or "Supreme Court of the United States",
            "date_filed": result.get("dateFiled") or "",
            "docket_number": result.get("docketNumber") or "",
            "citation": official.group(0),
            "volume": volume,
            "page": official.group("page"),
            "absolute_url": "https://www.courtlistener.com"
            + (result.get("absolute_url") or ""),
            "opinion_id": (lead or {}).get("id"),
        })

    return candidates


# --------------------------------------------------------------------------
# Text path A: CourtListener, with a token
# --------------------------------------------------------------------------
def fetch_text_courtlistener(
    session: requests.Session, opinion_id: int, token: str
) -> str | None:
    """Full opinion text from CourtListener. Requires an API token."""
    if not opinion_id:
        return None
    response = session.get(
        COURTLISTENER_OPINION_URL.format(id=opinion_id),
        headers={"Authorization": f"Token {token}"},
        timeout=60,
    )
    if response.status_code == 401:
        logger.error("CourtListener rejected the API token (401).")
        return None
    response.raise_for_status()
    payload = response.json()

    # Preference order: plain text, then the XML/HTML variants stripped of tags.
    # `plain_text` is populated for scanned and OCR'd opinions; the structured
    # fields are populated for the ones harvested from court websites, and every
    # opinion has at least one of them.
    for field in ("plain_text", "xml_harvard", "html_with_citations", "html", "html_lawbox"):
        value = payload.get(field)
        if value and value.strip():
            return _strip_markup(value) if field != "plain_text" else value
    return None


def _strip_markup(markup: str) -> str:
    """Reduce CourtListener's HTML/XML variants to paragraph-per-line text."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", markup)
    text = re.sub(r"(?i)</(p|div|h[1-6]|blockquote)>", "\n", text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = (
        text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        .replace("&nbsp;", " ").replace("&quot;", '"').replace("&#167;", "Section ")
    )
    return re.sub(r"[ \t]+", " ", text)


# --------------------------------------------------------------------------
# Text path B: Caselaw Access Project static files, no credential
# --------------------------------------------------------------------------
_volume_cache: dict[int, list[dict]] = {}


def _cap_volume_metadata(session: requests.Session, volume: int) -> list[dict]:
    """Per-volume case index, fetched once and reused across candidates."""
    if volume not in _volume_cache:
        url = f"{CAP_BASE}/us/{volume}/CasesMetadata.json"
        response = session.get(url, timeout=90)
        response.raise_for_status()
        _volume_cache[volume] = response.json()
        logger.info("CAP volume %d metadata: %d cases", volume, len(_volume_cache[volume]))
    return _volume_cache[volume]


def fetch_text_cap(session: requests.Session, candidate: dict) -> tuple[str, str] | None:
    """Full opinion text from CAP, located by official citation.

    Returns (majority_opinion_text, case_url), or None when the citation does
    not resolve - which happens for the handful of cases whose CAP first_page
    disagrees with the citation CourtListener reports.
    """
    try:
        metadata = _cap_volume_metadata(session, candidate["volume"])
    except requests.RequestException as exc:
        logger.warning("CAP volume %s unavailable: %s", candidate["volume"], exc)
        return None

    page = str(candidate["page"]).lstrip("0") or "0"
    matches = [c for c in metadata if str(c.get("first_page", "")).lstrip("0") == page]
    if not matches:
        logger.warning("CAP: no case at %s", candidate["citation"])
        return None

    file_name = matches[0].get("file_name")
    url = f"{CAP_BASE}/us/{candidate['volume']}/cases/{file_name}.json"
    try:
        case = session.get(url, timeout=90).json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("CAP: could not read %s: %s", url, exc)
        return None

    opinions = (case.get("casebody") or {}).get("opinions") or []
    # The majority is the only opinion indexed. Concurrences and dissents state
    # law that did NOT prevail, and a corpus that answers "what does the case
    # say" must not hand back a dissent as though it were the holding.
    majority = next((o for o in opinions if o.get("type") == "majority"), None)
    if majority is None:
        logger.warning("CAP: no majority opinion for %s", candidate["citation"])
        return None

    return majority.get("text") or "", url


def fetch_opinion_text(
    session: requests.Session, candidate: dict, token: str
) -> tuple[str, str, str] | None:
    """Opinion text from whichever source is available.

    Returns (text, url_the_text_came_from, provenance_sentence), or None when
    neither source has usable text. The provenance sentence ends up in the
    document header, so a reader can always tell which path produced the file.
    """
    if token:
        try:
            text = fetch_text_courtlistener(session, candidate["opinion_id"], token)
        except requests.RequestException as exc:
            logger.warning(
                "CourtListener text failed for %s: %s", candidate["citation"], exc
            )
            text = None
        if text and len(text.split()) >= MIN_OPINION_WORDS:
            return (
                text,
                COURTLISTENER_OPINION_URL.format(id=candidate["opinion_id"]),
                "Text from the CourtListener REST API.",
            )

    result = fetch_text_cap(session, candidate)
    if result:
        text, url = result
        if text and len(text.split()) >= MIN_OPINION_WORDS:
            return (
                text,
                url,
                "Text from the Caselaw Access Project (static.case.law), "
                "which mirrors the print reporter.",
            )
    return None


# --------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real U.S. case law into the legal tier")
    parser.add_argument(
        "--per-topic", type=int, default=3,
        help="opinions to keep per topical query (default 3)",
    )
    parser.add_argument(
        "--max-words", type=int, default=1400,
        help="word budget per opinion, trimmed at a section boundary (default 1400)",
    )
    parser.add_argument("--dry-run", action="store_true", help="do not write files")
    parser.add_argument(
        "--limit", type=int, default=20, help="hard cap on documents written (default 20)"
    )
    args = parser.parse_args()

    token = CONFIG.courtlistener_api_token
    cap_only = not token
    target_dir = Path(CONFIG.documents_dir) / TIER

    print("=" * 78)
    print("  DomainRAG - legal case-law tier fetcher")
    print("=" * 78)
    print(f"  Selection source   : CourtListener search API")
    print(f"  Text source        : "
          f"{'CourtListener API (token configured)' if token else 'Caselaw Access Project (no token)'}")
    print(f"  Topical queries    : {len(TOPICS)}  x {args.per_topic} per topic")
    print(f"  Word budget each   : {args.max_words}")
    print(f"  Destination        : {target_dir}")
    print(f"  Dry run            : {args.dry_run}")
    print("=" * 78)
    print()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    # ---- 1. Select, with the anchor checked against the real text -----
    # Text has to be fetched before a candidate can be accepted, because the
    # anchor is a property of the opinion, not of its title or its rank. So
    # selection and retrieval happen in one pass, ranked-best-first, stopping as
    # soon as a topic has its quota.
    selected: dict[str, dict] = {}    # citation -> candidate (dedupe key)
    rejected: list[tuple[str, str]] = []

    for topic, query, anchor in TOPICS:
        try:
            candidates = search_courtlistener(session, query, cap_only=cap_only)
        except requests.RequestException as exc:
            logger.error("Search failed for %r: %s", query, exc)
            print(f"  [search] {query[:48]:<48} ERROR: {exc}")
            continue

        anchor_re = re.compile(anchor, re.IGNORECASE)
        kept = 0
        examined = 0
        for candidate in candidates:
            if kept >= args.per_topic:
                break
            if candidate["citation"] in selected:
                continue

            examined += 1
            fetched = fetch_opinion_text(session, candidate, token)
            if fetched is None:
                rejected.append((candidate["case_name"], "no usable text"))
                continue
            text, text_url, provenance = fetched

            if not anchor_re.search(text):
                rejected.append((candidate["case_name"], f"off topic (no /{anchor}/)"))
                logger.info(
                    "Rejected %s for topic %r: anchor %r absent",
                    candidate["citation"], topic, anchor,
                )
                continue

            candidate.update(
                topic=topic, text=text, text_url=text_url, provenance=provenance
            )
            selected[candidate["citation"]] = candidate
            kept += 1
            time.sleep(0.4)

        print(f"  [search] {query[:48]:<48} {len(candidates):>3} hits, "
              f"{examined} examined, {kept} kept")
        time.sleep(1.0)   # be polite to the API

    if not selected:
        print("\n  ERROR: no candidates selected. Check network access.")
        return 1

    ordered = sorted(selected.values(), key=lambda c: (c["topic"], c["date_filed"]))[: args.limit]

    # ---- 2. Write -----------------------------------------------------
    if not args.dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)

    print()
    print(f"  {'CASE':<46} {'CITE':<13} {'WORDS':>6}  FILE")
    print(f"  {'-' * 46} {'-' * 13} {'-' * 6}  {'-' * 30}")

    written = 0
    failed: list[str] = [f"{name} - {why}" for name, why in rejected]
    total_words = 0

    for candidate in ordered:
        text = candidate["text"]
        provenance = candidate["provenance"]

        document = to_markdown_document(
            title=candidate["case_name"],
            court=candidate["court"],
            decision_date=candidate["date_filed"],
            citation=candidate["citation"],
            docket_number=candidate["docket_number"],
            opinion_text=text,
            source_url=candidate["absolute_url"],
            text_provenance=provenance,
            selected_by=f"CourtListener search API, topic {candidate['topic']!r}",
            topic=candidate["topic"],
            max_words=args.max_words,
        )

        words = len(document.split())
        total_words += words
        filename = f"{slugify(candidate['case_name'])}.md"
        print(f"  {candidate['case_name'][:46]:<46} {candidate['citation']:<13} "
              f"{words:>6,}  {filename}")

        if not args.dry_run:
            (target_dir / filename).write_text(document, encoding="utf-8")
            written += 1
        logger.info(
            "Wrote %s (%s, %d words) from %s",
            filename, candidate["citation"], words, candidate["text_url"],
        )

    print()
    print("=" * 78)
    print(f"  Written       : {len(ordered)} opinions across "
          f"{len({c['topic'] for c in ordered})} topics")
    print(f"  Total words   : {total_words:,}")
    if failed:
        print(f"  Skipped       : {len(failed)}")
        for name in failed:
            print(f"      - {name}")
    if args.dry_run:
        print("  DRY RUN - nothing written.")
    else:
        print(f"  Files written : {written} -> {target_dir}")
        print()
        print("  Next: python scripts/build_index.py   (the new tier needs no code change)")
    print("=" * 78)
    return 0 if written or args.dry_run else 1


if __name__ == "__main__":
    raise SystemExit(main())
