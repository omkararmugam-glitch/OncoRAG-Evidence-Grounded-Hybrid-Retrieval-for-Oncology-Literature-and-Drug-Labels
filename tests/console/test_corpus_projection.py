"""
The Postgres corpus projection: schema rules, the loader's refusal to activate
a misaligned version, and the read-side queries.

TWO GROUPS. Most tests run on SQLite and are fast. The ones that need
Postgres - the GIN-backed title search, and the two-versions-at-once
behaviour under a real foreign key with CASCADE - are marked `integration`.

WHAT THESE TESTS ARE PROTECTING. The projection is derived data, and derived
data's characteristic failure is being confidently wrong: the rows are there,
the page renders, the counts look plausible, and every citation points one
chunk to the left. This project has already shipped one bug of that exact
shape (the PDQ cache-key collision: 115 documents carried the wrong tier's
text and every automated check passed). So the tests that matter most here are
the ones about REFUSING to serve a projection that does not line up with the
index.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from service.db.models import (  # noqa: E402
    Base,
    Chunk,
    Document,
    FetchRun,
    IndexVersion,
)
from service.repositories.corpus_db import (  # noqa: E402
    MAX_PAGE_SIZE,
    CorpusDbRepository,
    DocumentFilters,
)

VERSION = "v0000000000000001"
OTHER_VERSION = "v0000000000000002"


@pytest.fixture()
def session(tmp_path) -> Session:
    """A SQLite database with the real schema."""
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'projection.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def make_documents(session: Session, count: int = 40) -> None:
    """A corpus with uneven facets, so filters have something to narrow."""
    tiers = ["clinical_reference", "patient_facing", "clinical_trials"]
    types = ["breast", "lung", "leukemia", None]
    licences = ["public domain (U.S. Government work)", "cc by", None]

    session.add(
        IndexVersion(
            version=VERSION,
            built_at=datetime.now(UTC),
            doc_count=count,
            chunk_count=count * 2,
            is_active=True,
        )
    )
    for index in range(count):
        document_id = f"{tiers[index % 3]}/doc{index:03d}"
        session.add(
            Document(
                id=document_id,
                content_hash=f"hash{index:04d}",
                title=f"Breast Cancer Treatment {index}"
                if index % 4 == 0
                else f"Lung Study {index}",
                tier=tiers[index % 3],
                cancer_type=types[index % 4],
                source="pdq_catalog" if index % 2 else "clinicaltrials",
                source_url=f"https://example.org/{index}",
                license=licences[index % 3],
                file_path=f"data/documents/{document_id}.md",
                word_count=100 * (index + 1),
                first_indexed_version=VERSION,
            )
        )
        for offset in range(2):
            session.add(
                Chunk(
                    index_version=VERSION,
                    chunk_id=f"{document_id}::{offset}",
                    document_id=document_id,
                    faiss_position=index * 2 + offset,
                    section=f"Section {offset}",
                    section_role="medical:treatment",
                    token_count=120,
                    text=f"Body of chunk {offset} for document {index}.",
                )
            )
    session.commit()


@pytest.fixture()
def repository() -> CorpusDbRepository:
    return CorpusDbRepository(dialect="sqlite")


# ==========================================================================
# Schema rules the brief states
# ==========================================================================
def test_no_embedding_column_anywhere():
    """"No embeddings in Postgres." Vectors live in FAISS.

    Checked by column name across every table, because the way this rule gets
    broken is someone adding a convenient `vector` column rather than
    announcing a design change.
    """
    suspicious = {"embedding", "embeddings", "vector", "vectors", "dense", "vec"}
    offenders = []
    for name, table in Base.metadata.tables.items():
        for column in table.columns:
            if column.name.lower() in suspicious:
                offenders.append(f"{name}.{column.name}")
    assert not offenders, f"embedding-shaped columns found: {offenders}"


def test_document_stores_a_path_not_the_markdown():
    """"No full raw document text in Postgres." The files are the truth."""
    columns = {c.name for c in Document.__table__.columns}
    assert "file_path" in columns
    for forbidden in ("content", "body", "markdown", "raw", "text"):
        assert forbidden not in columns, (
            f"document.{forbidden} would be a second copy of the corpus"
        )


def test_chunk_text_is_present_and_that_is_deliberate():
    """The passage IS stored; the document is not.

    The dashboard shows the text a citation points at, and fetching that from
    a 221 MB JSON file per request is the thing this table exists to avoid.
    The distinction the brief draws is between a chunk and a whole document.
    """
    assert "text" in {c.name for c in Chunk.__table__.columns}


def test_chunk_primary_key_is_version_plus_chunk_id():
    """What makes staging a new index safe: two versions can coexist."""
    assert [c.name for c in Chunk.__table__.primary_key] == [
        "index_version",
        "chunk_id",
    ]


def test_faiss_position_is_unique_within_a_version():
    """Two chunks at one position would make the alignment check meaningless."""
    constraints = {
        c.name for c in Chunk.__table__.constraints if c.name
    }
    assert "uq_chunk_version_position" in constraints


def test_the_facet_indexes_the_brief_asks_for_exist():
    names = {index.name for index in Document.__table__.indexes}
    for required in (
        "ix_document_tier",
        "ix_document_cancer_type",
        "ix_document_license",
    ):
        assert required in names


def test_the_pipeline_cannot_reach_postgres():
    """`src/` must not import the service package.

    This is the structural guarantee behind "the pipeline reads index files
    only and never queries Postgres". It is not a convention to be remembered;
    it is checked.
    """
    import ast

    offenders: list[str] = []
    for path in (ROOT / "src").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for module in modules:
                if module == "service" or module.startswith("service."):
                    offenders.append(f"{path.name}: {module}")
                if "sqlalchemy" in module or "psycopg" in module:
                    offenders.append(f"{path.name}: {module}")
    assert not offenders, f"src/ reaches for the database: {offenders}"


def test_full_text_search_is_not_used_by_retrieval():
    """tsvector is for the dashboard's title box only."""
    for path in (ROOT / "src").glob("*.py"):
        source = path.read_text(encoding="utf-8").lower()
        for forbidden in ("tsvector", "tsquery", "plainto_tsquery"):
            assert forbidden not in source, (
                f"{path.name} mentions {forbidden}; Postgres full-text search "
                "must never be wired into retrieval"
            )


# ==========================================================================
# Reading
# ==========================================================================
def test_active_version_is_the_one_served(session, repository):
    make_documents(session)
    version = repository.active_version(session)
    assert version is not None
    assert version.version == VERSION


def test_no_active_version_returns_none(session, repository):
    assert repository.active_version(session) is None


def test_pagination_returns_one_page_and_the_full_total(session, repository):
    make_documents(session, count=40)
    page = repository.list_documents(session, page=1, page_size=10)
    assert len(page.items) == 10
    assert page.total == 40
    assert page.pages == 4


def test_pages_do_not_overlap_and_cover_everything(session, repository):
    make_documents(session, count=40)
    seen: list[str] = []
    for number in range(1, 5):
        page = repository.list_documents(session, page=number, page_size=10)
        seen.extend(item["document_id"] for item in page.items)
    assert len(seen) == 40
    assert len(set(seen)) == 40, "a document appeared on two pages"


def test_page_size_is_capped(session, repository):
    make_documents(session, count=40)
    page = repository.list_documents(session, page=1, page_size=10_000)
    assert page.page_size == MAX_PAGE_SIZE


def test_a_page_past_the_end_is_empty_not_an_error(session, repository):
    make_documents(session, count=5)
    page = repository.list_documents(session, page=99, page_size=25)
    assert page.items == []
    assert page.total == 5


def test_page_zero_is_clamped_rather_than_producing_a_negative_offset(
    session, repository
):
    make_documents(session, count=5)
    page = repository.list_documents(session, page=0, page_size=5)
    assert page.page == 1
    assert len(page.items) == 5


@pytest.mark.parametrize(
    "filters,expected_predicate",
    [
        (DocumentFilters(tier="patient_facing"), lambda row: row["source_tier"] == "patient_facing"),
        (DocumentFilters(cancer_type="breast"), lambda row: row["cancer_type"] == "breast"),
        (DocumentFilters(license="cc by"), lambda row: row["license"] == "cc by"),
        (DocumentFilters(source="clinicaltrials"), lambda row: row["source"] == "clinicaltrials"),
    ],
)
def test_each_facet_filter_narrows_correctly(
    session, repository, filters, expected_predicate
):
    make_documents(session, count=40)
    page = repository.list_documents(session, filters, page=1, page_size=MAX_PAGE_SIZE)
    assert page.items, "the fixture should produce matches for this filter"
    assert all(expected_predicate(row) for row in page.items)
    assert page.total == len(page.items)


def test_combined_filters_are_an_intersection(session, repository):
    make_documents(session, count=40)
    both = repository.list_documents(
        session,
        DocumentFilters(tier="clinical_reference", cancer_type="breast"),
        page=1,
        page_size=MAX_PAGE_SIZE,
    )
    tier_only = repository.list_documents(
        session, DocumentFilters(tier="clinical_reference"), page=1, page_size=MAX_PAGE_SIZE
    )
    assert both.total <= tier_only.total
    assert all(
        row["source_tier"] == "clinical_reference" and row["cancer_type"] == "breast"
        for row in both.items
    )


def test_a_filter_matching_nothing_returns_an_empty_page(session, repository):
    make_documents(session, count=10)
    page = repository.list_documents(
        session, DocumentFilters(tier="legal_reference"), page=1, page_size=25
    )
    assert page.items == []
    assert page.total == 0
    assert page.pages == 0


def test_title_search_on_sqlite_falls_back_to_like(session, repository):
    make_documents(session, count=40)
    page = repository.list_documents(
        session, DocumentFilters(search="breast"), page=1, page_size=MAX_PAGE_SIZE
    )
    assert page.items
    assert all("breast" in row["title"].lower() for row in page.items)


def test_title_search_is_case_insensitive(session, repository):
    make_documents(session, count=8)
    lower = repository.list_documents(session, DocumentFilters(search="breast"))
    upper = repository.list_documents(session, DocumentFilters(search="BREAST"))
    assert lower.total == upper.total > 0


def test_count_and_page_are_timed_separately(session, repository):
    """The two halves have different costs; one number would hide which."""
    make_documents(session, count=40)
    page = repository.list_documents(session, page=1, page_size=10)
    assert page.query_ms >= 0.0
    assert page.count_ms >= 0.0


def test_document_detail_carries_its_chunk_count_and_section_outline(
    session, repository
):
    make_documents(session, count=5)
    detail = repository.get_document(session, "clinical_reference/doc000", VERSION)
    assert detail is not None
    assert detail["chunks"] == 2
    # Deduplicated in order: the outline, not one entry per chunk.
    assert detail["sections"] == ["Section 0", "Section 1"]


def test_a_missing_document_is_none_not_an_exception(session, repository):
    make_documents(session, count=3)
    assert repository.get_document(session, "nope/missing", VERSION) is None


def test_chunk_queries_are_scoped_to_the_index_version(session, repository):
    """The bug this prevents: mixing two corpora into one that looks like a
    corpus."""
    make_documents(session, count=3)
    session.add(
        IndexVersion(version=OTHER_VERSION, built_at=datetime.now(UTC), is_active=False)
    )
    session.add(
        Chunk(
            index_version=OTHER_VERSION,
            chunk_id="clinical_reference/doc000::0",
            document_id="clinical_reference/doc000",
            faiss_position=0,
            section="A different build",
            token_count=10,
            text="Text from the other index version.",
        )
    )
    session.commit()

    page = repository.list_chunks(session, "clinical_reference/doc000", VERSION)
    assert page.total == 2
    assert all("different build" not in row["section"] for row in page.items)

    other = repository.list_chunks(session, "clinical_reference/doc000", OTHER_VERSION)
    assert other.total == 1


def test_chunks_are_returned_in_document_order(session, repository):
    make_documents(session, count=4)
    page = repository.list_chunks(session, "clinical_reference/doc003", VERSION)
    positions = [row["faiss_position"] for row in page.items]
    assert positions == sorted(positions)


def test_get_chunk_requires_the_matching_version(session, repository):
    make_documents(session, count=2)
    found = repository.get_chunk(session, "clinical_reference/doc000::0", VERSION)
    assert found is not None
    assert repository.get_chunk(
        session, "clinical_reference/doc000::0", OTHER_VERSION
    ) is None


def test_facets_report_counts_not_combinations(session, repository):
    make_documents(session, count=40)
    facets = repository.facets(session)
    assert {"tiers", "cancer_types", "licenses", "sources"} <= set(facets)
    # The tier counts must sum to the document total - if the query had
    # cross-joined the groupings they would sum to something larger.
    assert sum(row["documents"] for row in facets["tiers"]) == 40
    # Nulls are excluded rather than reported as a facet value of None.
    assert all(row["value"] is not None for rows in facets.values() for row in rows)


def test_stats_counts_only_the_requested_version(session, repository):
    make_documents(session, count=6)
    stats = repository.stats(session, VERSION)
    assert stats["documents"] == 6
    assert stats["chunks"] == 12
    assert stats["index_version"] == VERSION
    assert sum(tier["documents"] for tier in stats["tiers"]) == 6


def test_fetch_runs_are_newest_first(session, repository):
    make_documents(session, count=2)
    for index, tier in enumerate(["patient_facing", "clinical_trials"]):
        session.add(
            FetchRun(
                tier=tier,
                source="demo",
                finished_at=datetime(2026, 11, index + 1, tzinfo=UTC),
                fetched=10,
                skipped=1,
                errors=0,
            )
        )
    session.commit()
    runs = repository.fetch_runs(session)
    assert [run["tier"] for run in runs] == ["clinical_trials", "patient_facing"]


# ==========================================================================
# Activation and staging
# ==========================================================================
def test_two_versions_can_coexist_so_a_build_can_be_staged(session):
    make_documents(session, count=2)
    session.add(
        IndexVersion(
            version=OTHER_VERSION,
            built_at=datetime.now(UTC),
            doc_count=2,
            chunk_count=4,
            is_active=False,
        )
    )
    for position in range(4):
        session.add(
            Chunk(
                index_version=OTHER_VERSION,
                chunk_id=f"staged/doc::{position}",
                document_id="staged/doc",
                faiss_position=position,
                section="Staged",
                token_count=10,
                text="Staged text.",
            )
        )
    session.commit()

    assert session.scalar(
        select(func.count()).select_from(Chunk).where(Chunk.index_version == VERSION)
    ) == 4
    assert session.scalar(
        select(func.count())
        .select_from(Chunk)
        .where(Chunk.index_version == OTHER_VERSION)
    ) == 4


def test_the_statistics_column_exists_for_precomputed_stats(session):
    """`/corpus/stats` reads one row instead of joining 85,153 chunks.

    Measured: the join was 51 ms in the database and ~68 ms end to end, the
    slowest query on the Corpus page by a factor of seven, for a value that
    cannot change once the version is built.
    """
    assert "statistics" in {c.name for c in IndexVersion.__table__.columns}


# ==========================================================================
# The loader's verification
# ==========================================================================
def test_verification_refuses_on_a_count_mismatch(tmp_path, monkeypatch):
    """The cheap check, and the one that catches a truncated index."""
    import numpy as np

    import faiss

    from scripts.load_corpus_to_db import verify_alignment

    index = faiss.IndexFlatIP(8)
    vectors = np.eye(4, 8, dtype=np.float32)
    index.add(vectors)
    path = tmp_path / "faiss.index"
    faiss.write_index(index, str(path))

    import src.config as src_config

    monkeypatch.setattr(
        src_config.CONFIG.__class__, "faiss_index_path",
        property(lambda self: path), raising=False,
    )

    # Five chunks, four vectors.
    chunks = [_fake_chunk(i) for i in range(5)]
    report = verify_alignment(chunks, sample=4)
    assert report["ok"] is False
    assert report["reason"] == "count_mismatch"


def test_verification_reports_a_missing_index(tmp_path, monkeypatch):
    from scripts.load_corpus_to_db import verify_alignment

    import src.config as src_config

    monkeypatch.setattr(
        src_config.CONFIG.__class__, "faiss_index_path",
        property(lambda self: tmp_path / "absent.index"), raising=False,
    )
    report = verify_alignment([_fake_chunk(0)], sample=1)
    assert report["ok"] is False
    assert report["reason"] == "faiss_index_missing"


def test_duplicate_vectors_are_counted_not_failed(tmp_path, monkeypatch):
    """The check that was wrong the first time.

    Three chunks with identical text embed to one vector. A self-search cannot
    say which position you asked for, and the first version of this check
    treated that as a misalignment - it failed on a healthy index, reporting
    "position 4808 returned 4740 at score 1.0". Score 1.0 was the tell.
    """
    import numpy as np

    import faiss

    from scripts.load_corpus_to_db import verify_alignment

    index = faiss.IndexFlatIP(4)
    # Positions 0, 1, 2 all hold the same vector.
    vectors = np.array(
        [[1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype=np.float32
    )
    index.add(vectors)
    path = tmp_path / "faiss.index"
    faiss.write_index(index, str(path))

    import src.config as src_config

    monkeypatch.setattr(
        src_config.CONFIG.__class__, "faiss_index_path",
        property(lambda self: path), raising=False,
    )

    chunks = [_fake_chunk(i) for i in range(4)]
    report = verify_alignment(chunks, sample=4)

    # It did not fail, and it said how many duplicates it saw.
    assert report.get("reason") != "self_search_mismatch"
    assert report["duplicate_vector_positions_in_sample"] >= 2
    assert report["weak_self_scores"] == []


def _fake_chunk(index: int):
    from src.chunking import Chunk as PipelineChunk

    return PipelineChunk(
        chunk_id=f"t/doc::{index}",
        document_id="t/doc",
        source_tier="t",
        title="T",
        section="S",
        text=f"text {index}",
        doc_path="",
        token_count=5,
    )


# ==========================================================================
# Postgres only
# ==========================================================================
POSTGRES_URL = "postgresql+psycopg://console:devpassword@127.0.0.1:5432/clinicalrag"


@pytest.fixture()
def pg_session():
    engine = create_engine(POSTGRES_URL, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as connection:
            connection.close()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Postgres not reachable: {type(exc).__name__}")
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.mark.integration
def test_the_gin_index_exists_on_postgres(pg_session):
    names = {
        row[0]
        for row in pg_session.execute(
            select(func.cast(func.unnest([1]), type_=None))
        ).all()
    } if False else {
        index["name"] for index in inspect(pg_session.get_bind()).get_indexes("document")
    }
    assert "ix_document_title_gin" in names


@pytest.mark.integration
def test_the_real_projection_is_loaded_and_active(pg_session):
    repository = CorpusDbRepository(dialect="postgresql")
    version = repository.active_version(pg_session)
    assert version is not None, "run scripts/load_corpus_to_db.py"
    assert version.doc_count >= 4000, (
        "the brief's pagination and filtering test is at 4,000+ documents"
    )
    assert version.verification and version.verification.get("ok") is True


@pytest.mark.integration
def test_postgres_title_search_uses_plainto_tsquery(pg_session):
    """Prose with spaces must not raise.

    `to_tsquery` raises a syntax error on "breast cancer treatment", and a
    search box that 500s on a space is not a search box.
    """
    repository = CorpusDbRepository(dialect="postgresql")
    page = repository.list_documents(
        pg_session,
        DocumentFilters(search="breast cancer treatment"),
        page=1,
        page_size=5,
    )
    assert page.total >= 0  # the point is that it did not raise
    page = repository.list_documents(
        pg_session, DocumentFilters(search="a & | ! ( )"), page=1, page_size=5
    )
    assert page.total >= 0


@pytest.mark.integration
def test_filtering_4000_documents_stays_under_50ms(pg_session):
    """The brief asks for pagination and filtering at 4,000+ documents.

    Asserted loosely and on the SERVER-side figures the repository reports,
    not on end-to-end wall time, because this runs on a developer laptop
    alongside whatever else is on it. The measured numbers are in
    evaluation/results/corpus_db_latency.json; this test is a guard against a
    regression of a different order, not a benchmark.
    """
    repository = CorpusDbRepository(dialect="postgresql")
    page = repository.list_documents(
        pg_session, DocumentFilters(tier="clinical_trials"), page=1, page_size=25
    )
    assert page.total > 0
    assert page.query_ms < 50.0, f"page query took {page.query_ms} ms"
    assert page.count_ms < 50.0, f"count took {page.count_ms} ms"


@pytest.mark.integration
def test_deep_pagination_still_returns_a_full_page(pg_session):
    repository = CorpusDbRepository(dialect="postgresql")
    first = repository.list_documents(pg_session, page=1, page_size=25)
    last_page = max(1, first.total // 25)
    deep = repository.list_documents(pg_session, page=last_page, page_size=25)
    assert deep.items
    assert {row["document_id"] for row in deep.items} != {
        row["document_id"] for row in first.items
    }
