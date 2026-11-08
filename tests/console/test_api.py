"""
API tests: validation, the error envelope, auth, pagination, caching,
retrieval-only fallback and overload.

These run against a FAKE pipeline, so they are fast and test the HTTP layer
rather than retrieval. The tests that check the API does not alter pipeline
output live in test_parity.py and use the real thing.
"""

from __future__ import annotations

import pytest

from conftest import make_fake_answer


# --------------------------------------------------------------------------
# Health and readiness
# --------------------------------------------------------------------------
def test_healthz_is_cheap_and_does_not_touch_the_index(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "uptime_seconds" in body
    # Liveness must not depend on the index, so no index version is required
    # in the body. A health check that needs the index gets the container
    # killed while it is loading one.
    assert "index_version" not in body


def test_readyz_reports_components_and_mode(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True
    assert body["mode"] == "full"
    names = {component["name"] for component in body["components"]}
    assert {"index", "models"} <= names


def test_every_response_carries_a_request_id_header(client):
    response = client.get("/healthz")
    assert response.headers["X-Request-ID"]


def test_request_id_is_echoed_when_the_client_supplies_one(client):
    response = client.get("/healthz", headers={"X-Request-ID": "client-supplied-123"})
    assert response.headers["X-Request-ID"] == "client-supplied-123"


def test_security_headers_are_present(client):
    response = client.get("/healthz")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_metrics_endpoint_exposes_the_expected_series(client):
    client.post("/api/v1/query", json={"question": "What does the label state?"})
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    for metric in (
        "console_requests_total",
        "console_refusals_total",
        "console_citations_invalid_total",
        "console_disclaimers_added_total",
        "console_retrieval_stage_seconds",
        "console_executor_queue_depth",
    ):
        assert metric in body, metric


# --------------------------------------------------------------------------
# Validation and the error envelope
# --------------------------------------------------------------------------
def test_query_rejects_a_question_that_is_too_short(client):
    response = client.post("/api/v1/query", json={"question": "hi"})
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert body["request_id"]
    assert body["details"]


def test_query_rejects_a_question_that_is_too_long(client):
    response = client.post("/api/v1/query", json={"question": "x" * 2001})
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_query_rejects_an_unknown_field(client):
    """extra="forbid" turns a client typo into a 422 rather than a silently
    ignored parameter."""
    response = client.post(
        "/api/v1/query", json={"question": "A valid question?", "bypass_cahce": True}
    )
    assert response.status_code == 422


def test_control_characters_are_stripped_before_the_pipeline_sees_them(client):
    response = client.post(
        "/api/v1/query",
        json={"question": "What\u0007 are   the\tsymptoms\u0000 of breast cancer?"},
    )
    assert response.status_code == 200
    assert client.fake_pipeline.calls[-1] == "What are the symptoms of breast cancer?"
    assert response.json()["question"] == "What are the symptoms of breast cancer?"


def test_validation_error_does_not_echo_the_question_back(client):
    """Pydantic's default error payload includes the offending input, which
    here is the question text - exactly what the privacy posture avoids
    storing or returning."""
    secret = "my name is Jane Smith and my mrn is 123456789"
    response = client.post("/api/v1/query", json={"question": secret * 60})
    assert response.status_code == 422
    assert "Jane Smith" not in response.text
    assert "123456789" not in response.text


def test_not_found_uses_the_error_envelope(client):
    response = client.get("/api/v1/documents/nope%2Fmissing")
    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "not_found"
    assert body["request_id"]


def test_no_traceback_is_ever_returned(client):
    """An unhandled exception returns the envelope and the request id, and the
    stack stays in the server log."""
    client.fake_pipeline.raise_on_answer = RuntimeError(
        "boom at /secret/path/to/file.py line 42"
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_error"
    assert body["request_id"]
    assert "secret/path" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text


# --------------------------------------------------------------------------
# Query behaviour
# --------------------------------------------------------------------------
def test_query_returns_the_answer_verbatim(client):
    response = client.post("/api/v1/query", json={"question": "What does the label state?"})
    assert response.status_code == 200
    body = response.json()
    from conftest import ANSWER_TEXT

    assert body["answer_markdown"] == ANSWER_TEXT
    assert body["mode"] == "full"
    assert body["index_version"] == "testindex000001"
    assert body["request_id"]


def test_query_reports_no_refusal_for_a_normal_answer(client):
    response = client.post("/api/v1/query", json={"question": "What does the label state?"})
    refusal = response.json()["refusal"]
    assert refusal["refused"] is False
    assert refusal["by"] == "none"


def test_gate_refusal_is_reported_as_by_gate(client):
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="The available documentation does not contain enough information "
               "to answer this question.",
        generated=False,
        error="relevance_gate",
        gate_score=-7.2,
        sections_included=[],
    )
    response = client.post("/api/v1/query", json={"question": "Something absent?"})
    assert response.status_code == 200
    refusal = response.json()["refusal"]
    assert refusal["refused"] is True
    assert refusal["by"] == "gate"
    assert refusal["gate_score"] == pytest.approx(-7.2)
    # A gate refusal is not a generation failure: there was nothing to
    # generate, so no "generation unavailable" is claimed.
    assert response.json()["generation_unavailable"] is None


def test_model_refusal_is_reported_as_by_llm(client):
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="The available documentation does not contain enough information "
               "to answer this question.\n\n## Sources\n- [1] x",
        generated=True,
    )
    response = client.post("/api/v1/query", json={"question": "Something absent?"})
    refusal = response.json()["refusal"]
    assert refusal["by"] == "llm"


@pytest.mark.parametrize(
    "error,expected_reason",
    [
        ("no provider configured", "no_provider_configured"),
        ("429 rate limit exceeded", "rate_limited"),
        ("request timed out", "timeout"),
        ("connection reset by peer", "provider_error"),
    ],
)
def test_llm_failure_returns_200_in_retrieval_only_mode(client, error, expected_reason):
    """Invariant 6: a failing model is a MODE, not an error."""
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="", generated=False, error=error, citations=None
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "retrieval_only"
    assert body["generation_unavailable"]["reason"] == expected_reason
    # The retrieval results are still there - that is the point of the mode.
    assert len(body["retrieved"]) >= 1


def test_llm_failure_does_not_leak_the_provider_message(client):
    client.fake_pipeline.next_answer = make_fake_answer(
        answer="",
        generated=False,
        error="429 quota exceeded for project 12345 at endpoint /v1beta/models",
        citations=None,
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    assert "12345" not in response.text
    assert "v1beta" not in response.text


def test_disclaimers_added_by_code_are_reported_not_hidden(client):
    client.fake_pipeline.next_answer = make_fake_answer(
        disclaimers_added=["This describes documented treatment approaches, not a recommendation."]
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    disclaimers = response.json()["disclaimers"]
    assert disclaimers["model_complied"] is False
    assert len(disclaimers["added_by_code"]) == 1


def test_invalid_citations_are_reported_not_softened(client):
    from conftest import FakeCitationReport

    client.fake_pipeline.next_answer = make_fake_answer(
        citations=FakeCitationReport(
            cited=[], uncited_blocks=[], invalid_numbers=[7, 9], has_any_citation=True
        )
    )
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    citations = response.json()["citations"]
    assert citations["invalid_numbers"] == [7, 9]
    assert citations["is_clean"] is False


def test_query_includes_per_stage_timings(client):
    response = client.post("/api/v1/query", json={"question": "A valid question?"})
    timings = response.json()["timings_ms"]
    assert "total_ms" in timings
    assert timings["retrieval_ms"] == pytest.approx(120.0)
    assert timings["generation_ms"] == pytest.approx(900.0)


# --------------------------------------------------------------------------
# Retrieve
# --------------------------------------------------------------------------
def test_retrieve_runs_a_single_method(client):
    response = client.post(
        "/api/v1/retrieve", json={"question": "breast cancer symptoms", "method": "bm25"}
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["methods"]) == 1
    assert body["methods"][0]["method"] == "bm25"
    # rank_movement is only meaningful across methods.
    assert body["rank_movement"] == []


def test_retrieve_all_returns_four_methods_and_rank_movement(client):
    response = client.post(
        "/api/v1/retrieve", json={"question": "breast cancer symptoms", "method": "all"}
    )
    body = response.json()
    assert [m["method"] for m in body["methods"]] == [
        "bm25",
        "vector",
        "hybrid",
        "hybrid_rerank",
    ]
    assert body["rank_movement"]
    row = body["rank_movement"][0]
    assert set(row["ranks"]) == {"bm25", "vector", "hybrid", "hybrid_rerank"}


def test_retrieve_never_calls_the_pipeline(client):
    """`/retrieve` must not reach a language model. The cheapest proof is that
    the pipeline object is never invoked at all."""
    client.post("/api/v1/retrieve", json={"question": "anything at all", "method": "all"})
    assert client.fake_pipeline.calls == []


def test_retrieve_rejects_an_unknown_method(client):
    response = client.post(
        "/api/v1/retrieve", json={"question": "a question", "method": "magic"}
    )
    assert response.status_code == 422


def test_retrieve_caps_top_k(client):
    response = client.post(
        "/api/v1/retrieve", json={"question": "a question", "top_k": 500}
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Corpus browsing and pagination
# --------------------------------------------------------------------------
def test_documents_are_paginated(client):
    response = client.get("/api/v1/documents?page=1&page_size=1")
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["meta"]["page"] == 1
    assert body["meta"]["total_items"] == 2
    assert body["meta"]["has_next"] is True


def test_page_size_is_capped_server_side(client):
    """Invariant 5: a client cannot ask for the whole corpus."""
    response = client.get("/api/v1/documents?page_size=5000")
    assert response.status_code == 422


def test_documents_filter_by_tier(client):
    response = client.get("/api/v1/documents?tier=patient_facing")
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["source_tier"] == "patient_facing"


def test_documents_search_by_title(client):
    response = client.get("/api/v1/documents?search=other")
    items = response.json()["items"]
    assert len(items) == 1
    assert "Other" in items[0]["title"]


def test_document_detail_and_chunks(client):
    response = client.get("/api/v1/documents/clinical_reference/fake_doc")
    assert response.status_code == 200
    assert response.json()["document_id"] == "clinical_reference/fake_doc"

    chunks = client.get("/api/v1/documents/clinical_reference/fake_doc/chunks?page_size=2")
    assert chunks.status_code == 200
    body = chunks.json()
    assert len(body["items"]) == 2
    assert body["meta"]["total_items"] == 6


def test_chunk_detail_exposes_indexed_text(client):
    response = client.get("/api/v1/chunks/clinical_reference/fake_doc::0")
    assert response.status_code == 200
    body = response.json()
    assert body["text"]
    # The prefixed text is what was embedded, and it differs from the body.
    assert body["indexed_text"] != body["text"]


def test_corpus_stats_and_facets(client):
    stats = client.get("/api/v1/corpus/stats")
    assert stats.status_code == 200
    body = stats.json()
    assert body["documents"] == 2
    assert body["chunks"] == 7
    assert body["tiers"]
    assert body["index"]["index_version"] == "testindex000001"

    facets = client.get("/api/v1/corpus/facets")
    assert facets.status_code == 200
    assert "clinical_reference" in facets.json()["tiers"]


# --------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------
def test_admin_endpoints_are_forbidden_without_a_token(client):
    """With no tokens configured the API is in open VIEWER mode: query and
    browse work, admin does not."""
    assert client.get("/api/v1/documents").status_code == 200
    assert client.get("/api/v1/admin/runtime").status_code == 403


def test_admin_requires_the_admin_token_when_tokens_are_configured(
    fake_chunks, tmp_path, monkeypatch
):
    import hashlib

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

    viewer_token = "viewer-secret"
    admin_token = "admin-secret"
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{tmp_path / 'auth.db'}",
        cache_enabled=False,
        rate_limit_enabled=False,
        retention_job_enabled=False,
        viewer_token_hashes=hashlib.sha256(viewer_token.encode()).hexdigest(),
        admin_token_hashes=hashlib.sha256(admin_token.encode()).hexdigest(),
    )
    monkeypatch.setattr("service.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("service.main.get_settings", lambda: settings)
    monkeypatch.setattr("service.api.v1.health.get_settings", lambda: settings)
    monkeypatch.setattr("service.repositories.logs.get_settings", lambda: settings)
    db_session.init_engine(settings)

    retriever = FakeRetriever(fake_chunks)
    monkeypatch.setattr(
        MANAGER,
        "_state",
        PipelineState(
            pipeline=FakePipeline(),
            retriever=retriever,
            index_version="authindex00001",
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

    auth_app = create_app()
    auth_app.dependency_overrides[real_get_settings] = lambda: settings
    test_client = TestClient(auth_app, raise_server_exceptions=False)

    try:
        # No token at all, with tokens configured: 401, not 403.
        assert test_client.get("/api/v1/documents").status_code == 401
        # A wrong token: 401.
        assert (
            test_client.get(
                "/api/v1/documents", headers={"Authorization": "Bearer wrong"}
            ).status_code
            == 401
        )
        # Viewer can read, but not admin.
        viewer = {"Authorization": f"Bearer {viewer_token}"}
        assert test_client.get("/api/v1/documents", headers=viewer).status_code == 200
        assert test_client.get("/api/v1/admin/runtime", headers=viewer).status_code == 403
        # Admin can do both - admin implies viewer.
        admin = {"Authorization": f"Bearer {admin_token}"}
        assert test_client.get("/api/v1/documents", headers=admin).status_code == 200
        assert test_client.get("/api/v1/admin/runtime", headers=admin).status_code == 200
    finally:
        state_module.shutdown_state()
        db_session.dispose()


def test_malformed_authorization_header_is_rejected_cleanly(client):
    for value in ("", "Bearer", "Basic abc", "bearer   "):
        response = client.get(
            "/api/v1/admin/runtime", headers={"Authorization": value}
        )
        assert response.status_code in (401, 403)
        assert "error" in response.json()


# --------------------------------------------------------------------------
# Feedback
# --------------------------------------------------------------------------
def test_feedback_is_accepted_and_stored(client):
    answer = client.post("/api/v1/query", json={"question": "A valid question?"})
    request_id = answer.json()["request_id"]

    response = client.post(
        "/api/v1/feedback",
        json={"request_id": request_id, "rating": 5, "category": "helpful"},
    )
    assert response.status_code == 200
    assert response.json()["accepted"] is True


def test_feedback_rejects_an_out_of_range_rating(client):
    response = client.post(
        "/api/v1/feedback",
        json={"request_id": "x" * 16, "rating": 9, "category": "helpful"},
    )
    assert response.status_code == 422


def test_feedback_rejects_an_unknown_category(client):
    response = client.post(
        "/api/v1/feedback",
        json={"request_id": "x" * 16, "rating": 3, "category": "made_up"},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Disclaimer obligation on the non-generated paths.
#
# Found by the parity test, pinned here so it is caught by the fast suite:
# a gate refusal still has a populated context, so the API's "required
# closing lines" calculation used to report the clinical_reference line as
# required on a refusal that correctly does not carry it. The pipeline only
# enforces disclaimers on the generated path, and the API must report the same
# obligation rather than a second opinion about it.
# --------------------------------------------------------------------------
def test_a_gate_refusal_requires_no_disclaimer(client):
    from conftest import make_fake_answer

    client.fake_pipeline.next_answer = make_fake_answer(
        answer=(
            "The available documentation does not contain enough information "
            "to answer this question."
        ),
        generated=False,
        error="relevance_gate",
        sections_included=[],
        disclaimers_added=[],
    )
    body = client.post("/api/v1/query", json={"question": "Out of scope?"}).json()
    assert body["refusal"]["by"] == "gate"
    assert body["disclaimers"]["required"] == []
    assert body["disclaimers"]["added_by_code"] == []
    assert body["disclaimers"]["model_complied"] is True


def test_a_retrieval_only_answer_requires_no_disclaimer(client):
    """No model answered, so there is no generated text to disclaim - the
    retrieval results are shown with a generation-unavailable notice."""
    from conftest import make_fake_answer

    client.fake_pipeline.next_answer = make_fake_answer(
        answer="",
        generated=False,
        error="429 quota exceeded",
        citations=None,
    )
    body = client.post("/api/v1/query", json={"question": "A question?"}).json()
    assert body["mode"] == "retrieval_only"
    assert body["disclaimers"]["required"] == []
    assert body["generation_unavailable"] is not None


def test_a_generated_answer_still_reports_its_obligation(client):
    """The guard must not switch the obligation off for real answers."""
    from conftest import make_fake_answer

    client.fake_pipeline.next_answer = make_fake_answer(
        sections_included=["clinical_reference"],
    )
    body = client.post("/api/v1/query", json={"question": "A question?"}).json()
    assert body["mode"] == "full"
    assert len(body["disclaimers"]["required"]) >= 1
