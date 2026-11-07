"""
Fetch and clean NCI PDQ cancer treatment summaries into the oncology corpus.

    python scripts/fetch_pdq.py
    python scripts/fetch_pdq.py --dry-run
    python scripts/fetch_pdq.py --refresh          # ignore the HTML cache

PDQ (Physician Data Query) is NCI's public-domain cancer information database,
published in parallel versions that map onto this project's tiers:

    patient version              -> data/documents/patient_facing/
    health professional version  -> data/documents/clinical_reference/

Every page is VERIFIED before it is used, not assumed. A PDQ URL can be live and
return 200 while no longer being a PDQ summary: cancer.gov has retired some
patient summaries and 301-redirects their URLs to general hub pages. So a page
is accepted only if (a) no redirect happened and (b) it carries PDQ's section
markup. A page that fails either check is REPORTED as a sourcing gap and not
written - substituting non-PDQ text under a PDQ label would falsify the
provenance every citation depends on.

Raw HTML is cached under data/cache/pdq/ so the cleaner can be re-run and
re-tuned without re-fetching, and so a run is reproducible against the exact
pages it was built from.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from src.config import CONFIG, configure_stdout
from src.logging_config import get_logger, setup_logging
from src.pdq_cleaner import combine_nci_pages, parse_pdq_page, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

BASE = "https://www.cancer.gov"
USER_AGENT = "DomainRAG-demo/1.0 (educational student project; oncology RAG evaluation)"
CACHE_DIR = CONFIG.project_root / "data" / "cache" / "pdq"

# One entry per cancer type. `stem` is the filename in BOTH tiers, so the
# patient and professional versions of one summary share a name.
#
# Two substitutions against the original plan, both forced by what PDQ
# actually publishes (see README, "The oncology corpus"):
#   * LYMPHOMA -> adult Hodgkin. The professional NHL summary has been split by
#     subtype (the old URL redirects to indolent B-cell only) while the patient
#     NHL summary still covers all NHL, so the pair would describe different
#     diseases. Hodgkin still has a matched pair.
#   * COLORECTAL -> colon. PDQ publishes colon and rectal treatment separately;
#     colon is the larger of the two.
# Breast keeps its patient URL deliberately: the script verifies it and reports
# the gap, rather than the gap being hidden by leaving it out.
SOURCES = [
    {"stem": "breast_cancer", "label": "Breast cancer",
     "patient": "/types/breast/patient/breast-treatment-pdq",
     "hp": "/types/breast/hp/breast-treatment-pdq"},
    {"stem": "non_small_cell_lung_cancer", "label": "Lung cancer (non-small cell)",
     "patient": "/types/lung/patient/non-small-cell-lung-treatment-pdq",
     "hp": "/types/lung/hp/non-small-cell-lung-treatment-pdq"},
    {"stem": "colon_cancer", "label": "Colon cancer",
     "patient": "/types/colorectal/patient/colon-treatment-pdq",
     "hp": "/types/colorectal/hp/colon-treatment-pdq"},
    {"stem": "prostate_cancer", "label": "Prostate cancer",
     "patient": "/types/prostate/patient/prostate-treatment-pdq",
     "hp": "/types/prostate/hp/prostate-treatment-pdq"},
    {"stem": "acute_myeloid_leukemia", "label": "Leukemia (adult AML)",
     "patient": "/types/leukemia/patient/adult-aml-treatment-pdq",
     "hp": "/types/leukemia/hp/adult-aml-treatment-pdq"},
    {"stem": "hodgkin_lymphoma", "label": "Lymphoma (adult Hodgkin)",
     "patient": "/types/lymphoma/patient/adult-hodgkin-treatment-pdq",
     "hp": "/types/lymphoma/hp/adult-hodgkin-treatment-pdq"},
    {"stem": "pancreatic_cancer", "label": "Pancreatic cancer",
     "patient": "/types/pancreatic/patient/pancreatic-treatment-pdq",
     "hp": "/types/pancreatic/hp/pancreatic-treatment-pdq"},
    {"stem": "melanoma", "label": "Melanoma",
     "patient": "/types/skin/patient/melanoma-treatment-pdq",
     "hp": "/types/skin/hp/melanoma-treatment-pdq"},
]

TIERS = {"patient": "patient_facing", "hp": "clinical_reference"}

# NCI's SUCCESSOR content where a PDQ patient summary has been retired. Checked
# exhaustively for breast: the treatment, screening, prevention, male breast
# cancer and breast-cancer-during-pregnancy PDQ patient summaries ALL
# 301-redirect to plain-language cancer.gov pages, and NCI's PDQ indexes list
# only professional breast summaries, linking these pages in the patient slot.
# Same publisher, public domain - but NOT PDQ, so the document says so in its
# own header and the sourcing report records it as a substitute, never as PDQ.
NCI_SUCCESSORS = [
    {"stem": "breast_cancer", "label": "Breast cancer", "tier": "patient_facing",
     "title": "Breast Cancer - Patient Information (NCI, not PDQ)",
     "hub": "/types/breast",
     "pages": ["/types/breast/what-is-breast-cancer", "/types/breast/symptoms",
               "/types/breast/diagnosis", "/types/breast/stages"]},
]


def fetch_nci_page(path: str, session: requests.Session, refresh: bool) -> tuple[str | None, str]:
    """Fetch and verify one cancer.gov plain-language page (not PDQ)."""
    cache = CACHE_DIR / "nci_pages" / (path.strip("/").replace("/", "_") + ".html")
    if cache.exists() and not refresh:
        return cache.read_text(encoding="utf-8"), "ok (cached)"
    url = BASE + path
    response = session.get(url, timeout=90)
    if response.status_code != 200:
        return None, f"HTTP {response.status_code}"
    if response.url.rstrip("/") != url.rstrip("/"):
        return None, f"redirected to {response.url.replace(BASE, '')}"
    if "cgdp-article-body__section" not in response.text:
        return None, "no article-body markup"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(response.text, encoding="utf-8")
    return response.text, "ok"


def fetch(path: str, version: str, stem: str, session: requests.Session,
          refresh: bool) -> tuple[str | None, str]:
    """Return (html, status). html is None when the page must not be used."""
    cache = CACHE_DIR / version / f"{stem}.html"
    meta = cache.with_suffix(".json")
    if cache.exists() and meta.exists() and not refresh:
        info = json.loads(meta.read_text(encoding="utf-8"))
        return (cache.read_text(encoding="utf-8") if info["ok"] else None), info["status"]

    url = BASE + path
    response = session.get(url, timeout=90)
    final = response.url.rstrip("/")
    if response.status_code != 200:
        ok, status = False, f"HTTP {response.status_code}"
    elif final != url.rstrip("/"):
        ok, status = False, f"redirected to {final.replace(BASE, '')} (not a PDQ summary)"
    elif "pdq-sections" not in response.text:
        ok, status = False, "no PDQ section markup (not a PDQ summary)"
    else:
        ok, status = True, "ok"

    cache.parent.mkdir(parents=True, exist_ok=True)
    if ok:
        cache.write_text(response.text, encoding="utf-8")
    meta.write_text(json.dumps({
        "url": url, "final_url": final, "ok": ok, "status": status,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, indent=2), encoding="utf-8")
    return (response.text if ok else None), status


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch NCI PDQ summaries")
    parser.add_argument("--patient-words", type=int, default=2500,
                        help="word budget per patient summary (default 2500)")
    parser.add_argument("--hp-words", type=int, default=7000,
                        help="word budget per health-professional summary (default 7000)")
    parser.add_argument("--dry-run", action="store_true", help="do not write documents")
    parser.add_argument("--refresh", action="store_true", help="ignore the HTML cache")
    args = parser.parse_args()

    budgets = {"patient": args.patient_words, "hp": args.hp_words}
    print("=" * 100)
    print("  DomainRAG - NCI PDQ oncology corpus fetcher")
    print("=" * 100)
    print(f"  Cancer types      : {len(SOURCES)}")
    print(f"  Word budgets      : patient {args.patient_words}, professional {args.hp_words}")
    print(f"  Cache             : {CACHE_DIR}")
    print(f"  Dry run           : {args.dry_run}")
    print("=" * 100)
    print()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    report = []

    print(f"  {'CANCER TYPE':<28} {'VERSION':<8} {'FULL':>7} {'KEPT':>6} {'SECTIONS':>9}  {'PDQ UPDATED':<18} STATUS")
    print(f"  {'-' * 28} {'-' * 8} {'-' * 7} {'-' * 6} {'-' * 9}  {'-' * 18} {'-' * 30}")

    for source in SOURCES:
        for version in ("patient", "hp"):
            html, status = fetch(source[version], version, source["stem"], session, args.refresh)
            row = {"cancer_type": source["label"], "stem": source["stem"], "version": version,
                   "url": BASE + source[version], "status": status}
            if html is None:
                print(f"  {source['label']:<28} {version:<8} {'-':>7} {'-':>6} {'-':>9}  {'-':<18} GAP: {status}")
                report.append(row)
                continue

            doc = parse_pdq_page(html, BASE + source[version])
            markdown = to_markdown_document(doc, budgets[version])
            kept_words = len(markdown.split("\n\n\n", 1)[1].split())
            kept_sections = markdown.count("\n## ")
            row.update({"title": doc.title, "updated": doc.updated,
                        "full_words": doc.word_count(), "kept_words": kept_words,
                        "sections_total": len(doc.sections), "sections_kept": kept_sections})
            print(f"  {source['label']:<28} {version:<8} {doc.word_count():>7,} {kept_words:>6,} "
                  f"{kept_sections:>4}/{len(doc.sections):<4}  {doc.updated:<18} ok")

            if not args.dry_run:
                target = CONFIG.documents_dir / TIERS[version] / f"{source['stem']}.md"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(markdown, encoding="utf-8")
                row["written"] = str(target.relative_to(CONFIG.project_root)).replace("\\", "/")
            report.append(row)
            time.sleep(0.5)   # be polite

    # ---- NCI successor documents for retired PDQ patient summaries ----
    for source in NCI_SUCCESSORS:
        fetched, problems = [], []
        for path in source["pages"]:
            html_text, status = fetch_nci_page(path, session, args.refresh)
            if html_text is None:
                problems.append(f"{path}: {status}")
            else:
                fetched.append((BASE + path, html_text))
        row = {"cancer_type": source["label"], "stem": source["stem"],
               "version": "patient (NCI successor, NOT PDQ)", "url": BASE + source["hub"],
               "pages": [BASE + p for p in source["pages"]]}
        if problems or not fetched:
            row["status"] = "; ".join(problems) or "no pages"
            print(f"  {source['label']:<28} {'nci':<8} {'-':>7} {'-':>6} {'-':>9}  {'-':<18} GAP: {row['status']}")
            report.append(row)
            continue
        doc = combine_nci_pages(fetched, source["title"], BASE + source["hub"])
        markdown = to_markdown_document(doc, budgets["patient"])
        kept_words = len(markdown.split("\n\n\n", 1)[1].split())
        row.update({"status": "ok - NCI successor (not PDQ)", "title": doc.title,
                    "updated": doc.updated, "full_words": doc.word_count(),
                    "kept_words": kept_words, "sections_total": len(doc.sections),
                    "sections_kept": markdown.count("\n## ")})
        print(f"  {source['label']:<28} {'nci':<8} {doc.word_count():>7,} {kept_words:>6,} "
              f"{row['sections_kept']:>4}/{len(doc.sections):<4}  {doc.updated[:18]:<18} "
              "ok - NCI successor, NOT PDQ")
        if not args.dry_run:
            target = CONFIG.documents_dir / source["tier"] / f"{source['stem']}.md"
            target.write_text(markdown, encoding="utf-8")
            row["written"] = str(target.relative_to(CONFIG.project_root)).replace("\\", "/")
        report.append(row)

    (CACHE_DIR / "sourcing_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ok = [r for r in report if r["status"].startswith("ok")]
    gaps = [r for r in report if not r["status"].startswith("ok")]
    print()
    print("=" * 100)
    print(f"  Summaries sourced : {len(ok)} of {len(report)}")
    for gap in gaps:
        print(f"  GAP               : {gap['cancer_type']} ({gap['version']}) - {gap['status']}")
    print(f"  Report            : {CACHE_DIR / 'sourcing_report.json'}")
    if not args.dry_run:
        print("  Next              : python scripts/build_index.py")
    print("=" * 100)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
