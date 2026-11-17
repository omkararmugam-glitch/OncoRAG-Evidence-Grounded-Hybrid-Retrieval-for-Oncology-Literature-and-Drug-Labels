"""Tests for the canonical section vocabularies and inline clause promotion.

The load-bearing property here is ADDITIVITY: the legal families must not be
able to change how a medical document chunks. Several of these tests exist only
to hold that line.
"""

from __future__ import annotations

import pytest

from src.chunking import chunk_document
from src.ingestion import Document
from src.section_patterns import (
    GENERIC_ROLE,
    PROVENANCE_HEADER_TIERS,
    TIER_FAMILIES,
    classify_section,
    normalize_heading,
    promote_inline_sections,
    strip_provenance_header,
)


def make_document(text: str, tier: str) -> Document:
    return Document(
        document_id=f"{tier}/test",
        title="Test Document",
        source_tier=tier,
        path=f"data/documents/{tier}/test.md",
        content_hash="0" * 64,
        text=text,
    )


class TestNormalizeHeading:
    @pytest.mark.parametrize(
        "heading,expected",
        [
            ("Dosage and Administration", "dosage and administration"),
            ("8. Governing Law", "governing law"),
            ("(a) Definitions.", "definitions"),
            ("ARTICLE V - Indemnification", "indemnification"),
            ("Analysis (Part II)", "analysis"),
            ("Section 1692e - False or misleading representations",
             "false or misleading representations"),
        ],
    )
    def test_strips_decoration(self, heading, expected):
        assert normalize_heading(heading) == expected

    def test_uses_the_last_element_of_a_heading_path(self):
        assert normalize_heading("Dosage > Renal impairment") == "renal impairment"


class TestClassifySection:
    def test_medical_headings_resolve_in_medical_tiers(self):
        assert classify_section("Contraindications", "clinical_reference").label == (
            "medical:contraindications"
        )
        assert classify_section("Symptoms", "patient_facing").label == "medical:symptoms"

    def test_case_law_headings_resolve_in_the_case_law_tier(self):
        for heading, role in [
            ("Facts and Procedural History", "case_law:facts"),
            ("Issue Presented", "case_law:issue"),
            ("Holding", "case_law:holding"),
            ("Analysis", "case_law:analysis"),
            ("Disposition", "case_law:disposition"),
        ]:
            assert classify_section(heading, "legal_case_law").label == role

    def test_contract_headings_resolve_in_the_reference_tier(self):
        assert classify_section("12. Termination", "legal_reference").label == (
            "contract:termination"
        )
        assert classify_section("Governing Law", "legal_reference").label == (
            "contract:governing_law"
        )

    def test_sub_headings_inherit_their_parents_role(self):
        """The most specific chunks must not be the only unlabelled ones."""
        assert classify_section(
            "Dosage and Administration > Renal impairment", "clinical_reference"
        ).label == "medical:dosage"

    def test_unknown_heading_is_generic_not_a_guess(self):
        assert classify_section("History", "wikipedia_general") is GENERIC_ROLE
        assert classify_section("", "clinical_reference") is GENERIC_ROLE

    def test_a_tier_only_matches_its_own_families(self):
        """A legal heading in a medical tier must not resolve.

        Tier scoping is what stops "Warranties" in a drug label - if one ever
        appeared - from being labelled a contract clause.
        """
        assert classify_section("Indemnification", "clinical_reference") is GENERIC_ROLE
        assert classify_section("Contraindications", "legal_case_law") is GENERIC_ROLE

    def test_prefix_match_not_substring_match(self):
        """A heading that merely contains a keyword must not classify."""
        assert classify_section(
            "Notes on the dosage debate in the literature", "clinical_reference"
        ) is GENERIC_ROLE

    def test_unknown_tier_falls_back_to_every_family(self):
        assert classify_section("Holding", "some_new_folder").label == "case_law:holding"


class TestPromoteInlineSections:
    CONTRACT_TEXT = (
        "1. DEFINITIONS. As used in this Agreement:\n"
        "\n"
        "2. The parties agree as follows.\n"
        "\n"
        "SECTION 8. Governing Law\n"
        "\n"
        "This Agreement is governed by Delaware law.\n"
    )

    def test_promotes_recognised_clause_labels(self):
        out = promote_inline_sections(self.CONTRACT_TEXT, "legal_reference")
        assert "## 1. Definitions" in out
        assert "## 8. Governing Law" in out

    def test_leaves_unrecognised_numbered_prose_alone(self):
        """Numbering is not a heading; the label must classify as well."""
        out = promote_inline_sections(self.CONTRACT_TEXT, "legal_reference")
        assert "2. The parties agree as follows." in out
        assert "## 2." not in out

    def test_no_words_are_lost_or_duplicated(self):
        """Promotion moves a label into a heading; it must not rewrite the text.

        Two allowances, both deliberate: an ALL-CAPS label is title-cased on its
        way into the heading, and the structural keyword "SECTION"/"ARTICLE" is
        absorbed into the "## 8." prefix. Everything else must survive exactly
        once - a clause label that got copied rather than moved would be indexed
        twice and could be cited twice.
        """
        structural = {"section", "article"}

        def bag(text: str) -> list[str]:
            return sorted(
                word
                for word in (w.strip(".:;,").lower() for w in text.split())
                if word and word != "##" and word not in structural
            )

        out = promote_inline_sections(self.CONTRACT_TEXT, "legal_reference")
        assert bag(out) == bag(self.CONTRACT_TEXT)

    def test_medical_tiers_are_untouched(self):
        """The additivity guarantee, at the level of the transformation."""
        for tier in ("clinical_reference", "patient_facing", "wikipedia_general"):
            assert promote_inline_sections(self.CONTRACT_TEXT, tier) == self.CONTRACT_TEXT

    def test_existing_markdown_headings_are_untouched(self):
        text = "## 5. Termination\n\nBody.\n"
        assert promote_inline_sections(text, "legal_reference") == text

    def test_only_contract_family_tiers_are_eligible(self):
        assert "contract" not in TIER_FAMILIES["legal_case_law"]
        assert promote_inline_sections(
            self.CONTRACT_TEXT, "legal_case_law"
        ) == self.CONTRACT_TEXT


class TestStripProvenanceHeader:
    DOCUMENT = (
        "# Altria Group, Inc. v. Good\n"
        "\n"
        "> Source: https://www.courtlistener.com/opinion/145925/altria/\n"
        "> Real U.S. court opinion, public domain.\n"
        "> Court: Supreme Court of the United States\n"
        "> Reference material. This is not legal advice.\n"
        "\n"
        "## Facts and Procedural History\n"
        "\n"
        "Respondents smoked light cigarettes.\n"
        "\n"
        "## Analysis\n"
        "\n"
        "The Court reasoned as follows:\n"
        "\n"
        "> The Act pre-empts any requirement based on smoking and health.\n"
        "\n"
        "That quotation is part of the opinion.\n"
    )

    def test_removes_the_leading_provenance_stanza(self):
        out = strip_provenance_header(self.DOCUMENT, "legal_case_law")
        assert "> Source:" not in out
        assert "> Court:" not in out

    def test_keeps_the_h1_title(self):
        out = strip_provenance_header(self.DOCUMENT, "legal_case_law")
        assert out.startswith("# Altria Group, Inc. v. Good")

    def test_keeps_a_blockquote_used_as_a_real_quotation(self):
        """Only the CONTIGUOUS stanza at the top goes; opinions quote statutes."""
        out = strip_provenance_header(self.DOCUMENT, "legal_case_law")
        assert "> The Act pre-empts any requirement based on smoking and health." in out

    def test_keeps_every_section_of_content(self):
        out = strip_provenance_header(self.DOCUMENT, "legal_case_law")
        assert "## Facts and Procedural History" in out
        assert "## Analysis" in out
        assert "Respondents smoked light cigarettes." in out

    def test_every_tier_now_drops_the_provenance_stanza(self):
        """Task 46: the stanza is metadata, never indexed text, for every tier."""
        for tier in ("clinical_reference", "patient_facing", "wikipedia_general", "clinical_trials", "research_literature"):
            assert tier in PROVENANCE_HEADER_TIERS
            out = strip_provenance_header(self.DOCUMENT, tier)
            assert "Source:" not in out.split("##")[0] and "## Analysis" in out


class TestChunkingIsAdditive:
    """A drug label must chunk exactly as it did before the legal families."""

    # Every section body is comfortably longer than MIN_CHUNK_TOKENS, so the
    # chunker's small-section merge does not fold them together and hide what
    # these tests are actually asserting.
    LABEL = (
        "# DRUG X\n\n"
        "## Indications and Usage\n\n"
        "Drug X is indicated for the treatment of condition Y in adults and in "
        "paediatric patients over twelve years of age who have not responded to "
        "first-line therapy, including patients with moderate disease activity.\n\n"
        "## Contraindications\n\n"
        "1. Termination. Do not use in patients with a history of "
        "hypersensitivity to drug X or to any component of the formulation, and "
        "do not use in patients with severe hepatic impairment of any cause.\n\n"
        "## Dosage and Administration\n\n"
        "The usual adult dose is 500 mg every 12 hours taken with food, "
        "increased to 750 mg every 12 hours after two weeks if the response is "
        "inadequate and the drug has been tolerated without adverse effect.\n"
    )

    def test_a_clause_shaped_line_in_a_drug_label_is_not_promoted(self):
        """The regression this guards is subtle and would be silent.

        "1. Termination." inside a Contraindications section is ordinary label
        prose. If clause promotion ran on medical tiers it would become a
        heading, splitting one section into two and changing every downstream
        chunk id.
        """
        chunks = chunk_document(make_document(self.LABEL, "clinical_reference"))
        sections = [c.section for c in chunks]
        assert sections == [
            "Indications and Usage",
            "Contraindications",
            "Dosage and Administration",
        ]
        assert "Termination" not in " ".join(sections)

    def test_section_role_is_recorded_on_every_chunk(self):
        chunks = chunk_document(make_document(self.LABEL, "clinical_reference"))
        roles = {c.section: c.section_role for c in chunks}
        assert roles["Indications and Usage"] == "medical:indications"
        assert roles["Contraindications"] == "medical:contraindications"
        assert roles["Dosage and Administration"] == "medical:dosage"

    def test_section_role_defaults_for_an_index_built_before_the_field(self):
        from src.chunking import Chunk

        payload = {
            "chunk_id": "t/0", "document_id": "t", "source_tier": "patient_facing",
            "title": "T", "section": "S", "text": "body", "doc_path": "p",
            "token_count": 1,
        }
        assert Chunk.from_dict(payload).section_role == "generic"

    def test_promotion_is_the_identity_on_the_real_medical_corpus(self):
        """The additivity guarantee, checked against the actual documents.

        The synthetic cases above prove the rule; this proves it holds for the
        text that is really in the index. Byte identity of the promoted text is
        the strongest available statement that chunk boundaries - and therefore
        every chunk id, embedding and BM25 posting in the medical tiers - are
        exactly what they were before the legal families existed.
        """
        from pathlib import Path

        from src.config import CONFIG

        documents_dir = Path(CONFIG.documents_dir)
        medical = ("clinical_reference", "patient_facing", "wikipedia_general")
        paths = [
            path
            for tier in medical
            for path in sorted((documents_dir / tier).glob("*.md"))
        ]
        if not paths:
            pytest.skip("no corpus checked out")

        for path in paths:
            tier = path.parent.name
            text = path.read_text(encoding="utf-8")
            assert promote_inline_sections(text, tier) == text, path.name
            stripped = strip_provenance_header(text, tier)
            # only leading '> ' stanza lines may differ: every other line is kept as it was
            removed = [l for l in text.splitlines() if l.strip() and l not in set(stripped.splitlines())]
            assert all(l.lstrip().startswith(">") for l in removed), path.name

    def test_no_legal_chunk_is_a_provenance_header(self):
        """The header block must not be retrievable as though it were content."""
        from src.chunking import chunk_documents
        from src.ingestion import load_documents

        from dataclasses import replace

        from src.config import CONFIG

        # The legal tiers are archived since the corpus narrowed to oncology;
        # they are tested where they live rather than skipped.
        legal_dir = CONFIG.documents_dir / "archived" / "legal_v1"
        chunks = chunk_documents(load_documents(replace(CONFIG, documents_dir=legal_dir)))
        legal = [c for c in chunks if c.source_tier.startswith("legal_")]
        assert legal, f"no legal documents under {legal_dir}"
        assert not [c for c in legal if c.text.lstrip().startswith("> Source:")]
        assert not [c for c in legal if c.section == "Introduction"]
