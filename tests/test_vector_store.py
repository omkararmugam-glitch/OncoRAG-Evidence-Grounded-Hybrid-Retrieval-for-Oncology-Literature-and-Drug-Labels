"""
The pluggable vector backend.

WHAT THESE TESTS ARE FOR. The backend seam is the one place where a change
could silently alter what the dense stage returns, and the consequence would
not look like a failure: a slightly different candidate set produces a
slightly different answer that is still fluent, still cited and still
plausible. So the tests here are mostly about things staying the same -
FAISS is still the default, the default path still goes through the original
`VectorIndex`, and nothing downstream of the seam changed shape.

The Qdrant tests that need a server are marked `integration`. The ones that do
not - payload shape, provenance join, filtering semantics, version identity -
run in the fast suite, because those are where the mistakes are.
"""

from __future__ import annotations

import contextlib
import dataclasses
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.chunking import Chunk  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.vector_index import VectorIndex  # noqa: E402
from src.vector_store import (  # noqa: E402
    FaissFlatStore,
    QdrantStore,
    VectorHit,
    VectorStore,
    _payload_for,
    load_provenance,
    open_vector_store,
)


def make_chunk(index: int, tier: str = "clinical_reference", document: str | None = None) -> Chunk:
    document_id = document or f"{tier}/doc{index}"
    return Chunk(
        chunk_id=f"{document_id}::{index}",
        document_id=document_id,
        source_tier=tier,
        title=f"Document {index}",
        section="Indications and Usage",
        text=f"Body text for chunk {index}.",
        doc_path=f"data/documents/{document_id}.md",
        token_count=40,
    )


@pytest.fixture()
def tiny_store() -> FaissFlatStore:
    """Six chunks over three tiers, with orthogonal-ish vectors."""
    chunks = [
        make_chunk(0, "clinical_reference"),
        make_chunk(1, "clinical_reference"),
        make_chunk(2, "patient_facing"),
        make_chunk(3, "patient_facing"),
        make_chunk(4, "clinical_trials"),
        make_chunk(5, "research_literature"),
    ]
    # Distinct directions so the ranking is unambiguous, except for 0 and 1
    # which are deliberately IDENTICAL - a tie, which is the case the parity
    # work showed matters most.
    raw = np.zeros((6, 8), dtype=np.float32)
    raw[0, 0] = 1.0
    raw[1, 0] = 1.0           # identical to chunk 0
    raw[2, 1] = 1.0
    raw[3, 2] = 1.0
    raw[4, 3] = 1.0
    raw[5, 4] = 1.0
    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance={})
    store.add(chunks, raw)
    return store


# --------------------------------------------------------------------------
# The default must not move
# --------------------------------------------------------------------------
def test_faiss_is_the_default_backend():
    assert CONFIG.vector_backend == "faiss", (
        "FAISS is the default and every published measurement was taken on it. "
        "Changing this default silently re-points the dense stage."
    )


def test_the_default_store_is_backed_by_the_original_vector_index(tiny_store):
    """Not a reimplementation.

    If `FaissFlatStore` had its own search, the parity test would be comparing
    Qdrant against new code rather than against the system of record.
    """
    assert isinstance(tiny_store.index, VectorIndex)


def test_an_unknown_backend_fails_loudly():
    settings = dataclasses.replace(CONFIG, vector_backend="pinecone")
    with pytest.raises(ValueError, match="not a known backend"):
        open_vector_store(settings)


def test_both_stores_implement_the_interface():
    assert issubclass(FaissFlatStore, VectorStore)
    assert issubclass(QdrantStore, VectorStore)
    for name in ("add", "search", "count", "version"):
        assert hasattr(FaissFlatStore, name)
        assert hasattr(QdrantStore, name)


# --------------------------------------------------------------------------
# Search semantics
# --------------------------------------------------------------------------
def test_search_returns_best_first_with_cosine_scores(tiny_store):
    query = np.zeros(8, dtype=np.float32)
    query[1] = 1.0
    hits = tiny_store.search(query, 3)

    assert hits
    assert hits[0].chunk.chunk_id == "patient_facing/doc2::2"
    assert hits[0].score == pytest.approx(1.0, abs=1e-5)
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True)


def test_search_caps_k_at_the_corpus_size(tiny_store):
    query = np.zeros(8, dtype=np.float32)
    query[0] = 1.0
    assert len(tiny_store.search(query, 500)) == tiny_store.count()


def test_hits_carry_their_position(tiny_store):
    query = np.zeros(8, dtype=np.float32)
    query[3] = 1.0
    hit = tiny_store.search(query, 1)[0]
    assert isinstance(hit, VectorHit)
    # Position 4 is the clinical_trials chunk. The position IS the Qdrant
    # point id, which is what makes result identity the same in both backends.
    assert hit.position == 4


def test_identical_vectors_tie(tiny_store):
    """Chunks 0 and 1 hold the same vector on purpose.

    The parity work found that this corpus really contains these - generic
    drug labels from different manufacturers with byte-identical section text -
    and that every FAISS/Qdrant top-k difference under exact search was one of
    them. A test that never produced a tie would not cover the case that
    actually occurs.
    """
    query = np.zeros(8, dtype=np.float32)
    query[0] = 1.0
    hits = tiny_store.search(query, 2)
    assert hits[0].score == pytest.approx(hits[1].score, abs=1e-6)
    assert {hit.chunk.chunk_id for hit in hits} == {
        "clinical_reference/doc0::0",
        "clinical_reference/doc1::1",
    }


def test_search_pairs_shim_matches_the_old_vector_index_shape(tiny_store):
    """`HybridRetriever.retrieve_vector` consumes [(chunk, score)]."""
    query = np.zeros(8, dtype=np.float32)
    query[1] = 1.0
    pairs = tiny_store.search_pairs(query, 2)
    assert isinstance(pairs, list)
    chunk, score = pairs[0]
    assert isinstance(chunk, Chunk)
    assert isinstance(score, float)


def test_len_is_the_count(tiny_store):
    assert len(tiny_store) == tiny_store.count() == 6


# --------------------------------------------------------------------------
# Filtering
# --------------------------------------------------------------------------
def test_filter_restricts_to_the_matching_tier(tiny_store):
    query = np.zeros(8, dtype=np.float32)
    query[0] = 1.0
    hits = tiny_store.search(query, 5, filter={"tier": "patient_facing"})
    assert hits
    assert {hit.chunk.source_tier for hit in hits} == {"patient_facing"}


def test_a_filter_matching_nothing_returns_nothing(tiny_store):
    query = np.zeros(8, dtype=np.float32)
    query[0] = 1.0
    assert tiny_store.search(query, 5, filter={"tier": "legal_reference"}) == []


def test_filter_on_provenance_fields_uses_the_manifest_join():
    """`cancer_type` and `license` are not on `Chunk`.

    They are document properties recorded by the fetchers, joined in from the
    manifests. A filter on them has to go through that join, and a test that
    only filtered on `tier` would not notice if the join were missing.
    """
    chunks = [make_chunk(0, document="t/a"), make_chunk(1, document="t/b")]
    raw = np.eye(2, 4, dtype=np.float32)
    provenance = {
        "t/a": {"cancer_type": "breast", "license": "cc by"},
        "t/b": {"cancer_type": "lung", "license": "public domain"},
    }
    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance=provenance)
    store.add(chunks, raw)

    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    hits = store.search(query, 2, filter={"cancer_type": "lung"})
    assert [hit.chunk.document_id for hit in hits] == ["t/b"]

    hits = store.search(query, 2, filter={"license": "cc by"})
    assert [hit.chunk.document_id for hit in hits] == ["t/a"]


def test_a_filtered_search_more_selective_than_the_overfetch_warns(caplog):
    """FAISS flat cannot filter, so the store over-fetches and discards.

    The failure mode is a silently SHORT page, which reads as "the corpus has
    nothing else" - a different and more misleading claim than "I could not
    look far enough". It must log.

    This needs a corpus big enough for the over-fetch to be TRUNCATED: with
    six chunks and k=5 the 8x over-fetch is capped at the whole corpus, so
    nothing is missed and no warning is due. 200 chunks with one rare-tier
    chunk ranked last is the case that actually occurs at corpus scale.
    """
    import logging

    chunks = [make_chunk(i, "clinical_reference") for i in range(199)]
    chunks.append(make_chunk(199, "research_literature"))

    # Every common chunk points at the query; the rare one points away, so it
    # ranks last and sits outside the over-fetch window.
    raw = np.zeros((200, 4), dtype=np.float32)
    raw[:199, 0] = 1.0
    raw[199, 1] = 1.0

    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance={})
    store.add(chunks, raw)

    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    with caplog.at_level(logging.WARNING):
        hits = store.search(query, 5, filter={"tier": "research_literature"})

    assert hits == [], "the rare chunk is past the over-fetch window"
    assert any("faiss_filtered_search_short" in record.message for record in caplog.records)


def test_an_unfiltered_search_does_not_load_the_manifests():
    """The hot path must not pay for a join it does not use."""
    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG)
    store.add([make_chunk(0)], np.eye(1, 4, dtype=np.float32))
    store.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), 1)
    assert store._provenance is None, "provenance should still be unloaded"


# --------------------------------------------------------------------------
# Payload
# --------------------------------------------------------------------------
def test_payload_is_exactly_the_four_fields_the_brief_names():
    payload = _payload_for(make_chunk(0))
    assert set(payload) == {"chunk_id", "tier", "cancer_type", "license"}


def test_payload_carries_no_chunk_text():
    """Qdrant is a read-side vector store.

    Duplicating the text there would create a second copy of the content that
    can disagree with `chunk_metadata.json`, which is the source of truth.
    """
    chunk = make_chunk(0)
    payload = _payload_for(chunk)
    rendered = " ".join(str(value) for value in payload.values())
    assert chunk.text not in rendered
    assert chunk.title not in rendered
    assert chunk.section not in rendered


def test_payload_falls_back_to_unknown_rather_than_dropping_a_document():
    """The 24 pre-scale documents have no manifest row.

    "unknown" is representable and filterable; omitting the field would make
    those documents silently unmatched by any filter on it.
    """
    payload = _payload_for(make_chunk(0), provenance={})
    assert payload["cancer_type"] == "unknown"
    assert payload["license"] == "unknown"


def test_provenance_loads_from_the_real_manifests():
    provenance = load_provenance(CONFIG)
    assert len(provenance) > 4000, "the scaled corpus has ~4,144 manifest rows"
    sample = next(iter(provenance.values()))
    assert set(sample) == {"cancer_type", "license"}


# --------------------------------------------------------------------------
# Version identity
# --------------------------------------------------------------------------
def test_version_is_stable_across_reloads(tiny_store):
    first = tiny_store.version
    assert first == tiny_store.version
    assert len(first) == 16


def test_version_changes_when_the_corpus_changes(tiny_store):
    before = tiny_store.version
    extra = make_chunk(99)
    raw = np.zeros((7, 8), dtype=np.float32)
    raw[:, 5] = 1.0
    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance={})
    store.add([*tiny_store.chunks, extra], raw)
    assert store.version != before


def test_version_does_not_depend_on_the_backend(tiny_store):
    """Two backends over one corpus describe one corpus.

    If the version differed by backend, every cached answer would be
    invalidated by a backend switch, and `index_version` would start meaning
    "which store am I using" - which is not what any consumer of it asks.
    """
    qdrant = QdrantStore(tiny_store.chunks, CONFIG)
    assert qdrant.version == tiny_store.version


# --------------------------------------------------------------------------
# Wiring
# --------------------------------------------------------------------------
def test_retrieval_constants_are_untouched_by_the_backend_work():
    """Part 10 forbids touching BM25, RRF, reranking and the gates."""
    assert CONFIG.rrf_k == 60
    assert CONFIG.vector_top_k == 20
    assert CONFIG.bm25_top_k == 20
    assert CONFIG.rerank_candidates == 18
    assert CONFIG.final_top_k == 5
    assert CONFIG.pool_floor == -3.0
    assert CONFIG.relative_margin == 9.0


def test_fusion_still_lives_in_rrf():
    """The brief: "fusion stays in src/rrf.py"."""
    import src.rrf as rrf

    assert hasattr(rrf, "reciprocal_rank_fusion")
    source = (ROOT / "src" / "vector_store.py").read_text(encoding="utf-8")
    for forbidden in ("reciprocal_rank_fusion", "rrf_k", "CrossEncoder", "pool_floor"):
        assert forbidden not in source, (
            f"{forbidden!r} appears in vector_store.py; the backend seam must "
            "not know about fusion, reranking or the gates"
        )


def test_the_vector_store_module_does_not_import_the_retriever():
    """A dependency the other way round would make the seam circular.

    Checked on IMPORTS, not on mentions: the module docstring explains what
    sits above the seam and names BM25, RRF and the reranker in doing so,
    which is documentation rather than coupling.
    """
    import ast

    source = (ROOT / "src" / "vector_store.py").read_text(encoding="utf-8")
    tree = ast.parse(source)

    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
        elif isinstance(node, ast.ImportFrom):
            imported.update(f".{alias.name}" for alias in node.names)

    forbidden = {"hybrid_retrieval", "bm25_index", "rrf", "relevance", "pipeline"}
    offending = {
        name for name in imported
        if any(name == bad or name.endswith(f".{bad}") for bad in forbidden)
    }
    assert not offending, f"vector_store.py imports {sorted(offending)}"


# --------------------------------------------------------------------------
# Qdrant, with a server
# --------------------------------------------------------------------------
@pytest.mark.integration
def test_qdrant_round_trip_matches_faiss_on_a_tiny_collection(tiny_store):
    """The smallest honest end-to-end check of the Qdrant path.

    Marked integration: it needs `docker compose up -d qdrant`. The full
    300-query comparison is `scripts/vector_backend_parity.py`; this is the
    version that runs in a test suite.
    """
    raw = np.zeros((6, 8), dtype=np.float32)
    raw[0, 0] = 1.0
    raw[1, 0] = 1.0
    raw[2, 1] = 1.0
    raw[3, 2] = 1.0
    raw[4, 3] = 1.0
    raw[5, 4] = 1.0

    store = QdrantStore(
        tiny_store.chunks, CONFIG, collection="pytest_tiny", exact=True
    )
    try:
        store.add(tiny_store.chunks, raw, recreate=True)
        store.wait_until_ready(timeout=60)
        assert store.count() == 6

        query = np.zeros(8, dtype=np.float32)
        query[2] = 1.0
        qdrant_hits = store.search(query, 3)
        faiss_hits = tiny_store.search(query, 3)

        assert qdrant_hits[0].chunk.chunk_id == faiss_hits[0].chunk.chunk_id
        assert qdrant_hits[0].score == pytest.approx(faiss_hits[0].score, abs=1e-5)
    finally:
        with contextlib.suppress(Exception):
            # Teardown: a failed cleanup must not mask the test result.
            store._request("DELETE", "/collections/pytest_tiny")


@pytest.mark.integration
def test_qdrant_payload_filter_matches_the_faiss_filter(tiny_store):
    store = QdrantStore(
        tiny_store.chunks, CONFIG, collection="pytest_filter", exact=True
    )
    raw = np.eye(6, 8, dtype=np.float32)
    try:
        store.add(tiny_store.chunks, raw, recreate=True)
        store.wait_until_ready(timeout=60)
        query = np.zeros(8, dtype=np.float32)
        query[0] = 1.0
        hits = store.search(query, 6, filter={"tier": "patient_facing"})
        assert hits
        assert {hit.chunk.source_tier for hit in hits} == {"patient_facing"}
    finally:
        with contextlib.suppress(Exception):
            # Teardown: a failed cleanup must not mask the test result.
            store._request("DELETE", "/collections/pytest_filter")


@pytest.mark.integration
def test_a_stale_qdrant_collection_is_detected_rather_than_served(tiny_store):
    """A collection built against a different index must fail, not answer.

    This is the same class of bug as the PDQ cache-key incident: everything
    returns 200, the documents look valid, and the answer cites the wrong
    source. The payload's chunk_id is the cross-check.
    """
    store = QdrantStore(tiny_store.chunks, CONFIG, collection="pytest_stale")
    raw = np.eye(6, 8, dtype=np.float32)
    try:
        store.add(tiny_store.chunks, raw, recreate=True)
        store.wait_until_ready(timeout=60)

        # Same vectors, different metadata: exactly what a rebuilt index with
        # the same chunk count would look like.
        shifted = QdrantStore(
            [make_chunk(i, document="other/doc") for i in range(6)],
            CONFIG,
            collection="pytest_stale",
        )
        query = np.zeros(8, dtype=np.float32)
        query[0] = 1.0
        with pytest.raises(RuntimeError, match="does not match the chunk metadata"):
            shifted.search(query, 1)
    finally:
        with contextlib.suppress(Exception):
            # Teardown: a failed cleanup must not mask the test result.
            store._request("DELETE", "/collections/pytest_stale")


@pytest.mark.integration
def test_qdrant_count_is_exact_immediately_after_an_upsert(tiny_store):
    """`points_count` over-reports during segment merges; `/points/count`
    with `exact: true` does not.

    Measured: immediately after upserting 85,153 points, `points_count`
    returned 103,234 and settled to 85,153 once optimisation finished. The
    sync script verified against it and reported a false mismatch.
    """
    store = QdrantStore(tiny_store.chunks, CONFIG, collection="pytest_count")
    raw = np.eye(6, 8, dtype=np.float32)
    try:
        store.add(tiny_store.chunks, raw, recreate=True)
        assert store.count() == 6
    finally:
        with contextlib.suppress(Exception):
            # Teardown: a failed cleanup must not mask the test result.
            store._request("DELETE", "/collections/pytest_count")


@pytest.mark.integration
def test_an_unreachable_qdrant_says_how_to_start_it():
    store = QdrantStore([make_chunk(0)], CONFIG, url="http://127.0.0.1:1", timeout=2.0)
    with pytest.raises(RuntimeError, match="docker compose up -d qdrant"):
        store.count()


def test_the_position_map_is_built_once_not_per_search():
    """The wrapper must not add per-query cost proportional to the corpus.

    Found by the benchmark: the first version rebuilt an 85,153-entry map
    inside every search, which cost ~16 ms per query - more than the FAISS
    scan - and showed up only as a discrepancy between two measurements of the
    same thing (13.77 ms p95 measured directly, 30 ms through this wrapper).
    """
    chunks = [make_chunk(i) for i in range(50)]
    raw = np.zeros((50, 4), dtype=np.float32)
    raw[:, 0] = 1.0

    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance={})
    store.add(chunks, raw)
    assert store._position_cache is None, "nothing built until first use"

    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    store.search(query, 5)
    first = store._position_cache
    assert first is not None

    store.search(query, 5)
    assert store._position_cache is first, "the map must be reused, not rebuilt"


def test_rebuilding_the_store_drops_the_stale_position_map():
    chunks = [make_chunk(i) for i in range(4)]
    # 4 chunks for 4 dimensions: np.eye(5, 4) would leave the fifth row all
    # zeros, and the store's unit-norm guard correctly rejects that - an
    # IndexFlatIP over a zero vector has no cosine interpretation.
    raw = np.eye(4, 4, dtype=np.float32)
    store = FaissFlatStore(VectorIndex(CONFIG), CONFIG, provenance={})
    store.add(chunks, raw)
    store.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), 1)
    assert store._position_cache is not None

    store.add([make_chunk(99)], np.eye(1, 4, dtype=np.float32))
    assert store._position_cache is None, (
        "a rebuilt index invalidates the old positions; keeping them would "
        "resolve hits to the wrong chunks"
    )


def test_positions_resolve_to_the_right_chunks(tiny_store):
    """The position IS the Qdrant point id, so a wrong one would make the two
    backends disagree for a reason that has nothing to do with search."""
    for expected, chunk in enumerate(tiny_store.chunks):
        assert tiny_store._positions[chunk.chunk_id] == expected
