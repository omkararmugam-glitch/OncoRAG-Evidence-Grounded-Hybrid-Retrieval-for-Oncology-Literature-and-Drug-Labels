"""
Tests for the machinery the 4,000-document scale-up added outside the
fetchers: resumable embedding, the measurement helpers, the cancer-type
registry, and the corpus-distribution targets.

The embedding-resume tests matter more than they look. The checkpoint exists
so that a 45-minute embed can be interrupted, and the dangerous failure is not
"it lost the work" but "it reused vectors that belong to a different corpus" -
producing a FAISS index whose vectors do not correspond to its metadata. The
unit-norm assertions in vector_index.py cannot catch that, because stale
vectors are perfectly valid unit vectors. So the staleness checks are tested
one at a time.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG
from src.corpus_sources import (
    CANCER_TYPES,
    GENERAL_KEY,
    cancer_label,
    classify_cancer_type,
    is_oncology_text,
)
from src.measure import StageTimer, percentile, summarise_latencies


# ==========================================================================
# Resumable embedding
# ==========================================================================
class FakeEncoder:
    """Deterministic stand-in for the transformer.

    Counts how many texts it was asked to encode, which is how the resume
    tests assert that work was SKIPPED rather than merely that the result was
    the same shape.
    """

    def __init__(self, dimension: int = 8, name: str = "fake-model") -> None:
        self.dimension = dimension
        self.model_name = name
        self.encoded = 0

    def encode(self, texts, show_progress: bool = False):
        self.encoded += len(texts)
        vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for index, text in enumerate(texts):
            value = float(abs(hash(text)) % 997 + 1)
            vectors[index, 0] = value
            vectors[index, 1] = 1.0
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / norms

    # The real methods under test are taken from EmbeddingModel.
    encode_checkpointed = None
    clear_checkpoint = None


@pytest.fixture()
def encoder():
    from src.embeddings import EmbeddingModel

    fake = FakeEncoder()
    fake.encode_checkpointed = EmbeddingModel.encode_checkpointed.__get__(fake)
    fake.clear_checkpoint = EmbeddingModel.clear_checkpoint
    return fake


def _texts(n: int) -> list[str]:
    return [f"chunk {i} about breast cancer treatment" for i in range(n)]


def _ids(n: int) -> list[str]:
    return [f"doc/{i}" for i in range(n)]


def test_checkpointed_encode_returns_all_vectors(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    vectors = encoder.encode_checkpointed(_texts(25), path, _ids(25), shard_size=10)
    assert vectors.shape == (25, 8)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)
    assert encoder.encoded == 25


def test_checkpoint_file_and_metadata_are_written(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(25), path, _ids(25), shard_size=10)
    assert path.exists()
    meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    assert meta["total"] == 25 and meta["done"] == 25
    assert meta["model"] == "fake-model"
    assert meta["dimension"] == 8


def test_resume_does_no_work_and_returns_the_same_vectors(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    first = encoder.encode_checkpointed(_texts(25), path, _ids(25), shard_size=10)
    encoder.encoded = 0
    second = encoder.encode_checkpointed(_texts(25), path, _ids(25), shard_size=10)
    assert encoder.encoded == 0, "a complete checkpoint must not re-encode"
    assert np.array_equal(first, second)


def test_resume_from_a_partial_checkpoint_encodes_only_the_remainder(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    # Simulate an interruption after 10 of 25.
    partial = encoder.encode_checkpointed(_texts(10), path, _ids(10), shard_size=10)
    assert partial.shape[0] == 10
    # Rewrite the metadata as though it had been a 25-chunk run.
    identity = __import__("hashlib").sha256(
        "\n".join(_ids(25)).encode("utf-8")
    ).hexdigest()
    path.with_suffix(".meta.json").write_text(json.dumps({
        "identity": identity, "model": "fake-model", "total": 25,
        "done": 10, "dimension": 8,
    }), encoding="utf-8")

    encoder.encoded = 0
    vectors = encoder.encode_checkpointed(_texts(25), path, _ids(25), shard_size=10)
    assert vectors.shape == (25, 8)
    assert encoder.encoded == 15, f"re-encoded {encoder.encoded}, expected 15"


def test_checkpoint_is_discarded_when_the_chunk_ids_change(encoder, tmp_path):
    """The dangerous case: vectors from a different corpus are valid unit
    vectors, so nothing downstream would notice."""
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    encoder.encoded = 0
    other_ids = [f"other/{i}" for i in range(20)]
    encoder.encode_checkpointed(_texts(20), path, other_ids, shard_size=10)
    assert encoder.encoded == 20, "a different corpus must force a re-embed"


def test_checkpoint_is_discarded_when_the_model_changes(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    encoder.model_name = "a-different-model"
    encoder.encoded = 0
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    assert encoder.encoded == 20


def test_checkpoint_is_discarded_when_the_chunk_count_changes(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    encoder.encoded = 0
    vectors = encoder.encode_checkpointed(_texts(12), path, _ids(12), shard_size=10)
    assert vectors.shape == (12, 8)
    assert encoder.encoded == 12


def test_corrupt_checkpoint_restarts_rather_than_raising(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    path.write_bytes(b"not a numpy file")
    encoder.encoded = 0
    vectors = encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    assert vectors.shape == (20, 8)
    assert encoder.encoded == 20


def test_missing_metadata_restarts(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    path.with_suffix(".meta.json").unlink()
    encoder.encoded = 0
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    assert encoder.encoded == 20


def test_clear_checkpoint_removes_every_artefact(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    encoder.encode_checkpointed(_texts(20), path, _ids(20), shard_size=10)
    encoder.clear_checkpoint(path)
    assert not path.exists()
    assert not path.with_suffix(".meta.json").exists()
    assert not path.with_suffix(".part.npy").exists()


def test_clear_checkpoint_is_safe_when_nothing_is_there(encoder, tmp_path):
    encoder.clear_checkpoint(tmp_path / "never-written.npy")


def test_empty_input_needs_no_checkpoint(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    vectors = encoder.encode_checkpointed([], path, [], shard_size=10)
    assert vectors.shape == (0, 8)
    assert not path.exists()


def test_shard_size_larger_than_the_corpus_is_one_shard(encoder, tmp_path):
    path = tmp_path / "cp.npy"
    vectors = encoder.encode_checkpointed(_texts(7), path, _ids(7), shard_size=1000)
    assert vectors.shape == (7, 8)


# ==========================================================================
# Measurement helpers
# ==========================================================================
def test_percentile_interpolates():
    values = [float(v) for v in range(1, 101)]
    assert percentile(values, 0.0) == 1.0
    assert percentile(values, 1.0) == 100.0
    assert 50.0 <= percentile(values, 0.5) <= 51.0
    assert 95.0 <= percentile(values, 0.95) <= 96.0


def test_percentile_handles_degenerate_input():
    assert percentile([], 0.5) == 0.0
    assert percentile([4.2], 0.95) == 4.2


def test_summarise_latencies_reports_n_and_milliseconds():
    summary = summarise_latencies([0.1, 0.2, 0.3, 0.4])
    assert summary["n"] == 4
    assert summary["mean_ms"] == pytest.approx(250.0, abs=1.0)
    assert summary["max_ms"] == pytest.approx(400.0, abs=1.0)
    assert summary["p95_ms"] >= summary["p50_ms"]


def test_summarise_latencies_on_no_samples_says_zero_not_an_error():
    assert summarise_latencies([])["n"] == 0


def test_stage_timer_records_a_stage_with_detail():
    timer = StageTimer()
    with timer("unit stage") as stage:
        stage.detail["widgets"] = 3
    assert len(timer.stages) == 1
    record = timer.stages[0]
    assert record.name == "unit stage"
    assert record.seconds >= 0.0
    assert record.to_dict()["detail"] == {"widgets": 3}
    assert "unit stage" in timer.table()


def test_stage_timer_records_a_stage_that_raised():
    """A failed stage must still be timed, or a crash loses the measurement."""
    timer = StageTimer()
    with pytest.raises(ValueError):
        with timer("boom"):
            raise ValueError("x")
    assert timer.stages and timer.stages[0].name == "boom"


def test_stage_timer_totals_across_stages():
    timer = StageTimer()
    with timer("a"):
        pass
    with timer("b"):
        pass
    assert timer.total_seconds() >= 0.0
    assert len(timer.to_list()) == 2


# ==========================================================================
# Cancer-type registry
# ==========================================================================
def test_registry_has_at_least_ten_types_with_unique_keys():
    assert len(CANCER_TYPES) >= 10
    keys = [c.key for c in CANCER_TYPES]
    assert len(set(keys)) == len(keys)
    assert GENERAL_KEY not in keys


def test_every_registry_entry_is_fully_populated():
    for cancer in CANCER_TYPES:
        assert cancer.key and cancer.label
        assert cancer.synonyms, cancer.key
        assert cancer.epmc_terms, cancer.key
        assert cancer.ctgov_condition, cancer.key


@pytest.mark.parametrize("text,expected", [
    ("Carcinoma, Non-Small-Cell Lung", "lung"),
    ("HER2-positive metastatic breast cancer", "breast"),
    ("Glioblastoma multiforme", "brain"),
    ("Multiple Myeloma", "myeloma"),
    ("NSCLC with an EGFR mutation", "lung"),
    ("Hodgkin Lymphoma, adult", "lymphoma"),
    ("Renal Cell Carcinoma", "genitourinary"),
    ("Acute Myeloid Leukemia (AML)", "leukemia"),
    ("Osteosarcoma of the femur", "sarcoma"),
    ("Ductal carcinoma in situ", "breast"),
])
def test_classification_of_real_source_phrasings(text, expected):
    assert classify_cancer_type(text) == expected


@pytest.mark.parametrize("spelling", [
    "non-small cell lung cancer", "non small cell lung cancer",
    "non-small-cell lung cancer", "NON SMALL CELL LUNG CANCER",
])
def test_hyphen_and_space_variants_all_match(spelling):
    """Every source spells this differently; a regex that only matched one
    silently filed the others as `general`."""
    assert classify_cancer_type(spelling) == "lung"


def test_unlabelled_text_is_general_not_a_guess():
    assert classify_cancer_type("chemotherapy-induced nausea and vomiting") == GENERAL_KEY
    assert classify_cancer_type("") == GENERAL_KEY
    assert classify_cancer_type("a study of hypertension") == GENERAL_KEY


def test_classification_is_deterministic_on_a_tie():
    """Two types named once each: registry order decides, both ways round."""
    first = classify_cancer_type("breast cancer and lung cancer")
    second = classify_cancer_type("lung cancer and breast cancer")
    assert first == second == "breast"


def test_oncology_test_accepts_general_oncology_and_rejects_other_medicine():
    assert is_oncology_text("chemotherapy-induced nausea")
    assert is_oncology_text("osteosarcoma of the femur")
    assert not is_oncology_text("aspirin for headache")
    assert not is_oncology_text("a randomized study of hypertension treatment")


def test_cancer_label_covers_general():
    assert cancer_label(GENERAL_KEY).startswith("General oncology")
    for cancer in CANCER_TYPES:
        assert cancer_label(cancer.key) == cancer.label


# ==========================================================================
# Corpus distribution targets
# ==========================================================================
COMPOSITION = CONFIG.project_root / "evaluation" / "results" / "corpus_composition.json"


@pytest.mark.skipif(not COMPOSITION.exists(),
                    reason="run scripts/corpus_report.py first")
class TestCorpusDistribution:
    """The brief's corpus targets, checked against the generated report.

    These are the claims a reader would otherwise have to take on trust, and
    they are the ones most likely to drift as the corpus is topped up.
    """

    @pytest.fixture(scope="class")
    def report(self):
        return json.loads(COMPOSITION.read_text(encoding="utf-8"))

    def test_at_least_four_thousand_documents(self, report):
        assert report["documents"] >= 4000, report["documents"]

    def test_at_least_ten_named_cancer_types(self, report):
        assert len(report["named_cancer_types"]) >= 10, report["named_cancer_types"]

    def test_no_tier_above_thirty_five_percent(self, report):
        assert report["largest_tier_share_percent"] <= 35.0, (
            report["documents_by_tier"]
        )

    def test_no_cancer_type_above_thirty_five_percent(self, report):
        assert report["largest_cancer_type_share_percent"] <= 35.0, (
            report["documents_by_cancer_type"]
        )

    def test_all_five_tiers_are_present(self, report):
        for tier in ("patient_facing", "clinical_reference", "wikipedia_general",
                     "research_literature", "clinical_trials"):
            assert report["documents_by_tier"].get(tier, 0) > 0, tier

    def test_chunk_counts_are_reported_not_just_documents(self, report):
        """Chunk count is what drives retrieval load, so it has to be there."""
        assert report["chunks"] > report["documents"]
        assert sum(report["chunks_by_tier"].values()) == report["chunks"]

    def test_every_document_has_a_recorded_licence(self, report):
        licences = report["documents_by_license"]
        assert licences
        assert "(none recorded)" not in licences, licences

    def test_research_literature_is_reuse_permitting_only(self, report):
        """The literature tier must carry only CC BY / CC0 / public domain."""
        from src.corpus_fetch import license_is_reuse_permitting

        manifests = CONFIG.project_root / "data" / "manifests"
        rows = []
        for path in manifests.glob("research_literature__*.json"):
            rows += json.loads(path.read_text(encoding="utf-8"))["documents"]
        assert rows, "no research_literature manifest found"
        bad = [r["document_id"] for r in rows
               if not license_is_reuse_permitting(r.get("license", ""))]
        assert not bad, f"{len(bad)} article(s) with a non-permitting licence: {bad[:5]}"
