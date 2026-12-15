"""Task 47, part 1: self-correction is an opt-in, per-request mode that is off by default."""

from __future__ import annotations

from types import SimpleNamespace

from service.core.cache import AnswerCache
from service.schemas.query import QueryRequest, QueryResponse


def test_the_flag_is_off_by_default_in_the_request_schema():
    assert QueryRequest(question="What is a tumor marker?").self_correct is False
    assert QueryResponse.model_fields["self_correct_requested"].default is False


def test_an_ordinary_request_does_not_ask_the_pipeline_for_the_loop(client):
    from service.services.pipeline import MANAGER

    response = client.post("/api/v1/query", json={"question": "What does the label state about dosing?"})
    assert response.status_code == 200
    assert response.json()["self_correct_requested"] is False
    assert MANAGER.state.pipeline.self_correct_flags[-1] is None       # None = the configured default (off)


def test_a_request_with_the_flag_reaches_the_pipeline_and_is_marked(client):
    from service.services.pipeline import MANAGER

    response = client.post("/api/v1/query", json={"question": "What does the label state about dosing?", "self_correct": True})
    assert response.status_code == 200
    assert response.json()["self_correct_requested"] is True
    assert MANAGER.state.pipeline.self_correct_flags[-1] is True


def test_a_corrected_answer_has_its_own_cache_entry():
    base = dict(question="q", prompt_hash="p", model="m", index_version="i")
    plain = AnswerCache.build_key(config_hash="c", **base)
    corrected = AnswerCache.build_key(config_hash="c+self_correct", **base)
    assert plain != corrected


def test_the_per_request_switch_overrides_the_default_and_is_reset():
    from src import pipeline as pl

    assert pl.self_correction_active() is False                  # shipped default
    token = pl._SELF_CORRECT_REQUEST.set(True)
    try:
        assert pl.self_correction_active() is True
    finally:
        pl._SELF_CORRECT_REQUEST.reset(token)
    assert pl.self_correction_active() is False


def test_verify_enters_the_loop_only_when_asked(monkeypatch):
    from src import pipeline as pl
    from src.answer_verifier import VerificationReport

    entered: list[int] = []

    def fake_loop(self, *args, **kwargs):
        entered.append(1)
        return "corrected text", VerificationReport(), "corrected", ""

    monkeypatch.setattr(pl.RAGPipeline, "_correct_answer", fake_loop)
    monkeypatch.setattr(pl, "verify_answer", lambda *a, **k: VerificationReport())
    pipe = pl.RAGPipeline.__new__(pl.RAGPipeline)
    context = SimpleNamespace(blocks=[])

    text, _report, outcome, _w = pipe._verify_answer("q", "plain", context, "s", "u", {})
    assert entered == [] and text == "plain" and outcome == "passed"

    token = pl._SELF_CORRECT_REQUEST.set(True)
    try:
        text, _report, outcome, _w = pipe._verify_answer("q", "plain", context, "s", "u", {})
    finally:
        pl._SELF_CORRECT_REQUEST.reset(token)
    assert entered == [1] and text == "corrected text" and outcome == "corrected"


def test_answer_resets_the_switch_even_when_it_raises(monkeypatch):
    from src import pipeline as pl

    pipe = pl.RAGPipeline.__new__(pl.RAGPipeline)
    monkeypatch.setattr(pl.RAGPipeline, "_answer_inner", lambda self, *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    try:
        pipe.answer("q", self_correct=True)
    except RuntimeError:
        pass
    assert pl.self_correction_active() is False


def test_mode_defaults_to_classic_and_rejects_unknown_values(client):
    from service.services.pipeline import MANAGER

    plain = client.post("/api/v1/query", json={"question": "What does the label state about dosing?"}).json()
    assert plain["rag_mode"] == "classic" and plain["mode_trace"] is None
    assert MANAGER.state.pipeline.self_correct_flags[-1] is None
    assert client.post("/api/v1/query", json={"question": "What is a tumor?", "mode": "reflective"}).status_code == 422
    assert client.post("/api/v1/query", json={"question": "What is a tumor?", "mode": "full", "self_correct": True}).status_code == 422


def test_a_non_classic_mode_is_run_by_the_orchestrator_and_returns_its_trace(client, monkeypatch):
    from conftest import make_fake_answer

    from rag import orchestrator

    monkeypatch.setattr(orchestrator, "run", lambda pipeline, question, mode: (make_fake_answer(question), {"mode": mode, "steps": []}))
    body = client.post("/api/v1/query", json={"question": "What does the label state?", "mode": "agentic"}).json()
    assert body["rag_mode"] == "agentic" and body["mode_trace"] == {"mode": "agentic", "steps": []}
