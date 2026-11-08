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
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import MANIFEST_DIR
from src.corpus_sources import classify_cancer_type
from src.logging_config import setup_logging, get_logger
from src.wikipedia_cleaner import clean_wikitext, to_markdown_document

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

API_URL = "https://en.wikipedia.org/w/api.php"
# The API requires a descriptive User-Agent; anonymous requests get throttled.
USER_AGENT = "ClinicalRAG-demo/1.0 (educational student project; hybrid RAG evaluation)"

TIER = "wikipedia_general"

# How many times a rate-limited or 5xx batch is retried before it is logged
# and skipped. See fetch_wikitext for the measurement that put it here.
MAX_RETRIES = 5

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

# ONCOLOGY SCALE-UP EXPANSION (the --expand flag). The eight DEFAULT_TITLES
# above are CONCEPT articles, chosen so the tier supplies background without
# duplicating a per-cancer PDQ summary. At 4,000 documents the tier has to be
# bigger than eight, so this list covers the rest of the oncology concept
# space: modalities, drug classes, biomarkers and genes, pathology and staging
# vocabulary, imaging, supportive care, epidemiology and research method.
#
# It stays CONCEPT-SCOPED for the original reason - the PDQ tiers own the
# per-disease material - with one deliberate exception, marked at the end: a
# set of disease articles for cancers PDQ covers thinly or not at all.
#
# Two rules this list obeys, both enforced in main() rather than by convention:
#   * It never re-fetches a DEFAULT_TITLES entry. Those eight documents are
#     part of the pre-scale baseline that the Part 4 regression compares
#     against, and Wikipedia articles change: re-fetching one would rewrite it
#     with a newer revision and silently invalidate that comparison.
#   * --skip-existing (ON by default with --expand) refuses to overwrite ANY
#     file already in the tier, so a re-run adds and never edits.
EXPANSION_TITLES = [
    "Cancer treatment", "Surgical oncology", "Radiation oncology",
    "Brachytherapy", "Proton therapy", "External beam radiotherapy",
    "Intensity-modulated radiation therapy", "Chemoradiotherapy",
    "Neoadjuvant therapy", "Adjuvant therapy", "Palliative care",
    "Hospice care", "Hematopoietic stem cell transplantation",
    "Cancer vaccine", "Oncolytic virus", "Photodynamic therapy",
    "Radiofrequency ablation", "Cryosurgery", "Hyperthermia therapy",
    "Chimeric antigen receptor T cell", "Adoptive cell transfer",
    "Antibody-drug conjugate", "Monoclonal antibody therapy",
    "Checkpoint inhibitor", "Bispecific monoclonal antibody",
    "Hormonal therapy (oncology)", "Androgen deprivation therapy",
    "Aromatase inhibitor", "Selective estrogen receptor modulator",
    "Stereotactic surgery", "Mastectomy", "Lumpectomy", "Prostatectomy",
    "Colectomy", "Lobectomy (lung)", "Whipple procedure", "Antineoplastic",
    "Alkylating antineoplastic agent", "Antimetabolite",
    "Topoisomerase inhibitor", "Mitotic inhibitor", "Taxane", "Anthracycline",
    "Platinum-based antineoplastic", "Tyrosine kinase inhibitor",
    "PARP inhibitor", "CDK inhibitor", "mTOR inhibitor",
    "Proteasome inhibitor", "Angiogenesis inhibitor",
    "Histone deacetylase inhibitor", "BRAF inhibitor", "MEK inhibitor",
    "EGFR inhibitor", "Vascular endothelial growth factor",
    "Pharmacokinetics", "Drug resistance", "Multiple drug resistance",
    "Maximum tolerated dose", "Therapeutic index", "Vinca alkaloid",
    "Antifolate", "Nucleoside analogue", "Immunomodulatory imide drug",
    "HER2", "Estrogen receptor", "Progesterone receptor", "PD-L1",
    "Programmed cell death protein 1", "BRCA1", "BRCA2", "P53", "KRAS",
    "Epidermal growth factor receptor", "MYC", "PTEN",
    "Microsatellite instability", "Tumor mutational burden",
    "DNA mismatch repair", "Oncogene", "Tumor suppressor gene",
    "Philadelphia chromosome", "Fusion gene", "Loss of heterozygosity",
    "Circulating tumor DNA", "Liquid biopsy", "Tumor marker",
    "Carcinoembryonic antigen", "Prostate-specific antigen", "CA-125",
    "Alpha-fetoprotein", "Ki-67 (protein)", "Anaplastic lymphoma kinase",
    "BCR-ABL fusion protein", "Human epidermal growth factor receptor",
    "Carcinogenesis", "Tumor microenvironment", "Angiogenesis", "Apoptosis",
    "Cell cycle", "Cancer stem cell", "Epithelial-mesenchymal transition",
    "Dysplasia", "Hyperplasia", "Neoplasm", "Carcinoma", "Adenocarcinoma",
    "Squamous cell carcinoma", "Sarcoma", "Carcinoma in situ",
    "Grading (tumors)", "TNM staging system", "Lymph node",
    "Sentinel lymph node", "Lymphadenectomy", "Histopathology",
    "Immunohistochemistry", "Frozen section procedure", "Biopsy",
    "Fine-needle aspiration", "Cytopathology", "Flow cytometry",
    "Paraneoplastic syndrome", "Cachexia", "Tumor lysis syndrome",
    "Benign tumor", "Precancerous condition", "Leukocyte",
    "Bone marrow examination", "Minimal residual disease", "Medical imaging",
    "CT scan", "Magnetic resonance imaging", "Positron emission tomography",
    "Mammography", "Medical ultrasound", "Bone scintigraphy", "Endoscopy",
    "Colonoscopy", "Bronchoscopy",
    "Response evaluation criteria in solid tumors", "Radiomics",
    "Contrast agent", "Nuclear medicine",
    "Chemotherapy-induced peripheral neuropathy", "Febrile neutropenia",
    "Neutropenia", "Anemia", "Thrombocytopenia", "Mucositis", "Hair loss",
    "Antiemetic", "Granulocyte colony-stimulating factor", "Erythropoietin",
    "Bisphosphonate", "Opioid", "Cancer pain", "Fatigue", "Cardiotoxicity",
    "Extravasation", "Oncologic emergency", "Lymphedema",
    "Peripherally inserted central catheter", "Central venous catheter",
    "Blood transfusion", "Epidemiology of cancer", "Cancer screening",
    "Cancer prevention", "Carcinogen", "Tobacco smoking",
    "Human papillomavirus infection", "Helicobacter pylori", "Hepatitis B",
    "Ionizing radiation", "Occupational cancer", "Overdiagnosis",
    "Lead time bias", "Five-year survival rate", "Survival rate",
    "Progression-free survival", "Clinical trial",
    "Phases of clinical research", "Randomized controlled trial",
    "Informed consent", "Evidence-based medicine", "Systematic review",
    "Meta-analysis", "Hazard ratio", "Kaplan-Meier estimator",
    "Confidence interval", "Number needed to treat",
    "Intention-to-treat analysis", "Cancer registry",
    "Surveillance, Epidemiology, and End Results", "Cancer research",
    "Precision medicine", "Pharmacogenomics",
    "National Comprehensive Cancer Network", "Relative risk", "Odds ratio",
    "Sensitivity and specificity", "Positive predictive value",
    "Hereditary breast and ovarian cancer syndrome", "Lynch syndrome",
    "Familial adenomatous polyposis", "Li-Fraumeni syndrome",
    "Von Hippel-Lindau disease", "Multiple endocrine neoplasia",
    "Neurofibromatosis type I", "Retinoblastoma protein", "Genetic testing",
    "Genetic counseling", "Tumor suppressor", "Myelodysplastic syndrome",
    "Myeloproliferative neoplasm", "Gastrointestinal stromal tumor",
    "Neuroendocrine tumor", "Mesothelioma", "Merkel-cell carcinoma",
    "Cholangiocarcinoma", "Adrenocortical carcinoma", "Thymoma",
    "Pheochromocytoma", "Cancer of unknown primary origin", "Germ cell tumor",
    "Choriocarcinoma", "Medulloblastoma", "Ependymoma", "Multiple myeloma",
    "Chronic lymphocytic leukemia", "Chronic myelogenous leukemia",
    "Acute lymphoblastic leukemia", "Diffuse large B-cell lymphoma",
    "Follicular lymphoma", "Mantle cell lymphoma",
    "Cutaneous T cell lymphoma", "Renal cell carcinoma", "Bladder cancer",
    "Testicular cancer", "Hepatocellular carcinoma", "Esophageal cancer",
    "Stomach cancer", "Cervical cancer", "Endometrial cancer",
    "Ovarian cancer", "Thyroid cancer", "Head and neck cancer",
    "Nasopharyngeal carcinoma", "Glioblastoma", "Neuroblastoma",
    "Osteosarcoma", "Ewing sarcoma", "Basal-cell carcinoma",
    "Small-cell carcinoma",
]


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

    RETRIES ON 429. At eight articles this function never needed it. Asking for
    254 did: the MediaWiki API returned 429 for 41 of 51 batches and the run
    came back with 49 articles instead of 254, reporting each failure correctly
    and losing the content anyway. So a 429 or 5xx is now waited out - honouring
    Retry-After when the API sends it - and only a persistent failure is raised
    for the caller to log and skip.
    """
    params = {
        "action": "query",
        "prop": "revisions|info",
        "rvprop": "content|ids",
        "rvslots": "main",
        "titles": "|".join(titles),
        "format": "json",
        "formatversion": "2",
        "redirects": "1",
        "inprop": "url",
    }

    response = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(API_URL, params=params, timeout=60)
        except requests.RequestException as exc:
            # A sustained burst does not come back as 429 for long: the server
            # starts refusing the connection outright, which arrives here as a
            # ConnectionError and not as a status code. Retrying only on status
            # codes therefore looked like it was handling rate limiting while
            # losing exactly the batches that were being rate-limited.
            if attempt == MAX_RETRIES:
                raise
            wait = min(8.0 * attempt, 60.0)
            logger.warning(
                "Wikipedia API connection failed (%s); waiting %.0fs "
                "(attempt %d/%d).", type(exc).__name__, wait, attempt, MAX_RETRIES,
            )
            time.sleep(wait)
            continue

        if response.status_code == 200:
            break
        if response.status_code not in (429, 500, 502, 503, 504):
            response.raise_for_status()
        retry_after = response.headers.get("Retry-After")
        try:
            wait = float(retry_after) if retry_after else min(5.0 * attempt, 30.0)
        except ValueError:
            wait = min(5.0 * attempt, 30.0)
        logger.warning(
            "Wikipedia API returned %s for %d title(s); waiting %.0fs (attempt %d/%d).",
            response.status_code, len(titles), wait, attempt, MAX_RETRIES,
        )
        time.sleep(wait)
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
    parser.add_argument(
        "--batch-delay", type=float, default=2.0,
        help="seconds between API requests (default 2.0; 1.0 was enough for "
             "eight articles and drew 429s for 254)",
    )
    parser.add_argument(
        "--expand", action="store_true",
        help="fetch EXPANSION_TITLES (the oncology scale-up list) instead of the "
             "original eight concept articles",
    )
    parser.add_argument(
        "--skip-existing", action="store_true", default=None,
        help="never overwrite a file already in the tier. Defaults ON with "
             "--expand, OFF otherwise.",
    )
    args = parser.parse_args()

    if args.titles:
        titles = args.titles
    elif args.expand:
        # DEFAULT_TITLES are excluded by construction rather than by trusting
        # the list not to repeat them: re-fetching one would rewrite a document
        # the pre-scale baseline depends on.
        reserved = {slugify(t) for t in DEFAULT_TITLES}
        titles = [t for t in EXPANSION_TITLES if slugify(t) not in reserved]
    else:
        titles = DEFAULT_TITLES
    skip_existing = args.expand if args.skip_existing is None else args.skip_existing
    target_dir = Path(CONFIG.documents_dir) / TIER

    print("=" * 78)
    print("  DomainRAG - Wikipedia tier fetcher")
    print("=" * 78)
    print(f"  Articles requested : {len(titles)}")
    print(f"  Mode               : "
          f"{'expansion' if args.expand else 'default curated list'}")
    print(f"  Skip existing      : {skip_existing}")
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
            time.sleep(args.batch_delay)   # be polite to the API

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
    skipped_existing = 0
    manifest_rows: list[dict] = []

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

        # One manifest row per article, in the same shape the other fetchers
        # write (see src/corpus_fetch.CorpusWriter.save_manifest), so
        # scripts/corpus_report.py can account for this tier's provenance and
        # licence the same way it accounts for every other tier's.
        manifest_rows.append({
            "document_id": f"{TIER}/{Path(filename).stem}",
            "state": "unchanged" if (target_dir / filename).exists() else "written",
            "source": "wikipedia",
            "url": data["url"],
            "license": "CC BY-SA 4.0",
            "cancer_type": classify_cancer_type(title, document[:4000]),
            "words": kept_words,
            "revision_id": data.get("revid"),
            "raw_words": raw_words,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })

        if skip_existing and (target_dir / filename).exists():
            print(f"    [already present, not overwritten] {filename}")
            skipped_existing += 1
            continue

        if not args.dry_run:
            (target_dir / filename).write_text(document, encoding="utf-8")
            written += 1
        logger.info(
            "Cleaned %s: %d raw words -> %d clean -> %d kept",
            title, raw_words, clean_words, kept_words,
        )

    manifest_path = MANIFEST_DIR / f"{TIER}__wikipedia.json"
    if not args.dry_run and manifest_rows:
        MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
        # A re-run fetches a SUBSET (whatever --titles or --expand asked for),
        # so the manifest is merged with what is already recorded rather than
        # replacing it. Keyed by document_id, newest row wins.
        existing: dict[str, dict] = {}
        if manifest_path.exists():
            try:
                previous = json.loads(manifest_path.read_text(encoding="utf-8"))
                existing = {r["document_id"]: r for r in previous.get("documents", [])}
            except (OSError, json.JSONDecodeError, KeyError):
                existing = {}
        for row in manifest_rows:
            existing[row["document_id"]] = row
        manifest_path.write_text(json.dumps({
            "source": "wikipedia",
            "tier": TIER,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "filters": {
                "max_words": args.max_words,
                "license_note": "Wikipedia text is CC BY-SA 4.0. This tier is "
                                "governed by its own fetcher and is labelled as "
                                "CC BY-SA in every document header; the CC BY / "
                                "CC0 whitelist applies to research_literature.",
                "off_topic_sentence_filters": list(ONCOLOGY_OFF_TOPIC_SENTENCES)
                                              if titles is DEFAULT_TITLES else [],
            },
            "documents": [existing[k] for k in sorted(existing)],
        }, indent=2), encoding="utf-8")

    print()
    print("=" * 78)
    print(f"  Articles      : {len(fetched)}")
    print(f"  Already present, not overwritten: {skipped_existing}")
    print(f"  Raw wikitext  : {total_raw:,} words")
    print(f"  After cleaning: {total_clean:,} words "
          f"({(1 - total_clean / total_raw) * 100:.0f}% removed as markup)")
    print(f"  After curation: {total_kept:,} words written")
    if args.dry_run:
        print("  DRY RUN - nothing written.")
    else:
        print(f"  Files written : {written} -> {target_dir}")
        print(f"  Manifest      : {manifest_path}")
        print()
        print("  Next: python scripts/build_index.py   (the new tier needs no code change)")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
