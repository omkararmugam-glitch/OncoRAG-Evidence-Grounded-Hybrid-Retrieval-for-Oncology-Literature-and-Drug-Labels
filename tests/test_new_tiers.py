"""
Tests for the two tiers added at the 4,000-document scale-up.

The most important test in this file is the LAST one, and it is not about the
new tiers at all: `test_existing_tiers_chunk_identically` re-derives the
chunking output of the three original tiers and compares it byte for byte
against the baseline captured before the scale-up. The section families added
for research articles and trial records are only safe if they are additive,
and "additive" is a claim about the OLD documents, not the new ones. The same
check was run when the legal tiers were added.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.chunking import chunk_documents
from src.config import CONFIG
from src.ingestion import load_documents
from src.section_patterns import (
    FAMILIES,
    GENERIC_ROLE,
    RESEARCH_SECTIONS,
    TIER_FAMILIES,
    TRIAL_RECORD_SECTIONS,
    classify_section,
)

# TWO BASELINES, and the comparison point is the SECOND one.
#
# v1 was captured before the 4,000-document scale-up and is what the
# pre-scale retrieval numbers are quoted against; rewriting it would falsify
# that record, so it is kept untouched.
#
# The data-fidelity audit then changed the original tiers' documents on
# purpose - seven cleaner defects fixed, and `hard_split` no longer flattens
# an oversized table onto one line - so 451 chunk fields differ from v1, 159
# of them in tables or lists. Those differences were investigated and
# accepted; comparing against v1 forever would fail every run for reasons
# already settled.
#
# So the additivity guarantee - that a future section family leaves the
# original tiers' chunking byte-identical - continues from v2.
PRE_AUDIT_BASELINE = (
    Path(__file__).resolve().parent.parent
    / "evaluation" / "baseline_small" / "chunk_metadata_v1_small.json"
)
BASELINE = (
    Path(__file__).resolve().parent.parent
    / "evaluation" / "baseline_small" / "chunk_metadata_v3_post_reindex.json"
)
ORIGINAL_TIERS = ("clinical_reference", "patient_facing", "wikipedia_general")


# --------------------------------------------------------------------------
# The new families classify what they are supposed to
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "heading,expected",
    [
        ("Abstract", "research:abstract"),
        ("Introduction", "research:introduction"),
        ("Background", "research:introduction"),
        ("Results", "research:results"),
        ("Discussion", "research:discussion"),
        ("Conclusions", "research:conclusions"),
        ("Materials and Methods", "research:methods"),
        ("Limitations", "research:limitations"),
    ],
)
def test_research_headings_classify(heading, expected):
    assert classify_section(heading, "research_literature").label == expected


@pytest.mark.parametrize(
    "heading,expected",
    [
        ("Eligibility Criteria", "trial_record:eligibility"),
        ("Inclusion Criteria", "trial_record:eligibility"),
        ("Exclusion Criteria", "trial_record:eligibility"),
        ("Interventions", "trial_record:interventions"),
        ("Outcome Measures", "trial_record:outcomes"),
        ("Study Status and Design", "trial_record:trial_status"),
        ("Conditions", "trial_record:conditions"),
        ("Study Summary", "trial_record:trial_summary"),
    ],
)
def test_trial_headings_classify(heading, expected):
    assert classify_section(heading, "clinical_trials").label == expected


def test_numbered_research_headings_classify():
    """A publisher's own numbering must not defeat the match."""
    assert classify_section("1. Introduction", "research_literature").label == (
        "research:introduction"
    )
    assert classify_section("4. Discussion", "research_literature").label == (
        "research:discussion"
    )


def test_new_tiers_still_see_medical_headings():
    """Both new tiers list `medical` as a fallback family."""
    assert classify_section("Adverse Reactions", "research_literature").label == (
        "medical:adverse_reactions"
    )
    assert classify_section("Treatment", "clinical_trials").label == (
        "medical:management"
    )


def test_new_families_are_registered():
    assert FAMILIES["research"] is RESEARCH_SECTIONS
    assert FAMILIES["trial_record"] is TRIAL_RECORD_SECTIONS
    assert TIER_FAMILIES["research_literature"][0] == "research"
    assert TIER_FAMILIES["clinical_trials"][0] == "trial_record"


# --------------------------------------------------------------------------
# The new families must NOT reach the existing tiers
# --------------------------------------------------------------------------
@pytest.mark.parametrize("tier", ORIGINAL_TIERS)
def test_existing_tiers_do_not_use_new_families(tier):
    assert "research" not in TIER_FAMILIES[tier]
    assert "trial_record" not in TIER_FAMILIES[tier]


def test_research_only_heading_is_generic_in_a_medical_tier():
    """"Eligibility Criteria" has no medical role, and must stay generic in a
    medical tier even though a new family now defines it."""
    assert classify_section("Eligibility Criteria", "clinical_reference") is GENERIC_ROLE
    assert classify_section("Outcome Measures", "patient_facing") is GENERIC_ROLE


# --------------------------------------------------------------------------
# THE REGRESSION GUARD: the original corpus must chunk byte-identically
# --------------------------------------------------------------------------
def _baseline_chunks() -> list[dict]:
    payload = json.loads(BASELINE.read_text(encoding="utf-8"))
    return [c for c in payload["chunks"] if c["source_tier"] in ORIGINAL_TIERS]


@pytest.mark.skipif(not BASELINE.exists(), reason="pre-scale baseline not present")
def test_existing_tiers_chunk_identically():
    """Re-chunk the 24 original documents and compare to the v2 baseline.

    The baseline is `chunk_metadata_v3_post_reindex.json` (v2 post-audit is kept), captured after the v1.2.1 provenance-stanza re-index and the
    data-fidelity audit; see the note on BASELINE above for why it is not v1.
    Re-capture it with `python scripts/capture_chunk_baseline.py` ONLY when a
    change to the original tiers' chunking has been investigated and accepted,
    and say in the commit what changed and why.

    Compared per chunk: id, document, tier, title, section heading path, body
    text, token count and the contextually-prefixed indexed text. If any of
    those moved, every pre-scale retrieval number stops being comparable to a
    post-scale one, and the Part 4 regression table becomes meaningless.

    section_role is compared too - deliberately. It is the field the new
    families could plausibly change, so excluding it would be excluding the
    thing being tested.
    """
    baseline = _baseline_chunks()
    assert baseline, "baseline file contained no chunks from the original tiers"
    by_id = {c["chunk_id"]: c for c in baseline}

    documents = [
        d for d in load_documents(CONFIG)
        if d.source_tier in ORIGINAL_TIERS and d.document_id in {
            c["document_id"] for c in baseline
        }
    ]
    assert documents, "none of the baseline documents are on disk any more"

    rebuilt = chunk_documents(documents, CONFIG)
    rebuilt_by_id = {c.chunk_id: c for c in rebuilt}

    missing = sorted(set(by_id) - set(rebuilt_by_id))
    assert not missing, f"{len(missing)} baseline chunk(s) no longer produced: {missing[:5]}"

    differences: list[str] = []
    for chunk_id, old in by_id.items():
        new = rebuilt_by_id[chunk_id]
        for field in ("document_id", "source_tier", "title", "section",
                      "text", "token_count", "indexed_text", "section_role"):
            if field not in old:
                continue
            if getattr(new, field) != old[field]:
                differences.append(f"{chunk_id}.{field}")
    assert not differences, (
        f"{len(differences)} field(s) changed vs the pre-scale baseline: "
        f"{differences[:8]}"
    )


@pytest.mark.skipif(not BASELINE.exists(), reason="pre-scale baseline not present")
def test_baseline_covers_every_original_document():
    """Guard against the previous test passing because the corpus shrank."""
    baseline = _baseline_chunks()
    baseline_documents = {c["document_id"] for c in baseline}
    assert len(baseline_documents) == 24, (
        f"expected the 24 pre-scale documents, found {len(baseline_documents)}"
    )
    on_disk = {
        d.document_id for d in load_documents(CONFIG) if d.source_tier in ORIGINAL_TIERS
    }
    assert baseline_documents <= on_disk, (
        "pre-scale documents missing from the corpus: "
        f"{sorted(baseline_documents - on_disk)}"
    )
