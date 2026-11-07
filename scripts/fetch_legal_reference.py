"""
Fetch statutory text and sample contract clauses into the legal_reference tier.

    python scripts/fetch_legal_reference.py
    python scripts/fetch_legal_reference.py --dry-run
    python scripts/fetch_legal_reference.py --skip-contracts

TWO SOURCES, ONE TIER
---------------------
STATUTES come from the Cornell Legal Information Institute
(https://www.law.cornell.edu/). U.S. Code text is public domain. The provisions
are chosen to be the LAW THE CASE-LAW TIER APPLIES: the Federal Arbitration Act
behind the arbitration cases, the FDCPA behind the debt-collection cases, the
Truth in Lending Act behind the disclosure cases. That pairing is deliberate -
it is what makes a legal question answerable from two tiers the way a medical
question is answerable from a patient page and a drug label.

CONTRACT CLAUSES come from CUAD (https://www.atticusprojectai.org/cuad), the
Atticus Project's expert-annotated corpus of 510 commercial contracts filed with
the SEC. CC BY 4.0. Their purpose here is STRUCTURAL VARIETY rather than subject
coverage: statutes and opinions are both prose with numbered subdivisions, while
a contract is a flat list of headed clauses, and a chunker that only ever meets
prose has not been shown to handle anything else.

CUAD ships as an 18 MB zip of SQuAD-format JSON. It is downloaded once into
data/cache/ and reused, so re-running this script is cheap and offline.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from src.config import CONFIG, configure_stdout
from src.legal_reference_cleaner import (
    clauses_to_markdown,
    clean_contract_text,
    extract_clauses,
    parse_lii_page,
    statutes_to_markdown,
)
from src.logging_config import setup_logging, get_logger
from src.section_patterns import GENERIC_ROLE, classify_section

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

TIER = "legal_reference"
USER_AGENT = (
    "DomainRAG-demo/1.0 (educational student project; cross-domain RAG evaluation)"
)

LII_BASE = "https://www.law.cornell.edu"
CUAD_URL = "https://raw.githubusercontent.com/TheAtticusProject/cuad/main/data.zip"
CUAD_HOMEPAGE = "https://www.atticusprojectai.org/cuad"

# One document per Act, several provisions each. See statutes_to_markdown for
# why the provisions are grouped rather than written one file per section.
STATUTE_GROUPS: list[dict] = [
    {
        "title": "Federal Arbitration Act - Selected Provisions (9 U.S.C.)",
        "slug": "federal_arbitration_act",
        "collection_url": f"{LII_BASE}/uscode/text/9",
        "note": "The statute applied in the arbitration cases in the case-law tier.",
        "paths": ["uscode/text/9/2", "uscode/text/9/3", "uscode/text/9/4"],
    },
    {
        "title": "Fair Debt Collection Practices Act - Prohibited Practices (15 U.S.C.)",
        "slug": "fdcpa_prohibited_practices",
        "collection_url": f"{LII_BASE}/uscode/text/15/chapter-41/subchapter-V",
        "note": "The statute applied in the debt-collection cases in the case-law tier.",
        "paths": [
            "uscode/text/15/1692d",
            "uscode/text/15/1692e",
            "uscode/text/15/1692f",
        ],
    },
    {
        "title": "Fair Debt Collection Practices Act - Debt Validation and Liability (15 U.S.C.)",
        "slug": "fdcpa_validation_and_liability",
        "collection_url": f"{LII_BASE}/uscode/text/15/chapter-41/subchapter-V",
        "note": "Consumer remedies under the FDCPA.",
        "paths": ["uscode/text/15/1692g", "uscode/text/15/1692k"],
    },
    {
        "title": "Truth in Lending Act - Purpose and Disclosure Duties (15 U.S.C.)",
        "slug": "truth_in_lending_act",
        "collection_url": f"{LII_BASE}/uscode/text/15/chapter-41/subchapter-I",
        "note": "The statute applied in the credit-disclosure cases in the case-law tier.",
        "paths": ["uscode/text/15/1601", "uscode/text/15/1640"],
    },
    {
        "title": "Federal Trade Commission Act - Unfair or Deceptive Acts (15 U.S.C. 45)",
        "slug": "ftc_act_unfair_practices",
        "collection_url": f"{LII_BASE}/uscode/text/15/45",
        "note": "The general federal prohibition on unfair or deceptive trade practices.",
        "paths": ["uscode/text/15/45"],
    },
    {
        "title": "Uniform Commercial Code Article 2 - Warranties and Remedies",
        "slug": "ucc_article_2_warranties",
        "collection_url": f"{LII_BASE}/ucc/2",
        "note": "Model contract law on warranties and limitation of remedy.",
        "paths": ["ucc/2/2-313", "ucc/2/2-314", "ucc/2/2-315", "ucc/2/2-719"],
    },
]

# Clause roles worth keeping from a CUAD contract. A filing has forty clauses,
# most of them boilerplate about notices and counterparts; these are the ones a
# question could plausibly be asked about, and they are also exactly the five
# structures the contract family in section_patterns.py exists to recognise.
WANTED_CLAUSE_ROLES = {
    "definitions", "obligations", "termination", "governing_law",
    "indemnification", "liability", "confidentiality", "payment", "assignment",
}
MIN_CLAUSES_PER_CONTRACT = 4

# CUAD is drawn from EDGAR, and EDGAR is full of pharmaceutical companies:
# the first pass over it selected a Dova Pharmaceuticals supply agreement, a
# Pacira Pharmaceuticals commercial agreement and a Kiromic Biopharma
# consulting agreement.
#
# THAT WOULD HAVE BROKEN THE MEASUREMENT THIS TIER EXISTS TO SUPPORT. Leakage is
# "did a medical question retrieve a legal document", and a legal document whose
# title and every clause say "Pharmaceuticals", "clinical" and "Product" shares
# vocabulary with the drug labels by accident. A leakage hit on such a document
# would say something about corpus curation, not about the retriever - and a
# leakage MISS would be equally uninformative.
#
# So the legal tier is kept lexically disjoint from the medical tiers on
# purpose, and the exclusion is recorded here rather than done silently,
# because it is a real limitation: this corpus cannot measure how the system
# behaves when the two domains genuinely share vocabulary.
MEDICAL_VOCABULARY_RE = re.compile(
    r"pharma|biotech|biopharm|therapeutic|clinical|medic|health|hospital"
    r"|diagnost|drug|vaccine|patient|oncolog|genomic|surgic|dental|nurs",
    re.IGNORECASE,
)


def fetch_html(session: requests.Session, url: str, attempts: int = 4) -> str | None:
    """GET with backoff. LII resets the connection on rapid repeat requests."""
    for attempt in range(attempts):
        try:
            response = session.get(url, timeout=60)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            logger.warning("Fetch failed (%d/%d) %s: %s", attempt + 1, attempts, url, exc)
            time.sleep(2.0 * (attempt + 1))
    return None


# --------------------------------------------------------------------------
def build_statutes(session: requests.Session, target_dir: Path, dry_run: bool) -> list[tuple[str, int]]:
    """Fetch every statute group and write one markdown document per group."""
    written: list[tuple[str, int]] = []

    for group in STATUTE_GROUPS:
        statutes = []
        for path in group["paths"]:
            url = f"{LII_BASE}/{path}"
            page = fetch_html(session, url)
            if page is None:
                print(f"    ! {path}: unreachable")
                continue
            statute = parse_lii_page(page, url)
            if statute is None or statute.word_count < 40:
                print(f"    ! {path}: no usable statutory text")
                continue
            statutes.append(statute)
            time.sleep(1.5)   # LII is a public service; do not hammer it

        if not statutes:
            print(f"  {group['slug']:<38} SKIPPED (nothing retrieved)")
            continue

        document = statutes_to_markdown(
            document_title=group["title"],
            statutes=statutes,
            collection_url=group["collection_url"],
            note=group["note"],
        )
        words = len(document.split())
        filename = f"{group['slug']}.md"
        print(f"  {group['slug']:<38} {len(statutes)} sections, {words:>5,} words  {filename}")
        if not dry_run:
            (target_dir / filename).write_text(document, encoding="utf-8")
        written.append((filename, words))

    return written


# --------------------------------------------------------------------------
def load_cuad(session: requests.Session, cache_dir: Path) -> list[dict] | None:
    """Download CUAD once, then read it from the local cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    archive = cache_dir / "cuad_data.zip"

    if not archive.exists():
        print(f"  Downloading CUAD ({CUAD_URL}) ...")
        try:
            response = session.get(CUAD_URL, timeout=300)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("CUAD download failed: %s", exc)
            print(f"    ERROR: {exc}")
            return None
        archive.write_bytes(response.content)
        print(f"    cached {len(response.content) / 1e6:.1f} MB -> {archive}")

    with zipfile.ZipFile(archive) as bundle:
        payload = json.loads(bundle.read("CUADv1.json"))
    return payload["data"]


def build_contracts(
    contracts: list[dict], target_dir: Path, dry_run: bool, limit: int
) -> list[tuple[str, int]]:
    """Turn the best-structured CUAD contracts into clause documents.

    "Best structured" is measured, not assumed: a filing is only usable if
    reflowing it yields at least MIN_CLAUSES_PER_CONTRACT clauses whose headings
    resolve to a known contract role. Plenty of EDGAR contracts are scanned
    tables or one continuous block of text, and those produce nothing a
    section-aware chunker can use.
    """
    written: list[tuple[str, int]] = []
    excluded = 0

    for contract in contracts:
        if len(written) >= limit:
            break

        raw_title = contract.get("title", "")
        context = contract["paragraphs"][0]["context"]

        # See MEDICAL_VOCABULARY_RE: a pharmaceutical contract would confound
        # the leakage metric rather than test it. The title is checked, and so
        # is the opening of the contract, because the party names live there.
        if MEDICAL_VOCABULARY_RE.search(raw_title) or MEDICAL_VOCABULARY_RE.search(
            context[:2000]
        ):
            excluded += 1
            logger.info("Excluded %s: medical vocabulary would confound leakage", raw_title)
            continue

        clauses = extract_clauses(clean_contract_text(context))

        wanted = [
            clause for clause in clauses
            if classify_section(clause.name, TIER) is not GENERIC_ROLE
            and classify_section(clause.name, TIER).role in WANTED_CLAUSE_ROLES
            and clause.word_count >= 25
        ]
        if len(wanted) < MIN_CLAUSES_PER_CONTRACT:
            continue

        # "LIMEENERGYCO_09_09_1999-EX-10-DISTRIBUTOR AGREEMENT" -> a readable
        # title. The filing name is the only identifier CUAD carries, and it is
        # an EDGAR exhibit filename, so it is picked apart rather than trusted:
        # the company is everything before the exhibit marker with the filing
        # date stripped, and the agreement type is what follows it.
        company, _, kind = raw_title.partition("-EX-")
        company = re.sub(r"_\d[\d_]*$", "", company).replace("_", " ").title().strip()
        # Exhibit numbers look like "10", "99.H.2" or "4.1" - a digit followed
        # by digits, dots and single letters - and are not part of the title.
        kind = re.sub(r"^\d[\dA-Za-z.]*[-_ ]+", "", kind).replace("_", " ").title().strip()
        kind = re.sub(r"\s+", " ", kind) or "Commercial Agreement"
        if not company or company.isdigit():
            company = "Undisclosed Party"
        document_title = f"{kind} - {company} (Sample Clauses)"

        document = clauses_to_markdown(
            document_title=document_title,
            source_name=raw_title,
            clauses=wanted,
            source_url=CUAD_HOMEPAGE,
        )
        words = len(document.split())
        slug = re.sub(r"[^a-z0-9]+", "_", document_title.lower()).strip("_")[:70]
        filename = f"{slug}.md"
        roles = sorted({classify_section(c.name, TIER).role for c in wanted})
        print(f"  {slug[:38]:<38} {len(wanted)} clauses, {words:>5,} words  "
              f"[{', '.join(roles)}]")
        if not dry_run:
            (target_dir / filename).write_text(document, encoding="utf-8")
        written.append((filename, words))

    if excluded:
        print(f"  ({excluded} contract(s) excluded for medical vocabulary - see "
              f"MEDICAL_VOCABULARY_RE)")
    return written


# --------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch statutes and contract clauses")
    parser.add_argument("--dry-run", action="store_true", help="do not write files")
    parser.add_argument("--skip-statutes", action="store_true")
    parser.add_argument("--skip-contracts", action="store_true")
    parser.add_argument(
        "--contracts", type=int, default=5, help="how many CUAD contracts to use (default 5)"
    )
    args = parser.parse_args()

    target_dir = Path(CONFIG.documents_dir) / TIER
    cache_dir = Path(CONFIG.project_root) / "data" / "cache"

    print("=" * 78)
    print("  DomainRAG - legal reference tier fetcher")
    print("=" * 78)
    print(f"  Statutes           : Cornell LII ({len(STATUTE_GROUPS)} groups)")
    print(f"  Contract clauses   : CUAD / Atticus Project ({args.contracts} contracts)")
    print(f"  Destination        : {target_dir}")
    print(f"  Dry run            : {args.dry_run}")
    print("=" * 78)
    print()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    if not args.dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)

    written: list[tuple[str, int]] = []

    if not args.skip_statutes:
        print("  STATUTES (Cornell LII)")
        print(f"  {'-' * 74}")
        written += build_statutes(session, target_dir, args.dry_run)
        print()

    if not args.skip_contracts:
        print("  CONTRACT CLAUSES (CUAD)")
        print(f"  {'-' * 74}")
        contracts = load_cuad(session, cache_dir)
        if contracts is None:
            print("    CUAD unavailable; skipping the contract half of this tier.")
        else:
            written += build_contracts(contracts, target_dir, args.dry_run, args.contracts)
        print()

    print("=" * 78)
    print(f"  Documents     : {len(written)}")
    print(f"  Total words   : {sum(w for _f, w in written):,}")
    if args.dry_run:
        print("  DRY RUN - nothing written.")
    else:
        print(f"  Files written : {len(written)} -> {target_dir}")
        print()
        print("  Next: python scripts/build_index.py")
    print("=" * 78)
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
