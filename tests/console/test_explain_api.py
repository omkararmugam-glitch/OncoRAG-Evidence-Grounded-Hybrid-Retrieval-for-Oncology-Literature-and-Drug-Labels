"""POST /explain and GET /glossary over HTTP, with the fake pipeline."""

from __future__ import annotations

import pytest

from src.llm_provider import LLMResponse

from conftest import FakeChunk, FakeRetriever

SECTION = "## Clinical Reference\nPalbociclib is given at 125 mg once daily [1]."
PASSAGE = "Palbociclib is given at 125 mg orally once daily for 21 consecutive days, then 7 days off."
SUMMARY = "Palbociclib is given at 125 mg orally once daily for 21 consecutive days, then 7 days off [1]."


class Provider:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def generate(self, system_prompt, user_prompt):
        self.calls += 1
        reply = self.replies.pop(0) if self.replies else LLMResponse("", "fake", "fake", ok=False, error="429 quota")
        if isinstance(reply, Exception):
            raise reply
        return reply


def reply(text, ok=True):
    return LLMResponse(text=text, provider="fake", model="fake", ok=ok, error=None if ok else "429 quota")


@pytest.fixture()
def explain_client(client, monkeypatch):
    from service.services import explain as svc
    from service.services.pipeline import MANAGER

    svc.reset_state_for_tests()
    chunks = [
        FakeChunk(chunk_id="clinical_reference/a::1", document_id="clinical_reference/a", text=PASSAGE, indexed_text=PASSAGE,
                  title="Palbociclib label", section="Dosage"),
        FakeChunk(chunk_id="clinical_reference/b::0", document_id="clinical_reference/b",
                  text="Palbociclib tablets are taken with food.", indexed_text="Palbociclib tablets are taken with food.", title="Second label", section="Administration"),
    ]
    state = MANAGER.state
    state.retriever = FakeRetriever(chunks)
    state.pipeline.provider = Provider()
    yield client, state.pipeline.provider, svc
    svc.reset_state_for_tests()


def body(**kw):
    base = {"section_id": "Clinical Reference", "section_text": SECTION, "question": "palbociclib dose",
            "depth": "medium"}
    base.update(kw)
    return base


def test_medium_returns_verbatim_passages_with_source_and_licence_fields(explain_client):
    client, _, _ = explain_client
    r = client.post("/api/v1/explain", json=body())
    assert r.status_code == 200
    data = r.json()
    texts = {p["text"] for p in data["passages"]}
    assert PASSAGE in texts
    first = data["passages"][0]
    assert {"chunk_id", "text", "tier", "url", "license"} <= set(first)
    assert data["depth"] == "medium" and data["mode"] == "full" and data["index_version"]
    assert data["summary"] is None and data["verifier"]["outcome"] == "not_run"
    assert "withheld_passages" in data


def test_no_tier_folder_names_in_the_response(explain_client):
    client, _, _ = explain_client
    text = client.post("/api/v1/explain", json=body(depth="large")).text
    for folder in ("clinical_reference\"", "patient_facing\"", "wikipedia_general\"", "research_literature\"",
                   "clinical_trials\""):
        assert f'"tier":{folder}' not in text.replace(" ", "")


def test_exclusions_remove_chunks_the_answer_already_cited(explain_client):
    client, _, _ = explain_client
    r = client.post("/api/v1/explain", json=body(exclude_chunk_ids=["clinical_reference/a::1"]))
    ids = {p["chunk_id"] for p in r.json()["passages"]}
    assert "clinical_reference/a::1" not in ids


def test_term_request_works_and_section_plus_term_is_rejected(explain_client):
    client, _, _ = explain_client
    assert client.post("/api/v1/explain", json={"term": "palbociclib", "depth": "medium"}).status_code == 200
    both = client.post("/api/v1/explain", json=body(term="palbociclib"))
    assert both.status_code == 422
    neither = client.post("/api/v1/explain", json={"depth": "medium"})
    assert neither.status_code == 422
    small = client.post("/api/v1/explain", json=body(depth="small"))
    assert small.status_code == 422                   # Small is the original; there is nothing to fetch


def test_summary_verified_then_cached_with_no_second_model_call(explain_client):
    client, provider, _ = explain_client
    provider.replies = [reply(SUMMARY)]
    first = client.post("/api/v1/explain", json=body(summary=True))
    data = first.json()
    assert data["summary"] == SUMMARY and data["summary_status"] == "verified"
    assert data["verifier"]["outcome"] == "passed" and data["llm_calls"] == 1
    again = client.post("/api/v1/explain", json=body(summary=True))
    assert again.headers["X-Cache"] == "HIT" and again.json()["cached"] is True
    assert provider.calls == 1


def test_cache_keys_separate_summary_depth_and_section(explain_client):
    client, provider, _ = explain_client
    provider.replies = [reply(SUMMARY)]
    client.post("/api/v1/explain", json=body())
    assert client.post("/api/v1/explain", json=body()).headers["X-Cache"] == "HIT"
    assert client.post("/api/v1/explain", json=body(depth="large")).headers["X-Cache"] == "MISS"
    assert client.post("/api/v1/explain", json=body(summary=True)).headers["X-Cache"] == "MISS"
    other = body(section_text=SECTION + " Another sentence.")
    assert client.post("/api/v1/explain", json=other).headers["X-Cache"] == "MISS"


def test_a_429_from_the_model_falls_back_to_passages_and_is_not_cached(explain_client):
    client, provider, _ = explain_client
    provider.replies = [reply("", ok=False), reply(SUMMARY)]
    first = client.post("/api/v1/explain", json=body(summary=True)).json()
    assert first["summary"] is None and first["summary_status"] == "unavailable"
    assert first["summary_message"] and first["passages"]
    second = client.post("/api/v1/explain", json=body(summary=True))
    assert second.headers["X-Cache"] == "MISS"          # a failure of the moment is not remembered
    assert second.json()["summary"] == SUMMARY


def test_failed_verification_shows_passages_alone_and_says_so(explain_client):
    client, provider, _ = explain_client
    bad = SUMMARY.replace("125 mg", "150 mg")
    provider.replies = [reply(bad), reply(bad)]
    data = client.post("/api/v1/explain", json=body(summary=True)).json()
    assert data["summary"] is None and data["summary_status"] == "failed"
    assert data["verifier"]["outcome"] == "failed" and "numeric" in data["verifier"]["failed_checks"]
    assert data["llm_calls"] == 2 and data["passages"]
    assert data["summary_message"] == "This summary could not be verified against the documentation."


def test_session_budget_stops_summaries_but_not_passages(explain_client, monkeypatch):
    from src import explain as core

    client, provider, svc = explain_client
    monkeypatch.setattr(svc, "get_budget", lambda settings: budget)
    budget = core.SessionBudget(1)
    provider.replies = [reply(SUMMARY), reply(SUMMARY)]
    headers = {"X-Session-Id": "session-aaaaaaaa"}
    first = client.post("/api/v1/explain", json=body(summary=True), headers=headers).json()
    assert first["summary_status"] == "verified"
    second = client.post("/api/v1/explain", json=body(depth="large", summary=True), headers=headers).json()
    assert second["summary_status"] == "budget_exhausted" and second["summary"] is None
    assert second["passages"] and provider.calls == 1
    # Another session still has its own budget.
    other = client.post("/api/v1/explain", json=body(depth="large", summary=True),
                        headers={"X-Session-Id": "session-bbbbbbbb"}).json()
    assert other["summary_status"] == "verified"


def test_retrieval_only_mode_returns_passages_and_no_summary(explain_client):
    from service.services.pipeline import MANAGER

    client, provider, _ = explain_client
    MANAGER.state.llm_available = False
    data = client.post("/api/v1/explain", json=body(summary=True)).json()
    assert data["mode"] == "retrieval_only" and data["summary"] is None
    assert data["summary_status"] == "unavailable" and data["passages"]
    assert provider.calls == 0


def test_summary_requests_have_a_stricter_rate_limit_than_plain_expansion():
    from service.core.config import Settings

    settings = Settings(_env_file=None)
    assert settings.rate_limit_explain_summary_per_minute < settings.rate_limit_query_per_minute
    assert settings.rate_limit_explain_summary_per_minute < settings.rate_limit_explain_per_minute


def test_glossary_list_term_and_unknown_term(explain_client):
    client, provider, _ = explain_client
    listing = client.get("/api/v1/glossary").json()
    assert listing["defined"] + listing["no_definition_available"] == len(listing["terms"])
    assert listing["defined"] >= 1
    defined = next(t for t in listing["terms"] if t["status"] == "defined")
    one = client.get(f"/api/v1/glossary/{defined['term']}").json()
    assert one["definition"] and one["source"]["chunk_id"]
    none = next(t for t in listing["terms"] if t["status"] != "defined")
    entry = client.get(f"/api/v1/glossary/{none['term']}").json()
    assert entry["status"] == "no_definition_available" and entry["definition"] is None
    assert client.get("/api/v1/glossary/not-a-term-at-all").status_code == 404
    assert provider.calls == 0                           # the glossary never calls a model
