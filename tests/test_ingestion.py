"""Tests for ingestion: content-hash dedup, robustness, and the manifest."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.config import CONFIG
from src.ingestion import (
    IngestionError,
    compute_content_hash,
    diff_against_manifest,
    load_documents,
)

DOC_A = "# Alpha\n\n## Overview\n\nAlpha body text about a condition.\n"
DOC_B = "# Beta\n\n## Overview\n\nBeta body text about another condition.\n"


@pytest.fixture
def kb(tmp_path):
    """A temporary knowledge base with the same two-tier layout."""
    (tmp_path / "data" / "documents" / "patient_facing").mkdir(parents=True)
    (tmp_path / "data" / "documents" / "clinical_reference").mkdir(parents=True)
    (tmp_path / "data" / "indexes").mkdir(parents=True)
    return tmp_path


def config_for(root):
    return replace(
        CONFIG,
        project_root=root,
        documents_dir=root / "data" / "documents",
        index_dir=root / "data" / "indexes",
    )


def write(kb, tier, name, text):
    path = kb / "data" / "documents" / tier / f"{name}.md"
    path.write_text(text, encoding="utf-8")
    return path


# ------------------------------------------------------------------- hashing
class TestContentHash:
    def test_identical_text_hashes_identically(self):
        assert compute_content_hash(DOC_A) == compute_content_hash(DOC_A)

    def test_different_text_hashes_differently(self):
        assert compute_content_hash(DOC_A) != compute_content_hash(DOC_B)

    def test_line_endings_are_normalized(self):
        """A CRLF checkout must not look like an edited file."""
        assert compute_content_hash("a\nb\n") == compute_content_hash("a\r\nb\r\n")

    def test_surrounding_whitespace_is_ignored(self):
        assert compute_content_hash("  body  ") == compute_content_hash("body")


# ------------------------------------------------------------- dedup on load
class TestDeduplication:
    def test_two_files_with_identical_content_are_deduped(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        write(kb, "patient_facing", "alpha_copy", DOC_A)   # same bytes, new name
        write(kb, "patient_facing", "beta", DOC_B)

        documents = load_documents(config_for(kb))

        assert len(documents) == 2, "byte-identical copy should be skipped"
        hashes = [d.content_hash for d in documents]
        assert len(set(hashes)) == len(hashes)

    def test_dedup_is_by_content_not_filename(self, kb):
        """Same name in different tiers, different content => both kept."""
        write(kb, "patient_facing", "shared", DOC_A)
        write(kb, "clinical_reference", "shared", DOC_B)

        documents = load_documents(config_for(kb))

        assert len(documents) == 2
        assert {d.document_id for d in documents} == {
            "patient_facing/shared",
            "clinical_reference/shared",
        }

    def test_repeated_ingestion_is_stable(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        write(kb, "clinical_reference", "beta", DOC_B)
        config = config_for(kb)

        first = load_documents(config)
        second = load_documents(config)

        assert [d.document_id for d in first] == [d.document_id for d in second]
        assert [d.content_hash for d in first] == [d.content_hash for d in second]
        assert len({d.document_id for d in second}) == len(second)

    def test_editing_a_file_changes_its_hash(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        config = config_for(kb)
        before = load_documents(config)[0].content_hash

        write(kb, "patient_facing", "alpha", DOC_A + "\n## Extra\n\nNew section.\n")
        after = load_documents(config)[0].content_hash

        assert before != after, "an edited file must be detected as changed"


# ----------------------------------------------------------------- manifest
class TestManifestDiff:
    def _docs(self, kb):
        return load_documents(config_for(kb))

    def test_first_build_reports_everything_as_new(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        diff = diff_against_manifest(self._docs(kb), previous={})
        assert diff["new"] == ["patient_facing/alpha"]
        assert diff["changed"] == [] and diff["unchanged"] == []

    def test_unchanged_file_is_reported_unchanged(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        documents = self._docs(kb)
        previous = {d.document_id: d.content_hash for d in documents}

        diff = diff_against_manifest(documents, previous)
        assert diff["unchanged"] == ["patient_facing/alpha"]
        assert diff["new"] == [] and diff["changed"] == []

    def test_edited_file_is_reported_changed(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        previous = {d.document_id: d.content_hash for d in self._docs(kb)}

        write(kb, "patient_facing", "alpha", DOC_A + "\nEdited.\n")
        diff = diff_against_manifest(self._docs(kb), previous)

        assert diff["changed"] == ["patient_facing/alpha"]

    def test_deleted_file_is_reported_removed(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        write(kb, "patient_facing", "beta", DOC_B)
        previous = {d.document_id: d.content_hash for d in self._docs(kb)}

        (kb / "data" / "documents" / "patient_facing" / "beta.md").unlink()
        diff = diff_against_manifest(self._docs(kb), previous)

        assert diff["removed"] == ["patient_facing/beta"]


# --------------------------------------------------------------- robustness
class TestRobustness:
    def test_empty_file_is_skipped_not_fatal(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        write(kb, "patient_facing", "empty", "   \n\n")

        documents = load_documents(config_for(kb))
        assert [d.document_id for d in documents] == ["patient_facing/alpha"]

    def test_undecodable_file_is_skipped_not_fatal(self, kb):
        """One bad file must not take down the whole ingestion run."""
        write(kb, "patient_facing", "alpha", DOC_A)
        bad = kb / "data" / "documents" / "patient_facing" / "bad.md"
        bad.write_bytes(b"\xff\xfe\x00 invalid utf-8 \xc3\x28")

        documents = load_documents(config_for(kb))
        assert [d.document_id for d in documents] == ["patient_facing/alpha"]

    def test_no_readable_documents_raises_a_clear_error(self, kb):
        write(kb, "patient_facing", "empty", "")
        with pytest.raises(IngestionError, match="No readable markdown documents"):
            load_documents(config_for(kb))

    def test_missing_documents_directory_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_documents(config_for(tmp_path))

    def test_non_markdown_files_are_ignored(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        (kb / "data" / "documents" / "patient_facing" / "notes.txt").write_text("x")

        documents = load_documents(config_for(kb))
        assert len(documents) == 1


# ---------------------------------------------------------------- metadata
class TestDocumentMetadata:
    def test_title_comes_from_the_h1(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        assert load_documents(config_for(kb))[0].title == "Alpha"

    def test_title_falls_back_to_the_filename(self, kb):
        write(kb, "patient_facing", "type_2_diabetes", "No heading here, just text.\n")
        assert load_documents(config_for(kb))[0].title == "Type 2 Diabetes"

    def test_tier_comes_from_the_folder_name(self, kb):
        write(kb, "clinical_reference", "alpha", DOC_A)
        assert load_documents(config_for(kb))[0].source_tier == "clinical_reference"

    def test_paths_use_forward_slashes(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        assert "\\" not in load_documents(config_for(kb))[0].path


# ------------------------------------------------------------------ archive
class TestArchive:
    """Retired corpora live in documents/archived/ and must never be ingested
    by default - but must stay buildable on purpose."""

    def _archive(self, kb, corpus: str, tier: str, name: str, text: str):
        folder = kb / "data" / "documents" / "archived" / corpus / tier
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.md").write_text(text, encoding="utf-8")

    def test_archived_documents_are_not_ingested(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        self._archive(kb, "legal_v1", "legal_case_law", "beta", DOC_B)
        docs = load_documents(config_for(kb))
        assert [d.document_id for d in docs] == ["patient_facing/alpha"]

    def test_a_file_dropped_directly_into_archived_is_still_excluded(self, kb):
        """Excluded by name, not by the tier glob happening not to recurse."""
        write(kb, "patient_facing", "alpha", DOC_A)
        archive = kb / "data" / "documents" / "archived"
        archive.mkdir(parents=True)
        (archive / "stray.md").write_text(DOC_B, encoding="utf-8")
        docs = load_documents(config_for(kb))
        assert all(not d.document_id.startswith("archived/") for d in docs)

    def test_extra_document_dirs_bring_an_archived_set_back_on_purpose(self, kb):
        write(kb, "patient_facing", "alpha", DOC_A)
        self._archive(kb, "legal_v1", "legal_case_law", "beta", DOC_B)
        config = replace(
            config_for(kb),
            extra_document_dirs=(kb / "data" / "documents" / "archived" / "legal_v1",),
        )
        ids = sorted(d.document_id for d in load_documents(config))
        assert ids == ["legal_case_law/beta", "patient_facing/alpha"]
