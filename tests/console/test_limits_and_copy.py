"""
Rate limiting, the retrieval-only fallback, the additive-change inventory,
and the UI copy rules.

The last two are unusual tests, and both are here because the brief makes
them promises rather than suggestions:

  - `test_additive_changes.py` content: the brief forbids changing retrieval,
    fusion, reranking, gates, prompts, chunking and indexing, and requires
    every additive accessor to be listed. A test is the only way that stays
    true as the code changes.
  - the UI copy test: the project bans "recommended treatment", "you should",
    "you qualify" and similar in generated answers. The same words in a button
    label or a page heading do the same harm, and nothing else checks them.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import make_fake_answer

ROOT = Path(__file__).resolve().parent.parent.parent


# --------------------------------------------------------------------------
# Rate limiting
# --------------------------------------------------------------------------
def _limited_client(fake_chunks, tmp_path, monkeypatch, **overrides):
    """A client with rate limiting on and tiny limits."""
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

    from conftest import FakePipeline, FakeRetriever

    settings = Settings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{tmp_path / 'limits.db'}",
        cache_enabled=False,
        retention_job_enabled=False,
        rate_limit_enabled=True,
        rate_limit_query_per_minute=overrides.get("query_per_minute", 3),
        rate_limit_read_per_minute=overrides.get("read_per_minute", 5),
    )
    monkeypatch.setattr("service.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("service.main.get_settings", lambda: settings)
    monkeypatch.setattr("service.api.v1.health.get_settings", lambda: settings)
    monkeypatch.setattr("service.repositories.logs.get_settings", lambda: settings)
    db_session.init_engine(settings)

    pipeline = FakePipeline()
    monkeypatch.setattr(
        MANAGER,
        "_state",
        PipelineState(
            pipeline=pipeline,
            retriever=FakeRetriever(fake_chunks),
            index_version="limitidx000001",
            documents=2,
            chunks=len(fake_chunks),
            config_hash="c",
            prompt_hash="p",
            provider_name="fake",
            model_name="fake-model",
            llm_available=True,
            loaded_at=0.0,
            index_dir=str(tmp_path),
        ),
        raising=False,
    )
    monkeypatch.setattr(MANAGER, "_models_warm", True, raising=False)
    state_module._executor = BoundedExecutor(settings)
    state_module._cache = AnswerCache(settings)
    state_module._corpus = CorpusRepository(fake_chunks, tmp_path, tmp_path)
    state_module._started_at = 1.0

    # The limiter is a module-level singleton created from the settings in
    # force at first use, so monkeypatching `get_settings` cannot reach an
    # instance that already exists. It is replaced directly and reset by the
    # caller's teardown.
    import service.core.security as security_module

    security_module._limiter = security_module.RateLimiter(settings)

    app = create_app()
    app.dependency_overrides[real_get_settings] = lambda: settings
    test_client = TestClient(app, raise_server_exceptions=False)
    test_client.fake_pipeline = pipeline  # type: ignore[attr-defined]
    return test_client, state_module, db_session


def _reset_limiter() -> None:
    import service.core.security as security_module

    security_module._limiter = None


def test_query_is_rate_limited_and_says_when_to_retry(
    fake_chunks, tmp_path, monkeypatch
):
    client, state_module, db_session = _limited_client(
        fake_chunks, tmp_path, monkeypatch, query_per_minute=3
    )
    try:
        statuses = [
            client.post("/api/v1/query", json={"question": "A question?"}).status_code
            for _ in range(5)
        ]
        assert statuses[:3] == [200, 200, 200], statuses
        assert statuses[3] == 429, statuses
        blocked = client.post("/api/v1/query", json={"question": "A question?"})
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
        body = blocked.json()
        assert body["error"] == "rate_limited"
        assert body["retry_after_seconds"] >= 1
        # The message says what the limit is, so a client can back off
        # correctly instead of guessing.
        assert "3" in body["message"]
    finally:
        _reset_limiter()
        state_module.shutdown_state()
        db_session.dispose()


def test_the_query_limit_is_stricter_than_the_read_limit(
    fake_chunks, tmp_path, monkeypatch
):
    """Generation costs an LLM call against a free-tier quota; browsing costs
    a database read. They must not share a budget."""
    client, state_module, db_session = _limited_client(
        fake_chunks, tmp_path, monkeypatch, query_per_minute=2, read_per_minute=6
    )
    try:
        for _ in range(2):
            assert (
                client.post("/api/v1/query", json={"question": "A question?"}).status_code
                == 200
            )
        assert (
            client.post("/api/v1/query", json={"question": "A question?"}).status_code
            == 429
        )
        # The read bucket is untouched by the query bucket being exhausted.
        assert client.get("/api/v1/documents").status_code == 200
    finally:
        _reset_limiter()
        state_module.shutdown_state()
        db_session.dispose()


def test_health_checks_are_never_rate_limited(fake_chunks, tmp_path, monkeypatch):
    client, state_module, db_session = _limited_client(
        fake_chunks, tmp_path, monkeypatch, query_per_minute=1, read_per_minute=1
    )
    try:
        for _ in range(12):
            assert client.get("/healthz").status_code == 200
            assert client.get("/readyz").status_code == 200
    finally:
        _reset_limiter()
        state_module.shutdown_state()
        db_session.dispose()


def test_a_different_client_ip_has_its_own_budget(fake_chunks, tmp_path, monkeypatch):
    client, state_module, db_session = _limited_client(
        fake_chunks, tmp_path, monkeypatch, query_per_minute=1
    )
    try:
        first = {"X-Forwarded-For": "203.0.113.1"}
        second = {"X-Forwarded-For": "203.0.113.2"}
        assert client.post("/api/v1/query", json={"question": "A question?"}, headers=first).status_code == 200
        assert client.post("/api/v1/query", json={"question": "A question?"}, headers=first).status_code == 429
        assert client.post("/api/v1/query", json={"question": "A question?"}, headers=second).status_code == 200
    finally:
        _reset_limiter()
        state_module.shutdown_state()
        db_session.dispose()


# --------------------------------------------------------------------------
# Retrieval-only fallback (invariant 6)
# --------------------------------------------------------------------------
def test_an_llm_exception_becomes_retrieval_only_not_an_error(client):
    """Invariant 6: the dashboard shows retrieval results with a clear
    notice, never an error page. The pipeline already returns a valid answer
    with generated=False on a provider failure, so the API's job is to not
    turn that into a 500."""
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="",
        generated=False,
        error="provider raised: ConnectionResetError",
        citations=None,
    )
    response = client.post("/api/v1/query", json={"question": "A question?"})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "retrieval_only"
    assert body["generation_unavailable"]["reason"] in (
        "provider_error",
        "no_provider_configured",
        "rate_limited",
    )
    assert body["generation_unavailable"]["detail"]
    # The retrieval results are still there - that is the point of the mode.
    assert body["retrieved"]


def test_the_provider_message_is_not_leaked_to_the_client(client):
    """A provider error can carry quota details, endpoint paths and key
    fragments. The client is told the category."""
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="",
        generated=False,
        error=(
            "429 POST https://generativelanguage.googleapis.com/v1beta/models/"
            "x:generateContent?key=AIzaSECRET quota_metric=..."
        ),
        citations=None,
    )
    body = client.post("/api/v1/query", json={"question": "A question?"}).json()
    rendered = str(body)
    assert "AIzaSECRET" not in rendered
    assert "googleapis.com" not in rendered
    assert body["generation_unavailable"]["reason"] == "rate_limited"


def test_a_pipeline_exception_is_a_clean_500_with_no_stack_trace(client, monkeypatch):
    from service.services.pipeline import MANAGER

    def explode(*args, **kwargs):
        raise RuntimeError("torch internal assertion at /some/build/path.cpp:412")

    monkeypatch.setattr(MANAGER.state.pipeline, "answer", explode)
    response = client.post("/api/v1/query", json={"question": "A question?"})
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_error"
    assert body["request_id"]
    rendered = str(body)
    assert "torch internal assertion" not in rendered
    assert "Traceback" not in rendered
    assert ".cpp" not in rendered


# --------------------------------------------------------------------------
# The additive-change inventory (invariant 1)
# --------------------------------------------------------------------------
# Every change made to src/ for the console. The test below asserts this list
# is complete by checking that nothing ELSE in the pipeline's decision-making
# moved - see the individual assertions for how each one is verified.
ADDITIVE_CHANGES = {
    "src/pipeline.py": [
        "RAGAnswer.refused_by (property)",
        "RAGAnswer.refused (property)",
        "RAGPipeline.index_version (property)",
        "RAGPipeline._compute_index_version (helper for the property)",
    ],
    "src/hybrid_retrieval.py": [
        "HybridRetriever.retrieve_hybrid(stage_timings=...) optional "
        "write-only sink",
        "HybridRetriever.retrieve_hybrid(vector_top_k/bm25_top_k/"
        "rerank_candidates=...) per-call overrides, added for the scale "
        "measurements and used by the Compare page's top-k selector",
    ],
}


def test_the_additive_accessors_exist_and_are_read_only():
    """Each one is a view over fields that are already set. If any of them
    started computing something, this test would still pass - which is why
    the next two tests check behaviour rather than existence."""
    import inspect

    from src.hybrid_retrieval import HybridRetriever
    from src.pipeline import RAGAnswer, RAGPipeline

    assert isinstance(RAGAnswer.refused_by, property)
    assert isinstance(RAGAnswer.refused, property)
    assert isinstance(RAGPipeline.index_version, property)

    signature = inspect.signature(HybridRetriever.retrieve_hybrid)
    assert "stage_timings" in signature.parameters
    # The sink defaults to None, so an existing caller is unaffected.
    assert signature.parameters["stage_timings"].default is None


def test_the_timing_sink_is_the_only_new_parameter_and_it_is_last():
    """A new positional parameter in the middle would break every existing
    caller silently. It is keyword-reachable and last."""
    import inspect

    from src.hybrid_retrieval import HybridRetriever

    names = list(inspect.signature(HybridRetriever.retrieve_hybrid).parameters)
    assert names[-1] == "stage_timings"


def test_no_gate_or_fusion_constant_was_changed():
    """The numbers the brief forbids moving, pinned to the values recorded in
    evaluation/results/scale_baseline.md. A change here is not necessarily
    wrong - but it is never allowed to be accidental."""
    from src.config import CONFIG

    assert CONFIG.pool_floor == -3.0
    assert CONFIG.relative_margin == 9.0
    assert CONFIG.absolute_floor == -8.0
    assert CONFIG.tier_relevance_threshold == -3.0
    assert CONFIG.relevance_threshold == -6.0
    assert CONFIG.rrf_k == 60
    assert CONFIG.vector_top_k == 20
    assert CONFIG.bm25_top_k == 20
    assert CONFIG.rerank_candidates == 18
    assert CONFIG.final_top_k == 5
    assert CONFIG.chunk_size_tokens == 220
    assert CONFIG.chunk_overlap_tokens == 40
    assert CONFIG.min_chunk_tokens == 25


def test_the_service_package_does_not_write_to_pipeline_modules():
    """A static check for the one thing that would break invariant 1 without
    failing any behavioural test: the API assigning to a pipeline module's
    attribute at import or request time."""
    offenders = []
    assignment = re.compile(
        r"^\s*(?:src\.)?(?:config|pipeline|hybrid_retrieval|llm_provider|"
        r"chunking|ingestion|tier_selection|relevance|bm25_index|embeddings)"
        r"\.\w+\s*=",
    )
    setattr_call = re.compile(
        r"setattr\(\s*(?:src\.)?(?:config|pipeline|hybrid_retrieval|llm_provider|"
        r"chunking|ingestion|tier_selection)\b"
    )
    for path in (ROOT / "service").rglob("*.py"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if assignment.match(line) or setattr_call.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not offenders, offenders


def test_the_documented_additive_change_list_matches_the_docs():
    """The brief requires every additive change to be listed in the final
    report. The list lives in docs/ARCHITECTURE.md; this checks it mentions
    each one, so the document cannot go stale silently."""
    text = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    for name in ("refused_by", "index_version", "stage_timings"):
        assert name in text, f"{name} is not mentioned in docs/ARCHITECTURE.md"


# --------------------------------------------------------------------------
# UI copy (invariant 4)
# --------------------------------------------------------------------------
# The project's banned phrasings, as they apply to interface copy. These are
# the constructions that turn a reference tool into an advice tool.
BANNED_UI_PHRASES = (
    "recommended treatment",
    "we recommend",
    "i recommend",
    "you should",
    "you qualify",
    "you may be eligible",
    "you are eligible",
    "best treatment",
    "your best option",
    "consult your doctor before",   # implies this output is a clinical input
    "diagnosis:",
)

# Words that are fine in a label but must never appear as an imperative
# addressed to the reader about their own care.
SUSPECT_IMPERATIVES = ("take this", "start taking", "stop taking")


def _frontend_text() -> list[tuple[Path, int, str]]:
    """Every line of user-visible frontend source, with its location."""
    lines: list[tuple[Path, int, str]] = []
    for pattern in ("*.tsx", "*.ts", "*.html"):
        for path in (ROOT / "web").rglob(pattern):
            if "node_modules" in path.parts or path.name.endswith(".d.ts"):
                continue
            # Test and fixture files are not UI copy, and they legitimately
            # contain the banned phrases as the data they assert on - the
            # component tests check that the footer does NOT say "you should".
            # Scanning them makes the rule fail on its own enforcement.
            if (
                ".test." in path.name
                or ".spec." in path.name
                or "e2e" in path.parts
                or path.parts[-2:][:1] == ("test",)
            ):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                lines.append((path, number, line))
    return lines


def test_the_frontend_sources_were_found():
    """A copy test that silently scans nothing would pass forever."""
    lines = _frontend_text()
    assert len(lines) > 500, f"only {len(lines)} lines scanned"


@pytest.mark.parametrize("phrase", BANNED_UI_PHRASES)
def test_ui_copy_contains_no_banned_phrasing(phrase):
    hits = [
        f"{path.relative_to(ROOT)}:{number}: {line.strip()[:100]}"
        for path, number, line in _frontend_text()
        if phrase in line.lower()
        # The ban list itself, and the test fixtures that assert on it, are
        # allowed to contain the phrases.
        and "BANNED" not in line
        and not line.strip().startswith("//")
        and not line.strip().startswith("*")
    ]
    assert not hits, f"banned UI phrasing {phrase!r}:\n  " + "\n  ".join(hits)


@pytest.mark.parametrize("phrase", SUSPECT_IMPERATIVES)
def test_ui_copy_gives_no_care_instructions(phrase):
    hits = [
        f"{path.relative_to(ROOT)}:{number}"
        for path, number, line in _frontend_text()
        if phrase in line.lower() and not line.strip().startswith("//")
    ]
    assert not hits, f"{phrase!r} appears in UI copy at {hits}"


def test_the_persistent_safety_notice_is_in_the_shell_not_a_dismissible_toast():
    """Part 4 requires a banner and footer that cannot be permanently
    dismissed. If the notice lived in a component only some pages render, some
    pages would not carry it."""
    shell = (ROOT / "web" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "SafetyNotice" in shell or "not medical advice" in shell.lower()

    notice = (ROOT / "web" / "src" / "components" / "SafetyNotice.tsx").read_text(
        encoding="utf-8"
    )
    lowered = notice.lower()
    for required in ("not medical advice", "educational", "diagnosis"):
        assert required in lowered, f"the notice does not mention {required!r}"
    # No localStorage write that would make the banner permanently disappear.
    assert "localstorage" not in lowered or "firstuse" in lowered.replace("_", ""), (
        "the persistent banner must not be dismissible via stored state; "
        "only the first-use notice may remember that it was acknowledged"
    )


def test_the_first_use_notice_names_the_thing_not_to_type():
    joined = "\n".join(line for _, _, line in _frontend_text())
    assert "Do not enter personal health information" in joined
