"""Tests for section-aware, size-bounded chunking."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.chunking import (
    Chunk,
    _split_oversized,
    chunk_document,
    count_tokens,
    split_into_sections,
)
from src.config import CONFIG
from src.ingestion import Document


def make_document(text: str, document_id: str = "patient_facing/test") -> Document:
    return Document(
        document_id=document_id,
        title="Test Document",
        source_tier="patient_facing",
        path="data/documents/patient_facing/test.md",
        content_hash="0" * 64,
        text=text,
    )


# --------------------------------------------------------------- section split
class TestSplitIntoSections:
    def test_splits_on_headings(self):
        text = "# Title\n\nIntro.\n\n## One\n\nBody one.\n\n## Two\n\nBody two.\n"
        paths = [path for path, _ in split_into_sections(text)]
        assert "One" in paths
        assert "Two" in paths

    def test_h1_is_not_part_of_the_section_path(self):
        """The H1 is the document title and is carried separately."""
        text = "# DRUG X\n\n## Contraindications\n\nDo not use.\n"
        paths = [path for path, _ in split_into_sections(text)]
        assert "Contraindications" in paths
        assert not any(path.startswith("DRUG X") for path in paths)

    def test_nested_heading_keeps_its_parent(self):
        text = (
            "# T\n\n## Dosage and Administration\n\nTake 10 mg.\n\n"
            "### Renal impairment\n\nHalve the dose.\n"
        )
        paths = [path for path, _ in split_into_sections(text)]
        assert "Dosage and Administration > Renal impairment" in paths

    def test_preamble_before_first_heading_is_kept(self):
        """Text before any heading must not be silently dropped."""
        text = "Loose preamble text.\n\n# Title\n\n## S\n\nBody.\n"
        sections = split_into_sections(text)
        assert any("Loose preamble" in body for _, body in sections)

    def test_section_boundary_is_never_crossed(self):
        """The core guarantee: contraindications never merge into dosage."""
        text = (
            "# DRUG\n\n## Contraindications\n\nDo not use in pregnancy.\n\n"
            "## Adverse Reactions\n\nNausea and headache.\n"
        )
        for _, body in split_into_sections(text):
            assert not ("Do not use in pregnancy" in body and "Nausea" in body)


# -------------------------------------------------------------- size splitting
class TestChunkSizing:
    def test_short_document_produces_one_chunk_per_section(self):
        text = "# T\n\n## Alpha\n\n" + "word " * 40 + "\n\n## Beta\n\n" + "word " * 40
        chunks = chunk_document(make_document(text), CONFIG)
        assert len(chunks) == 2
        assert {c.section for c in chunks} == {"Alpha", "Beta"}

    def test_long_section_splits_into_multiple_chunks(self):
        """A section far over the budget must be windowed, not emitted whole."""
        config = replace(CONFIG, chunk_size_tokens=100, chunk_overlap_tokens=20)
        paragraphs = "\n\n".join(
            " ".join(f"w{p}x{i}" for i in range(60)) for p in range(10)
        )
        text = f"# T\n\n## Big\n\n{paragraphs}\n"

        chunks = chunk_document(make_document(text), config)

        assert len(chunks) > 1, "a 600-token section must split"
        assert all(c.section == "Big" for c in chunks)

    def test_no_chunk_materially_exceeds_the_configured_size(self):
        config = replace(CONFIG, chunk_size_tokens=100, chunk_overlap_tokens=20)
        paragraphs = "\n\n".join(
            " ".join(f"w{p}x{i}" for i in range(50)) for p in range(12)
        )
        text = f"# T\n\n## Big\n\n{paragraphs}\n"

        for chunk in chunk_document(make_document(text), config):
            assert chunk.token_count <= config.chunk_size_tokens

    def test_consecutive_chunks_actually_overlap(self):
        """Overlap is what carries context across a window seam."""
        config = replace(CONFIG, chunk_size_tokens=60, chunk_overlap_tokens=25)
        # Each paragraph is a distinct token block so overlap is detectable.
        paragraphs = "\n\n".join(
            " ".join(f"p{p}t{i}" for i in range(20)) for p in range(8)
        )
        text = f"# T\n\n## Big\n\n{paragraphs}\n"

        chunks = chunk_document(make_document(text), config)
        assert len(chunks) >= 2

        overlapping_pairs = 0
        for first, second in zip(chunks, chunks[1:]):
            shared = set(first.text.split()) & set(second.text.split())
            # Ignore the title/section prefix tokens shared by every chunk.
            shared -= set("Test Document - Big".split())
            if shared:
                overlapping_pairs += 1
        assert overlapping_pairs > 0, "no consecutive chunks shared any content"

    def test_windowing_terminates_on_a_single_oversized_paragraph(self):
        """Regression guard: the packing loop must always advance."""
        config = replace(CONFIG, chunk_size_tokens=20, chunk_overlap_tokens=15)
        text = "# T\n\n## Big\n\n" + " ".join(f"t{i}" for i in range(500)) + "\n"
        chunks = chunk_document(make_document(text), config)
        assert len(chunks) > 1


# ------------------------------------------------------------------- metadata
class TestChunkMetadata:
    def test_every_chunk_carries_citation_metadata(self):
        text = "# T\n\n## Alpha\n\n" + "word " * 40
        for chunk in chunk_document(make_document(text), CONFIG):
            assert chunk.document_id == "patient_facing/test"
            assert chunk.source_tier == "patient_facing"
            assert chunk.title == "Test Document"
            assert chunk.doc_path.endswith("test.md")
            assert chunk.section

    def test_chunk_ids_are_unique_within_a_document(self):
        text = "# T\n\n" + "\n\n".join(
            f"## S{i}\n\n" + "word " * 40 for i in range(6)
        )
        chunks = chunk_document(make_document(text), CONFIG)
        assert len({c.chunk_id for c in chunks}) == len(chunks)

    def test_prefix_is_index_side_only(self):
        """Contextual prefixing: identity in the index, bare body in the prompt.

        `indexed_text` carries the document and section identity so both
        retrievers can match on it even when the body never names the drug;
        `text` stays clean so the LLM's context is not padded with a repeated
        header on every block.
        """
        text = "# T\n\n## Contraindications\n\n" + "word " * 40
        chunk = chunk_document(make_document(text), CONFIG)[0]
        assert chunk.indexed_text.startswith("Test Document. Contraindications.")
        assert not chunk.text.startswith("Test Document")
        assert chunk.for_indexing() == chunk.indexed_text

    def test_for_indexing_falls_back_for_legacy_chunks(self):
        """An index built before indexed_text existed must still load."""
        chunk = chunk_document(make_document("# T\n\n## S\n\n" + "word " * 40), CONFIG)[0]
        legacy = Chunk.from_dict({**chunk.to_dict(), "indexed_text": ""})
        assert legacy.for_indexing() == legacy.text

    def test_roundtrip_through_dict(self):
        text = "# T\n\n## Alpha\n\n" + "word " * 40
        chunk = chunk_document(make_document(text), CONFIG)[0]
        assert Chunk.from_dict(chunk.to_dict()) == chunk

    def test_empty_document_produces_no_chunks(self):
        assert chunk_document(make_document(""), CONFIG) == []


def test_count_tokens_matches_whitespace_words():
    assert count_tokens("one two three") == 3
    assert count_tokens("") == 0


ARCHIVED_V1 = CONFIG.documents_dir / "archived" / "general_medical_v1"


@pytest.mark.parametrize(
    "corpus, path",
    [
        # The live oncology corpus.
        (None, "patient_facing/colon_cancer"),
        (None, "clinical_reference/breast_cancer"),
        # The archived general-medical v1 corpus. Tested from the archive rather
        # than skipped: a test that silently stops running when its fixture moves
        # is coverage lost without anyone noticing.
        (ARCHIVED_V1, "patient_facing/asthma"),
        (ARCHIVED_V1, "clinical_reference/metformin_hydrochloride"),
    ],
)
def test_real_documents_chunk_into_multiple_sections(corpus, path):
    """Guard against a regression that collapses a real document to one chunk."""
    from dataclasses import replace

    from src.ingestion import load_documents

    config = CONFIG if corpus is None else replace(CONFIG, documents_dir=corpus)
    documents = {d.document_id: d for d in load_documents(config)}
    assert path in documents, f"{path} missing from {config.documents_dir}"

    chunks = chunk_document(documents[path], config)
    assert len(chunks) > 3
    assert len({c.section for c in chunks}) > 2


class TestSmallSectionMerge:
    """A small section merges forward only into its OWN child section."""

    def _doc(self, text):
        from src.ingestion import Document
        return Document(document_id="t/d", title="T", source_tier="clinical_reference",
                        path="t/d.md", content_hash="h", text=text)

    def test_small_section_never_labels_a_sibling(self):
        """Once: a 17-word first-line leftover labelled the whole second-line section."""
        text = ("# T\n\n## First-Line\n\nOptions for newly diagnosed disease.\n\n"
                "## Second-Line\n\n" + "Docetaxel is listed for progressive disease. " * 10)
        chunks = chunk_document(self._doc(text), CONFIG)
        second = [c for c in chunks if "Docetaxel" in c.text]
        assert second and all(c.section == "Second-Line" for c in second)

    def test_small_parent_intro_still_merges_into_its_child(self):
        text = ("# T\n\n## Dosage\n\nShort intro.\n\n### Adults\n\n"
                + "The usual adult dose is described here in detail. " * 10)
        chunks = chunk_document(self._doc(text), CONFIG)
        assert any("Short intro." in c.text and "usual adult dose" in c.text for c in chunks)


# ------------------------------------------------- the table-flattening fix
class TestOversizedBlocksKeepTheirLines:
    """A table or list over the chunk budget must not become one line.

    THE DEFECT THIS PROTECTS AGAINST. A markdown table is a single
    paragraph - no blank lines inside it - so an oversized one reached
    `hard_split`, which did `text.split()` and rejoined with spaces. Every
    newline became a space, so

        | Response Category | Definition |
        | --- | --- |
        | CRMRD- | If studied pretreatment, CR with negativity ... |

    arrived as one line with no row boundaries. 353 chunks in the index
    differed from their source document by exactly that.

    It matters because a reader, or a model, given
    "| 50 mg | daily | | 100 mg | weekly |" has to infer where one row
    ends, and pairing the wrong dose with the wrong schedule is a dosing
    error. The data-fidelity invariants name this transform specifically.
    """

    def _table(self, rows: int = 8, words: int = 18) -> str:
        body = " ".join(["word"] * words)
        header = ["| Response Category | Definition |", "| --- | --- |"]
        cells = [f"| Row{i} | {body} |" for i in range(1, rows + 1)]
        return "\n".join(header + cells)

    def test_a_table_over_budget_keeps_its_rows_on_separate_lines(self):
        pieces = _split_oversized(self._table(), chunk_size=60, overlap=10)
        assert pieces
        multi_row = [p for p in pieces if p.count("|") > 3]
        assert multi_row, "the fixture should produce at least one multi-row piece"
        for piece in multi_row:
            rows = [line for line in piece.splitlines() if line.strip()]
            assert len(rows) > 1, (
                f"rows were flattened onto one line: {piece[:120]!r}"
            )

    def test_no_piece_joins_two_rows_with_a_space(self):
        """"| a | b | | c | d |" - that "| |" was a newline."""
        pieces = _split_oversized(self._table(), chunk_size=60, overlap=10)
        for piece in pieces:
            for line in piece.splitlines():
                assert " | | " not in line, (
                    f"two rows on one line: {line[:120]!r}"
                )

    def test_every_piece_respects_the_budget_or_is_a_single_line(self):
        chunk_size = 60
        for piece in _split_oversized(self._table(), chunk_size, overlap=10):
            if count_tokens(piece) > chunk_size:
                assert len(piece.splitlines()) == 1, (
                    "only a single oversized line may exceed the budget"
                )

    def test_a_single_oversized_line_is_still_split_by_word(self):
        """The case hard_split was written for must still work: a 300-word
        block with no sentence punctuation and no line breaks."""
        line = " ".join(["word"] * 300)
        pieces = _split_oversized(line, chunk_size=50, overlap=5)
        assert len(pieces) > 1
        assert all(count_tokens(p) <= 50 for p in pieces)

    def test_a_bullet_list_over_budget_keeps_its_items(self):
        body = " ".join(["word"] * 14)
        items = [f"- Item {i}: {body}" for i in range(1, 10)]
        listing = "\n".join(items)
        pieces = _split_oversized(listing, chunk_size=60, overlap=10)
        for piece in pieces:
            kept = [l for l in piece.splitlines() if l.startswith("- ")]
            assert kept, f"list items lost their line breaks: {piece[:100]!r}"

