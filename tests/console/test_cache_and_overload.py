"""
Cache keying and invalidation, and the overload path.

The cache tests are mostly about what must NOT be cached. A cache that stores
the wrong thing is worse than no cache, because the wrongness is invisible:
the answer looks fine, and nobody notices it describes a corpus that no longer
exists or an LLM failure that has since cleared.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import make_fake_answer
from service.core.cache import AnswerCache, config_fingerprint, prompt_version
from service.core.config import Settings
from service.core.errors import OverloadedError
from service.core.executor import BoundedExecutor


# --------------------------------------------------------------------------
# Cache key
# --------------------------------------------------------------------------
BASE = {
    "question": "What are the symptoms of breast cancer?",
    "config_hash": "cfg1",
    "prompt_hash": "prm1",
    "model": "gemini-flash-lite-latest",
    "index_version": "idx1",
}


def key(**overrides) -> str:
    return AnswerCache.build_key(**{**BASE, **overrides})


def test_identical_inputs_produce_the_same_key():
    assert key() == key()


def test_question_is_normalized_for_the_key():
    """Case and surrounding whitespace must not split the cache."""
    assert key(question="  WHAT are the Symptoms of breast cancer?  ") == key()


@pytest.mark.parametrize(
    "overrides,reason",
    [
        ({"index_version": "idx2"}, "a rebuilt index must invalidate every entry"),
        ({"prompt_hash": "prm2"}, "a prompt edit changes every answer"),
        ({"config_hash": "cfg2"}, "different retrieval settings, different answer"),
        ({"model": "other-model"}, "answers from two models must not mix"),
        (
            {"question": "What are the symptoms of lung cancer?"},
            "a different question is a different question",
        ),
    ],
)
def test_every_key_component_changes_the_key(overrides, reason):
    assert key(**overrides) != key(), reason


def test_stage_two_and_stage_ii_are_different_questions():
    """Normalization must not fold clinically distinct wording together."""
    assert key(question="stage II breast cancer") != key(question="stage 2 breast cancer")


def test_key_components_cannot_collide_through_concatenation():
    """A separator that cannot appear in a component means two different
    tuples cannot produce the same string."""
    first = key(question="abc", config_hash="def")
    second = key(question="abcdef", config_hash="")
    assert first != second


def test_config_fingerprint_changes_with_a_retrieval_setting():
    import dataclasses

    from src.config import CONFIG

    baseline = config_fingerprint(CONFIG)
    assert config_fingerprint(dataclasses.replace(CONFIG, final_top_k=99)) != baseline
    assert config_fingerprint(dataclasses.replace(CONFIG, pool_floor=-1.0)) != baseline
    assert config_fingerprint(dataclasses.replace(CONFIG, rrf_k=10)) != baseline


def test_config_fingerprint_ignores_a_non_retrieval_setting():
    """The fingerprint must cover what changes an ANSWER, and nothing else -
    otherwise an unrelated setting needlessly empties the cache."""
    import dataclasses

    from src.config import CONFIG

    baseline = config_fingerprint(CONFIG)
    assert config_fingerprint(dataclasses.replace(CONFIG, embedding_batch_size=1)) == baseline


def test_prompt_version_changes_when_a_prompt_changes():
    assert prompt_version("a", "b") != prompt_version("a", "b2")
    assert prompt_version("a", "b") == prompt_version("a", "b")


# --------------------------------------------------------------------------
# What may be cached
# --------------------------------------------------------------------------
def _response(client, **answer_overrides):
    client.fake_pipeline.next_answer = make_fake_answer(**answer_overrides)
    http = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert http.status_code == 200
    from service.schemas.query import QueryResponse

    return QueryResponse.model_validate(http.json())


def test_a_clean_full_answer_is_cacheable(client):
    from service.services.answer import is_cacheable

    cacheable, why = is_cacheable(_response(client))
    assert cacheable, why


def test_a_retrieval_only_response_is_not_cacheable(client):
    from service.services.answer import is_cacheable

    response = _response(
        client, answer="", generated=False, error="429 rate limited", citations=None
    )
    cacheable, why = is_cacheable(response)
    assert not cacheable
    assert why in ("retrieval_only", "generation_unavailable")


def test_a_gate_refusal_is_not_cacheable(client):
    """A refusal is a statement about the corpus. Caching one would let it
    outlive the corpus change that fixed it."""
    from service.services.answer import is_cacheable

    response = _response(
        client,
        answer="The available documentation does not contain enough information "
               "to answer this question.",
        generated=False,
        error="relevance_gate",
        sections_included=[],
    )
    cacheable, why = is_cacheable(response)
    assert not cacheable
    assert "refusal" in why or why == "retrieval_only"


def test_an_answer_with_invalid_citations_is_not_cacheable(client):
    from conftest import FakeCitationReport
    from service.services.answer import is_cacheable

    response = _response(
        client,
        citations=FakeCitationReport(
            cited=[], uncited_blocks=[], invalid_numbers=[4], has_any_citation=True
        ),
    )
    cacheable, why = is_cacheable(response)
    assert not cacheable
    assert why == "invalid_citations"


def test_cache_header_is_always_present_on_query(client):
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert response.headers["X-Cache"] in ("HIT", "MISS")


def test_cache_disabled_reports_miss_and_does_not_fail(client):
    """With no Redis the cache is off; every request is a MISS and nothing
    else changes."""
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert response.headers["X-Cache"] == "MISS"
    assert response.status_code == 200


def test_cache_get_on_an_unavailable_backend_is_a_miss_not_an_error():
    settings = Settings(_env_file=None, cache_enabled=True, redis_url="redis://127.0.0.1:1")
    cache = AnswerCache(settings)
    assert cache.connect() is False
    result = cache.get("answer:whatever")
    assert result.hit is False
    assert result.reason == "disabled"
    # A set on an unavailable cache must be a no-op, not an exception.
    cache.set("answer:whatever", {"a": 1})


# --------------------------------------------------------------------------
# Overload
# --------------------------------------------------------------------------
def test_executor_rejects_when_capacity_is_exhausted():
    """Admission is bounded, so the pool cannot queue unboundedly.

    `ThreadPoolExecutor` has an unbounded queue and no way to cap it, so the
    limit is enforced by a semaphore BEFORE submission. This test is the proof
    that the cap is real rather than a comment.
    """
    settings = Settings(
        _env_file=None,
        max_concurrency=1,
        queue_max=1,
        queue_timeout_seconds=0.2,
        cache_enabled=False,
    )
    executor = BoundedExecutor(settings)
    release = []

    def blocker():
        while not release:
            time.sleep(0.01)
        return "done"

    try:
        # Capacity is max_concurrency + queue_max = 2.
        first = executor.submit(blocker)
        second = executor.submit(blocker)
        with pytest.raises(OverloadedError) as excinfo:
            executor.submit(blocker)
        assert excinfo.value.status_code == 503
        assert excinfo.value.retry_after_seconds >= 1
        release.append(True)
        assert first.result(timeout=5) == "done"
        assert second.result(timeout=5) == "done"
    finally:
        release.append(True)
        executor.shutdown(wait=False)


def test_overload_returns_503_with_retry_after_over_http(client, monkeypatch):
    from service.core.errors import OverloadedError as Overloaded
    from service.state import get_executor

    executor = get_executor()
    monkeypatch.setattr(
        executor,
        "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            Overloaded(retry_after_seconds=7)
        ),
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "7"
    body = response.json()
    assert body["error"] == "overloaded"
    assert body["retry_after_seconds"] == 7
    assert body["request_id"]


def test_executor_stats_track_rejections():
    settings = Settings(
        _env_file=None,
        max_concurrency=1,
        queue_max=1,
        queue_timeout_seconds=0.1,
        cache_enabled=False,
    )
    executor = BoundedExecutor(settings)
    release = []

    def blocker():
        while not release:
            time.sleep(0.01)

    try:
        executor.submit(blocker)
        executor.submit(blocker)
        with pytest.raises(OverloadedError):
            executor.submit(blocker)
        snapshot = executor.stats.snapshot()
        assert snapshot["rejected_queue_full"] + snapshot["rejected_timeout"] == 1
        assert snapshot["submitted"] == 2
    finally:
        release.append(True)
        executor.shutdown(wait=False)


def test_health_endpoints_answer_while_the_executor_is_saturated(client, monkeypatch):
    """A health check that queues behind retrieval gets the container killed
    exactly when it is busiest, so /healthz must not go through the pool."""
    from service.core.errors import OverloadedError as Overloaded
    from service.state import get_executor

    monkeypatch.setattr(
        get_executor(),
        "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(Overloaded()),
    )
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200
    assert client.post("/api/v1/query", json={"question": "A valid question?"}).status_code == 503


def test_concurrent_requests_all_complete(client):
    """Several simultaneous requests through the bounded pool all succeed."""
    def call(index: int):
        return client.post(
            "/api/v1/query", json={"question": f"Question number {index}?"}
        ).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(call, range(6)))
    # With a fake pipeline nothing blocks long enough to shed load, so all
    # should succeed; a 503 here would mean the admission limit is far too
    # tight for its own default.
    assert all(status == 200 for status in statuses), statuses
