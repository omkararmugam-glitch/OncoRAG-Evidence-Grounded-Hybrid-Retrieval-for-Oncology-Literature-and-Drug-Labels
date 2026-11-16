"""
Corpus-integrity tests: checks on the documents actually on disk.

WHY THIS FILE EXISTS
--------------------
A fetcher bug put health-professional text into the patient tier for 115 of
197 documents, and **nothing caught it**. Every other guard in the project was
looking elsewhere:

  - the HTTP layer was happy: it served a 200 and cached it;
  - the cleaner was happy: the HTML it got was a valid PDQ summary;
  - content-hash dedup could not see it, because the two tiers trim to
    different word budgets (2,500 against 7,000), so the patient copy was not
    byte-identical to the professional one - and the two CorpusWriters hold
    separate hash sets in any case;
  - the retrieval metrics were happy: the documents retrieved perfectly well.
    They were simply filed under a tier that misdescribed them.

The root cause was that the HTTP cache key was derived from the filename stem,
which deliberately strips the `/patient/` and `/hp/` path segment so the two
versions can share a name inside their different tiers. The two requests
therefore collided in the cache.

The lesson generalises past that one bug: **a tier label is a claim about a
document, and claims about documents need tests.** Every assertion here is on
the corpus as it sits on disk, so it fails whether the cause was a cache
collision, a bad URL list, a redirect, or a hand-edited file.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, TIER_LABELS
from src.corpus_fetch import MANIFEST_DIR, license_is_reuse_permitting
from src.ingestion import compute_content_hash

DOCUMENTS = Path(CONFIG.documents_dir)
TIERS = ("patient_facing", "clinical_reference", "wikipedia_general",
         "research_literature", "clinical_trials")


def documents_in(tier: str) -> list[Path]:
    directory = DOCUMENTS / tier
    return sorted(directory.glob("*.md")) if directory.exists() else []


@pytest.fixture(scope="module")
def corpus() -> dict[str, list[Path]]:
    found = {tier: documents_in(tier) for tier in TIERS}
    if not any(found.values()):
        pytest.skip("no corpus on disk")
    return found


@pytest.fixture(scope="module")
def manifest_rows() -> dict[str, dict]:
    rows: dict[str, dict] = {}
    if MANIFEST_DIR.exists():
        for path in sorted(MANIFEST_DIR.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for row in payload.get("documents", []):
                rows[row["document_id"]] = row
    return rows


def first_line(path: Path) -> str:
    with path.open(encoding="utf-8") as handle:
        return handle.readline().strip()


# --------------------------------------------------------------------------
# THE REGRESSION TEST FOR THE BUG ABOVE
# --------------------------------------------------------------------------
def test_patient_tier_holds_no_health_professional_documents(corpus):
    """A document whose own title says "Health Professional Version" must not
    be in patient_facing.

    This is the exact failure that occurred. The tier heading the answer
    renders over this text is "Patient Information (NCI Patient Version)", so
    a professional summary here is a mislabelling the reader cannot detect.
    """
    offenders = [
        path.name for path in corpus["patient_facing"]
        if "health professional version" in first_line(path).lower()
    ]
    assert not offenders, (
        f"{len(offenders)} patient_facing document(s) are health-professional "
        f"summaries: {offenders[:6]}"
    )


def test_professional_tier_holds_no_patient_documents(corpus):
    """The mirror image, which the same bug could equally have produced."""
    offenders = [
        path.name for path in corpus["clinical_reference"]
        if re.search(r"-\s*patient version\s*$", first_line(path), re.IGNORECASE)
    ]
    assert not offenders, (
        f"{len(offenders)} clinical_reference document(s) are patient "
        f"summaries: {offenders[:6]}"
    )


def test_pdq_document_url_matches_its_tier(corpus):
    """A /patient/ URL belongs to patient_facing and /hp/ to clinical_reference.

    Checks the provenance line against the folder, which catches a document
    filed in the wrong tier even when its title is ambiguous.
    """
    mismatches: list[str] = []
    for tier in ("patient_facing", "clinical_reference"):
        for path in corpus[tier]:
            text = path.read_text(encoding="utf-8")[:1200]
            match = re.search(r"^>\s*Source:\s*(\S+)", text, re.MULTILINE)
            if not match or "cancer.gov" not in match.group(1):
                continue
            url = match.group(1)
            basename = url.rstrip("/").rsplit("/", 1)[-1]
            is_professional = (
                "/hp/" in url or basename.endswith("-hp-pdq")
                or basename.startswith("hp-")
            )
            expected = "clinical_reference" if is_professional else "patient_facing"
            if expected != tier:
                mismatches.append(f"{tier}/{path.stem} <- {url}")
    assert not mismatches, (
        f"{len(mismatches)} PDQ document(s) in the wrong tier for their URL: "
        f"{mismatches[:6]}"
    )


def test_no_document_text_is_duplicated_across_tiers(corpus):
    """The same text must not appear in two tiers under any name.

    Content dedup runs per tier, so this is the one duplication the writers
    cannot see. Two tiers holding the same passage would double-count it in
    every retrieval and let one answer cite it under two different tier
    headings.
    """
    seen: dict[str, str] = {}
    duplicates: list[str] = []
    for tier in TIERS:
        for path in corpus[tier]:
            digest = compute_content_hash(path.read_text(encoding="utf-8"))
            if digest in seen and seen[digest].split("/")[0] != tier:
                duplicates.append(f"{tier}/{path.stem} == {seen[digest]}")
            else:
                seen[digest] = f"{tier}/{path.stem}"
    assert not duplicates, (
        f"{len(duplicates)} document(s) duplicated across tiers: {duplicates[:6]}"
    )


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------
def test_every_document_has_a_source_url(corpus):
    missing: list[str] = []
    for tier in TIERS:
        for path in corpus[tier]:
            text = path.read_text(encoding="utf-8")[:1500]
            if not re.search(r"^>\s*Source:\s*https?://", text, re.MULTILINE):
                missing.append(f"{tier}/{path.stem}")
    assert not missing, (
        f"{len(missing)} document(s) with no `> Source:` line: {missing[:6]}"
    )


def test_every_document_starts_with_a_title(corpus):
    bad: list[str] = []
    for tier in TIERS:
        for path in corpus[tier]:
            if not first_line(path).startswith("# "):
                bad.append(f"{tier}/{path.stem}")
    assert not bad, f"{len(bad)} document(s) with no H1: {bad[:6]}"


def test_no_document_title_is_fda_highlights_boilerplate(corpus):
    """The SPL <title> trap: using it names every label "These highlights do
    not include all the information needed to use X safely...", and the title
    is prefixed onto every chunk for indexing."""
    offenders = [
        path.name for path in corpus["clinical_reference"]
        if first_line(path).lower().startswith("# these highlights")
    ]
    assert not offenders, offenders[:6]


def test_scale_up_documents_have_a_manifest_row(corpus, manifest_rows):
    """Every document fetched by the new fetchers records its provenance.

    The 24 pre-scale documents predate the manifest convention and are
    exempted BY NAME, so the exemption cannot quietly grow.
    """
    pre_scale = {
        "breast_cancer", "non_small_cell_lung_cancer", "colon_cancer",
        "prostate_cancer", "acute_myeloid_leukemia", "hodgkin_lymphoma",
        "pancreatic_cancer", "melanoma",
        "cancer_biomarker", "cancer_immunotherapy", "cancer_staging",
        "chemotherapy", "metastasis", "oncology", "radiation_therapy",
        "targeted_therapy",
    }
    orphans: list[str] = []
    for tier in TIERS:
        for path in corpus[tier]:
            document_id = f"{tier}/{path.stem}"
            if document_id not in manifest_rows and path.stem not in pre_scale:
                orphans.append(document_id)
    assert not orphans, (
        f"{len(orphans)} document(s) with no manifest provenance: {orphans[:6]}"
    )


def test_research_literature_licences_permit_redistribution(manifest_rows):
    rows = [r for r in manifest_rows.values()
            if r["document_id"].startswith("research_literature/")]
    if not rows:
        pytest.skip("no research_literature manifest rows")
    bad = [r["document_id"] for r in rows
           if not license_is_reuse_permitting(r.get("license", ""))]
    assert not bad, f"{len(bad)} article(s) with a non-permitting licence: {bad[:5]}"


def test_every_manifest_row_records_a_licence_and_a_date(manifest_rows):
    if not manifest_rows:
        pytest.skip("no manifests")
    incomplete = [
        document_id for document_id, row in manifest_rows.items()
        if not row.get("license")
        # A document with no fetch record at all (the 23 legacy, pre-manifest
        # documents) has an UNKNOWN date; that is recorded as null, never invented.
        or (not row.get("fetched_at") and row.get("state") != "backfilled_from_header")
    ]
    assert not incomplete, incomplete[:6]


# --------------------------------------------------------------------------
# Tier registration and framing
# --------------------------------------------------------------------------
def test_every_tier_on_disk_is_a_registered_tier(corpus):
    unknown = [tier for tier, files in corpus.items()
               if files and tier not in TIER_LABELS]
    assert not unknown, unknown


def test_trial_records_carry_their_not_guidance_framing(corpus):
    """The eligibility-as-advice risk is mitigated in the document itself, so
    the framing has to actually be there."""
    files = corpus["clinical_trials"]
    if not files:
        pytest.skip("no clinical_trials documents")
    missing = []
    for path in files[:200]:
        head = path.read_text(encoding="utf-8")[:1600].lower()
        if "not clinical guidance" not in head or "not an assessment" not in head:
            missing.append(path.stem)
    assert not missing, (
        f"{len(missing)} trial record(s) missing the not-guidance framing: "
        f"{missing[:5]}"
    )


def test_research_articles_say_they_are_findings_not_guidance(corpus):
    files = corpus["research_literature"]
    if not files:
        pytest.skip("no research_literature documents")
    missing = [
        path.stem for path in files[:200]
        if "not clinical guidance" not in path.read_text(encoding="utf-8")[:1600].lower()
    ]
    assert not missing, missing[:5]


def test_tier_sizes_are_within_the_balance_cap(corpus):
    counts = Counter({tier: len(files) for tier, files in corpus.items() if files})
    total = sum(counts.values())
    if total < 100:
        pytest.skip("corpus too small for the balance cap to be meaningful")
    largest, size = counts.most_common(1)[0]
    assert 100 * size / total <= 35.0, (
        f"tier {largest} is {100 * size / total:.1f}% of the corpus: {dict(counts)}"
    )
