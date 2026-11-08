"""
Tests for the shared fetch machinery: licence filtering, English detection,
retraction detection, content-hash dedup, resume behaviour and the quota split.

These are the checks that decide what enters the corpus. A bug here does not
crash anything - it quietly admits a non-English abstract, a CC BY-NC article
whose licence forbids redistribution, or 300 copies of the same trial record,
and the corpus is then wrong in a way no retrieval metric would reveal.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.corpus_fetch import (
    CorpusWriter,
    QualityReport,
    REUSE_PERMITTING_LICENSES,
    balanced_quota,
    is_retracted,
    license_is_reuse_permitting,
    looks_english,
    provenance_header,
    slugify,
    truncate_words,
)

ENGLISH = (
    "The patients in this study were treated with chemotherapy and the results "
    "were not significant for the primary endpoint, which was overall survival "
    "in patients with metastatic disease. These findings have been reported "
    "from a cohort that was followed for five years. "
) * 3


# --------------------------------------------------------------------------
# Licence filter
# --------------------------------------------------------------------------
@pytest.mark.parametrize("value", [
    "cc by", "CC BY", "cc by 4.0", "CC BY 3.0", "cc-by", "cc0", "CC0",
    "public domain", "pd",
])
def test_permitted_licences_pass(value):
    assert license_is_reuse_permitting(value)


@pytest.mark.parametrize("value", [
    "cc by-nc", "CC BY-NC-ND", "cc by nc", "cc by-nd", "cc by-sa",
    "CC BY-NC-SA 4.0", "", "   ", "unspecified", "all rights reserved",
    "copyright 2024", "subscription", None,
])
def test_restricted_or_unknown_licences_fail(value):
    assert not license_is_reuse_permitting(value)


def test_nc_is_rejected_even_though_it_starts_with_cc_by():
    """The reason the Python-side check exists at all.

    The Europe PMC index field holds "cc by", "cc by 4.0" and "cc by-nc" in one
    column, so a query for LICENSE:"cc by" matches the third. If this test ever
    passes the wrong way, the corpus is redistributing non-commercial text.
    """
    assert license_is_reuse_permitting("cc by")
    assert not license_is_reuse_permitting("cc by-nc")
    assert not license_is_reuse_permitting("cc by-nc-nd 4.0")


def test_whitelist_contains_no_restricted_modifier():
    for value in REUSE_PERMITTING_LICENSES:
        parts = value.replace("-", " ").split()
        assert "nc" not in parts and "nd" not in parts and "sa" not in parts


# --------------------------------------------------------------------------
# English heuristic
# --------------------------------------------------------------------------
def test_english_prose_passes():
    assert looks_english(ENGLISH)


def test_german_abstract_fails():
    german = (
        "Zusammenfassung der Ergebnisse dieser Studie bei Patienten mit "
        "Mammakarzinom und einer Chemotherapie welche nicht signifikant waren "
        "und deshalb weitere Untersuchungen erfordern. "
    ) * 4
    assert not looks_english(german)


def test_a_page_of_numbers_fails():
    assert not looks_english("12.4 3.1 88 0.02 14 2.2 9 1.0 " * 40)


def test_too_short_to_judge_fails_closed():
    """Fewer than 20 words is not evidence of English; it fails rather than
    passing on a coin flip."""
    assert not looks_english("the of and to in is was")


# --------------------------------------------------------------------------
# Retraction detection
# --------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "RETRACTED: Effects of X on Y",
    "Retraction of: a study of Z",
    "Withdrawn article: preliminary results",
    "Expression of Concern regarding the trial",
    "This article has been retracted",
])
def test_retraction_flags(text):
    assert is_retracted(text)


@pytest.mark.parametrize("text", [
    "Effects of X on Y in breast cancer",
    "A protracted course of therapy was described",
    "The tumour contracted in size",
])
def test_non_retractions_not_flagged(text):
    assert not is_retracted(text)


# --------------------------------------------------------------------------
# Quotas and helpers
# --------------------------------------------------------------------------
@pytest.mark.parametrize("total,buckets", [(100, 16), (1400, 16), (5, 16), (0, 3)])
def test_quota_splits_exactly(total, buckets):
    quota = balanced_quota(total, buckets)
    assert len(quota) == buckets
    assert sum(quota) == total
    assert max(quota) - min(quota) <= 1


def test_slugify_is_filename_safe():
    slug = slugify("HER2+ Breast Cancer: a Phase II/III trial! (2024)")
    assert slug == "her2_breast_cancer_a_phase_ii_iii_trial_2024"
    assert all(c.isalnum() or c == "_" for c in slug)


def test_slugify_never_returns_empty():
    assert slugify("!!!") == "untitled"


def test_truncate_words_stops_on_a_paragraph_boundary():
    text = "one two three four five\n\nsix seven eight nine ten\n\neleven twelve"
    trimmed, was_cut = truncate_words(text, 7)
    assert was_cut
    assert trimmed == "one two three four five"


def test_truncate_words_leaves_short_text_alone():
    trimmed, was_cut = truncate_words("one two three", 50)
    assert not was_cut and trimmed == "one two three"


def test_provenance_header_shape_is_what_ingestion_parses():
    """ingestion._extract_source_url reads `> Source: <url>` exactly."""
    from src.ingestion import _extract_source_url

    header = provenance_header("A Title", "https://example.org/x", ["note one"])
    assert header.startswith("# A Title\n")
    assert _extract_source_url(header) == "https://example.org/x"
    assert "> note one" in header


# --------------------------------------------------------------------------
# QualityReport
# --------------------------------------------------------------------------
def test_quality_report_counts_by_reason_and_keeps_examples():
    report = QualityReport()
    for index in range(8):
        report.reject("too_short", f"tier/doc{index}")
    report.reject("not_english", "tier/other")
    report.keep()
    payload = report.to_dict()
    assert payload["kept"] == 1
    assert payload["rejected_total"] == 9
    assert payload["rejected_by_reason"]["too_short"] == 8
    # Examples are capped so a manifest cannot grow without bound.
    assert len(payload["rejected_examples"]["too_short"]) == 5


# --------------------------------------------------------------------------
# CorpusWriter
# --------------------------------------------------------------------------
def _isolate(tmp_path, monkeypatch):
    """Point corpus_fetch at a temporary corpus root.

    CONFIG is a FROZEN dataclass, so its fields cannot be monkeypatched; the
    module-level name is rebound instead. That is also the more honest fake -
    it replaces what CorpusWriter actually reads at construction time.
    """
    import src.corpus_fetch as module

    monkeypatch.setattr(
        module, "CONFIG",
        SimpleNamespace(documents_dir=tmp_path / "documents", project_root=tmp_path),
    )
    monkeypatch.setattr(module, "MANIFEST_DIR", tmp_path / "manifests")
    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    return module


@pytest.fixture()
def writer(tmp_path, monkeypatch):
    module = _isolate(tmp_path, monkeypatch)
    return module.CorpusWriter(source="test", tier="test_tier", min_words=20)


def _document(body: str) -> str:
    return provenance_header("T", "https://example.org/1", ["x"]) + "\n" + body


def test_writer_rejects_short_documents(writer):
    assert not writer.write("a", _document("cancer " * 5),
                            url="u", license_string="cc0")
    assert "too_short (<20 words)" in writer.report.rejected


def test_writer_rejects_non_oncology(writer):
    body = ("The patients in this study of hypertension were treated and the "
            "results were not significant for the primary endpoint which was "
            "blood pressure in these patients. ") * 3
    assert not writer.write("a", _document(body), url="u", license_string="cc0")
    assert "not_oncology" in writer.report.rejected


def test_writer_accepts_and_records(writer):
    assert writer.write("good", _document(ENGLISH), url="https://example.org/1",
                        license_string="cc by", cancer_type="breast")
    assert writer.report.kept == 1
    row = writer.rows[0]
    assert row["document_id"] == "test_tier/good"
    assert row["license"] == "cc by"
    assert row["cancer_type"] == "breast"
    assert row["state"] == "written"
    assert (writer.target_dir / "good.md").exists()


def test_writer_rejects_a_duplicate_under_a_different_name(writer):
    markdown = _document(ENGLISH)
    assert writer.write("first", markdown, url="u", license_string="cc0")
    assert not writer.write("second", markdown, url="u", license_string="cc0")
    assert writer.report.rejected["duplicate_content"] == 1


def test_writer_treats_the_same_stem_and_content_as_resume_not_duplicate(writer):
    """The resume case: a re-run must re-record, not reject.

    Before this behaviour existed, re-running a fetcher produced a manifest
    describing only the documents that run happened to add, and the earlier
    ones vanished from the provenance record.
    """
    markdown = _document(ENGLISH)
    assert writer.write("same", markdown, url="u", license_string="cc0")
    writer.rows.clear()
    assert writer.write("same", markdown, url="u", license_string="cc0")
    assert writer.report.kept == 2
    assert writer.unchanged == 1
    assert writer.rows[0]["state"] == "unchanged"
    assert "duplicate_content" not in writer.report.rejected


def test_writer_seeds_hashes_from_disk(writer):
    markdown = _document(ENGLISH)
    writer.target_dir.mkdir(parents=True, exist_ok=True)
    (writer.target_dir / "already.md").write_text(markdown, encoding="utf-8")
    fresh = CorpusWriter(source="test", tier="test_tier", min_words=20)
    fresh.seed_hashes_from_disk()
    assert not fresh.write("newname", markdown, url="u", license_string="cc0")
    assert fresh.report.rejected["duplicate_content"] == 1


def test_writer_manifest_records_filters_and_quality(writer, tmp_path):
    writer.write("good", _document(ENGLISH), url="u", license_string="cc by")
    writer.write("short", _document("cancer " * 3), url="u", license_string="cc by")
    path = writer.save_manifest(extra={"target": 10})
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["tier"] == "test_tier"
    assert payload["filters"]["min_words"] == 20
    assert payload["quality"]["kept"] == 1
    assert payload["quality"]["rejected_total"] == 1
    assert payload["target"] == 10
    assert payload["documents"][0]["document_id"] == "test_tier/good"


def test_writer_dry_run_writes_nothing(tmp_path, monkeypatch):
    module = _isolate(tmp_path, monkeypatch)
    dry = module.CorpusWriter(source="t", tier="tier", min_words=20, dry_run=True)
    assert dry.write("x", _document(ENGLISH), url="u", license_string="cc0")
    assert not (tmp_path / "documents" / "tier" / "x.md").exists()
    dry.save_manifest()
    assert not (tmp_path / "manifests").exists()


# --------------------------------------------------------------------------
# CachedSession
# --------------------------------------------------------------------------
def test_cached_session_reads_and_writes_the_cache(tmp_path, monkeypatch):
    import src.corpus_fetch as module

    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    session = module.CachedSession(source="unit", delay=0.0)
    assert session.cached("key-1") is None
    session.store("key-1", b"payload")
    assert session.cached("key-1") == b"payload"


def test_cached_session_ignores_the_cache_with_refresh(tmp_path, monkeypatch):
    import src.corpus_fetch as module

    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    session = module.CachedSession(source="unit", delay=0.0)
    session.store("key", b"old")
    assert session.cached("key") == b"old"
    refreshing = module.CachedSession(source="unit", delay=0.0, refresh=True)
    assert refreshing.cached("key") is None


def test_cached_session_survives_a_corrupt_cache_entry(tmp_path, monkeypatch):
    """A truncated download must cause a re-fetch, not an exception."""
    import src.corpus_fetch as module

    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    session = module.CachedSession(source="unit", delay=0.0)
    session.store("key", b"payload")
    path = session._cache_path("key")
    path.write_bytes(b"not gzip at all")
    assert session.cached("key") is None


def test_cached_session_shards_the_cache_directory(tmp_path, monkeypatch):
    """1,400 files in one directory is slow to list; two hex chars of shard
    keeps each directory small."""
    import src.corpus_fetch as module

    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    session = module.CachedSession(source="unit", delay=0.0)
    path = session._cache_path("some-long-key")
    assert path.parent.parent == session.cache_dir
    assert len(path.parent.name) == 2


def test_cached_session_handles_a_key_with_path_characters(tmp_path, monkeypatch):
    import src.corpus_fetch as module

    monkeypatch.setattr(module, "CACHE_ROOT", tmp_path / "cache")
    session = module.CachedSession(source="unit", delay=0.0)
    session.store("a/b\\c:d*e", b"x")
    assert session.cached("a/b\\c:d*e") == b"x"


# --------------------------------------------------------------------------
# Manifest merging.
#
# Found by tests/test_corpus_integrity.py after the PDQ re-fetch: re-fetching
# 315 contaminated documents overwrote a 316-row manifest with a 131-row one,
# leaving 185 documents on disk with no manifest provenance. The documents
# still carried their own `> Source:` header, so nothing became
# unattributable - but the manifest is what the corpus report and the
# integrity test read.
# --------------------------------------------------------------------------
def _writer(tmp_path, monkeypatch, tier="patient_facing", source="demo"):
    import src.corpus_fetch as corpus_fetch
    from src.config import CONFIG as REAL_CONFIG

    monkeypatch.setattr(corpus_fetch, "MANIFEST_DIR", tmp_path / "manifests")
    monkeypatch.setattr(
        corpus_fetch,
        "CONFIG",
        dataclasses.replace(REAL_CONFIG, documents_dir=tmp_path / "documents"),
    )
    (tmp_path / "documents" / tier).mkdir(parents=True, exist_ok=True)
    return corpus_fetch.CorpusWriter(tier=tier, source=source)


def test_a_partial_refetch_keeps_provenance_for_documents_it_did_not_touch(
    tmp_path, monkeypatch
):
    import json

    tier = "patient_facing"
    writer = _writer(tmp_path, monkeypatch, tier=tier)
    docs = tmp_path / "documents" / tier
    for stem in ("kept_one", "kept_two", "refetched"):
        (docs / f"{stem}.md").write_text("# x\n", encoding="utf-8")

    manifest_path = tmp_path / "manifests" / f"{tier}__demo.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "documents": [
                    {"document_id": f"{tier}/kept_one", "state": "written", "url": "u1"},
                    {"document_id": f"{tier}/kept_two", "state": "written", "url": "u2"},
                    {"document_id": f"{tier}/refetched", "state": "written", "url": "old"},
                ]
            }
        ),
        encoding="utf-8",
    )

    writer.rows.append(
        {"document_id": f"{tier}/refetched", "state": "written", "url": "new"}
    )
    written = json.loads(
        writer.save_manifest().read_text(encoding="utf-8")
    )

    by_id = {row["document_id"]: row for row in written["documents"]}
    assert set(by_id) == {
        f"{tier}/kept_one",
        f"{tier}/kept_two",
        f"{tier}/refetched",
    }
    # This run's row wins for the document it revisited.
    assert by_id[f"{tier}/refetched"]["url"] == "new"
    assert by_id[f"{tier}/refetched"]["state"] == "written"
    # And a carried row is labelled as carried, never as something this run
    # verified.
    assert by_id[f"{tier}/kept_one"]["state"] == "carried_over"
    assert written["rows_this_run"] == 1


def test_a_carried_row_is_dropped_when_its_document_is_gone(tmp_path, monkeypatch):
    """Otherwise the manifest accumulates rows for files that no longer exist,
    and the corpus report over-counts."""
    import json

    tier = "patient_facing"
    writer = _writer(tmp_path, monkeypatch, tier=tier)
    (tmp_path / "documents" / tier / "still_here.md").write_text("# x\n", encoding="utf-8")

    manifest_path = tmp_path / "manifests" / f"{tier}__demo.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "documents": [
                    {"document_id": f"{tier}/still_here", "state": "written"},
                    {"document_id": f"{tier}/deleted_since", "state": "written"},
                ]
            }
        ),
        encoding="utf-8",
    )

    written = json.loads(writer.save_manifest().read_text(encoding="utf-8"))
    ids = {row["document_id"] for row in written["documents"]}
    assert ids == {f"{tier}/still_here"}


def test_a_corrupt_existing_manifest_does_not_fail_the_fetch(tmp_path, monkeypatch):
    import json

    tier = "patient_facing"
    writer = _writer(tmp_path, monkeypatch, tier=tier)
    manifest_path = tmp_path / "manifests" / f"{tier}__demo.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("{not json", encoding="utf-8")

    writer.rows.append({"document_id": f"{tier}/new", "state": "written"})
    written = json.loads(writer.save_manifest().read_text(encoding="utf-8"))
    assert [row["document_id"] for row in written["documents"]] == [f"{tier}/new"]


def test_a_dry_run_still_does_not_write_a_manifest(tmp_path, monkeypatch):
    import src.corpus_fetch as corpus_fetch

    monkeypatch.setattr(corpus_fetch, "MANIFEST_DIR", tmp_path / "manifests")
    writer = corpus_fetch.CorpusWriter(tier="patient_facing", source="demo", dry_run=True)
    path = writer.save_manifest()
    assert not path.exists()
    assert not (tmp_path / "manifests").exists()
