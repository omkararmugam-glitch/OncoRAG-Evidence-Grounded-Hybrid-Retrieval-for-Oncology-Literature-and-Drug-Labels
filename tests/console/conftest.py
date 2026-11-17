"""
Fixtures for the service tests.

TWO KINDS OF TEST, AND THEY NEED DIFFERENT FIXTURES.

Most tests are about the HTTP layer: validation, auth, pagination, error
envelopes, cache keying, rate limits, overload. Those use a FAKE pipeline, so
they run in milliseconds and do not need 2.4 GB of models or a built index.
A real pipeline there would make the suite too slow to run on every change,
which is the same as not having it.

The parity tests are about the opposite: that the API does not alter what the
pipeline produces. Those MUST use the real pipeline and the real index, and
they are marked `integration` so they can be selected or skipped explicitly.
Faking anything in a parity test would make it vacuous.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

# Settings are read at import time and frozen, so the environment has to be
# arranged before anything imports service.core.config. Tests get an isolated
# SQLite file, no Redis, and no tokens unless a test asks for them.
os.environ.setdefault("CONSOLE_ENVIRONMENT", "development")
os.environ.setdefault("CONSOLE_LOG_FORMAT", "console")
os.environ.setdefault("CONSOLE_LOG_LEVEL", "WARNING")
os.environ.setdefault("CONSOLE_RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("CONSOLE_RETENTION_JOB_ENABLED", "false")
os.environ.setdefault("CONSOLE_CACHE_ENABLED", "false")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: needs the real pipeline, models and a built index",
    )


# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------
@dataclass
class FakeChunk:
    chunk_id: str
    document_id: str = "clinical_reference/fake_doc"
    source_tier: str = "clinical_reference"
    title: str = "Fake Document"
    section: str = "Indications and Usage"
    text: str = "The documentation states an indication for a fake condition."
    doc_path: str = "data/documents/clinical_reference/fake_doc.md"
    token_count: int = 42
    source_url: str = "https://example.org/fake"
    indexed_text: str = "Fake Document. Indications and Usage. The documentation states..."
    section_role: str = "medical:indications"

    def for_indexing(self) -> str:
        return self.indexed_text or self.text


@dataclass
class FakeRetrieved:
    chunk: FakeChunk
    score: float
    method: str = "hybrid+rerank"
    vector_score: float | None = 0.72
    bm25_score: float | None = 11.4
    rrf_score: float | None = 0.0325
    rerank_score: float | None = 8.1
    rerank_base_score: float | None = 8.1
    rerank_boost: float = 0.0
    ranks: dict[str, int] | None = field(default_factory=lambda: {"vector": 1, "bm25": 2})


@dataclass
class FakeBlock:
    number: int
    chunk_id: str
    document_id: str
    title: str
    section: str
    source_tier: str
    doc_path: str
    text: str
    score: float
    source_url: str = "https://example.org/fake"
    sub_questions: list[str] = field(default_factory=list)


@dataclass
class FakeContext:
    blocks: list[FakeBlock]
    text: str = "[1] fake context"

    @property
    def is_empty(self) -> bool:
        return not self.blocks


@dataclass
class FakeCitation:
    number: int


@dataclass
class FakeCitationReport:
    cited: list[FakeCitation]
    uncited_blocks: list[FakeBlock]
    invalid_numbers: list[int]
    has_any_citation: bool

    @property
    def is_clean(self) -> bool:
        return not self.invalid_numbers


@dataclass
class FakeAnswer:
    """Stands in for RAGAnswer, with the same fields the adapter reads."""

    question: str
    answer: str
    retrieved: list[FakeRetrieved]
    context: FakeContext
    citations: FakeCitationReport | None
    provider: str = "fake"
    model: str = "fake-model"
    generated: bool = True
    error: str | None = None
    gate_score: float | None = 8.1
    sections_included: list[str] = field(default_factory=lambda: ["clinical_reference"])
    tier_scores: dict[str, float] = field(default_factory=lambda: {"clinical_reference": 8.1})
    rejected_tiers: dict[str, float] = field(default_factory=dict)
    disclaimers_added: list[str] = field(default_factory=list)
    decomposition: Any = None
    sub_retrievals: list[Any] = field(default_factory=list)
    chunk_sources: dict[str, list[str]] = field(default_factory=dict)
    factor_combination_blocks: dict[int, list[str]] = field(default_factory=dict)
    factor_check: dict | None = None
    timings: dict[str, float] = field(
        default_factory=lambda: {"retrieval_ms": 120.0, "generation_ms": 900.0}
    )

    # The additive properties the API relies on, with the same semantics as
    # the real ones. Duplicated here rather than imported so that a change to
    # the real definition shows up as a parity failure rather than being
    # silently mirrored.
    @property
    def refused_by(self) -> str:
        if self.error == "relevance_gate":
            return "gate"
        marker = "does not contain enough information to answer"
        if marker in (self.answer or "").lower():
            return "llm"
        return "none"

    @property
    def refused(self) -> bool:
        return self.refused_by != "none"


ANSWER_TEXT = """## Clinical Reference (PDQ Health Professional Version)
The documentation states an indication for a fake condition [1].

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to."""


def make_fake_answer(question: str = "What does the label state?", **overrides) -> FakeAnswer:
    chunk = FakeChunk(chunk_id="clinical_reference/fake_doc::0")
    block = FakeBlock(
        number=1,
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        title=chunk.title,
        section=chunk.section,
        source_tier=chunk.source_tier,
        doc_path=chunk.doc_path,
        text=chunk.text,
        score=8.1,
    )
    defaults: dict[str, Any] = {
        "question": question,
        "answer": ANSWER_TEXT,
        "retrieved": [FakeRetrieved(chunk=chunk, score=8.1)],
        "context": FakeContext(blocks=[block]),
        "citations": FakeCitationReport(
            cited=[FakeCitation(number=1)],
            uncited_blocks=[],
            invalid_numbers=[],
            has_any_citation=True,
        ),
    }
    defaults.update(overrides)
    return FakeAnswer(**defaults)


class FakePipeline:
    """A pipeline whose `answer` is whatever the test needs it to be."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.self_correct_flags: list[bool | None] = []
        self.next_answer: FakeAnswer | None = None
        self.raise_on_answer: Exception | None = None

    def answer(self, question: str, self_correct: bool | None = None) -> FakeAnswer:
        self.calls.append(question)
        self.self_correct_flags.append(self_correct)
        if self.raise_on_answer is not None:
            raise self.raise_on_answer
        return self.next_answer or make_fake_answer(question)


class FakeVectorIndex:
    def __init__(self, chunks: list[FakeChunk]) -> None:
        self.chunks = chunks

    def __len__(self) -> int:
        return len(self.chunks)


class FakeRetriever:
    def __init__(self, chunks: list[FakeChunk]) -> None:
        self.vector_index = FakeVectorIndex(chunks)
        self.chunk_count = len(chunks)

    def retrieve(self, query: str, method: str = "hybrid_rerank", top_k: int | None = None):
        return [
            FakeRetrieved(chunk=chunk, score=8.1 - index, method=method)
            for index, chunk in enumerate(self.vector_index.chunks[: top_k or 5])
        ]

    def retrieve_hybrid(
        self,
        query: str,
        top_k: int | None = None,
        use_reranker: bool | None = None,
        stage_timings: dict[str, float] | None = None,
        **_kwargs,
    ):
        if stage_timings is not None:
            stage_timings.update(
                {"dense_ms": 10.0, "bm25_ms": 20.0, "rrf_ms": 0.1, "rerank_ms": 80.0}
            )
        return self.retrieve(query, "hybrid+rerank" if use_reranker else "hybrid", top_k)


@pytest.fixture()
def fake_chunks() -> list[FakeChunk]:
    return [
        FakeChunk(
            chunk_id=f"clinical_reference/fake_doc::{index}",
            section=f"Section {index}",
            text=f"Fake chunk {index} about breast cancer treatment options.",
        )
        for index in range(6)
    ] + [
        FakeChunk(
            chunk_id="patient_facing/other_doc::0",
            document_id="patient_facing/other_doc",
            source_tier="patient_facing",
            title="Other Document",
            section="What is it?",
            text="A plain-language description of a fake condition.",
        )
    ]


@pytest.fixture()
def client(fake_chunks, tmp_path, monkeypatch):
    """A TestClient with the pipeline, cache and corpus faked.

    The lifespan handler is bypassed, because it loads real models. The state
    it would have built is constructed here from fakes instead, which is what
    makes these tests fast enough to run on every change.
    """
    from fastapi.testclient import TestClient

    import service.state as state_module
    from service.core.cache import AnswerCache
    from service.core.config import Settings
    from service.core.config import get_settings as real_get_settings
    from service.core.executor import BoundedExecutor
    from service.db import session as db_session
    from service.main import create_app
    from service.repositories.corpus import CorpusRepository
    from service.services.pipeline import MANAGER, PipelineState

    settings = Settings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{tmp_path / 'test.db'}",
        cache_enabled=False,
        rate_limit_enabled=False,
        retention_job_enabled=False,
        max_concurrency=2,
        queue_max=4,
    )
    monkeypatch.setattr("service.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("service.main.get_settings", lambda: settings)
    monkeypatch.setattr("service.api.v1.health.get_settings", lambda: settings)
    monkeypatch.setattr("service.repositories.logs.get_settings", lambda: settings)

    db_session.init_engine(settings)

    pipeline = FakePipeline()
    retriever = FakeRetriever(fake_chunks)
    pipeline_state = PipelineState(
        pipeline=pipeline,
        retriever=retriever,
        index_version="testindex000001",
        documents=2,
        chunks=len(fake_chunks),
        config_hash="cfg0000000000000",
        prompt_hash="prm0000000000000",
        provider_name="fake",
        model_name="fake-model",
        llm_available=True,
        loaded_at=0.0,
        index_dir=str(tmp_path / "indexes"),
    )
    monkeypatch.setattr(MANAGER, "_state", pipeline_state, raising=False)
    monkeypatch.setattr(MANAGER, "_models_warm", True, raising=False)

    state_module._executor = BoundedExecutor(settings)
    state_module._cache = AnswerCache(settings)
    state_module._corpus = CorpusRepository(
        chunks=fake_chunks,
        manifest_dir=tmp_path / "manifests",
        index_dir=tmp_path / "indexes",
    )
    state_module._started_at = 1.0

    app = create_app()
    # FastAPI resolves `Depends(get_settings)` against the function OBJECT
    # captured at import time, so monkeypatching the module attribute does not
    # reach a handler's dependency. `dependency_overrides` is the supported
    # way, and it is what makes the auth tests able to configure tokens.
    app.dependency_overrides[real_get_settings] = lambda: settings
    # `with TestClient(...)` would run the lifespan handler and load real
    # models; constructing it directly does not.
    test_client = TestClient(app, raise_server_exceptions=False)
    test_client.fake_pipeline = pipeline  # type: ignore[attr-defined]
    test_client.fake_state = pipeline_state  # type: ignore[attr-defined]
    test_client.settings = settings  # type: ignore[attr-defined]
    yield test_client

    state_module.shutdown_state()
    db_session.dispose()
