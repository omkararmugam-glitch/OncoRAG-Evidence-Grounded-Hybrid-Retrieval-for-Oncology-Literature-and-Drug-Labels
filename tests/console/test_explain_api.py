"""POST /explain and GET /glossary over HTTP, with the fake pipeline."""

from __future__ import annotations

import pytest

from src.llm_provider import LLMResponse

from conftest import FakeChunk, FakeRetriever

SECTION = "## Clinical Reference\nPalbociclib is given at 125 mg once daily [1]."
PASSAGE = "Palbociclib is given at 125 mg orally once daily for 21 consecutive days, then 7 days off."
SUMMARY = "Palbociclib is given at 125 mg orally once daily for 21 consecutive days, then 7 days off [M1]."
SUMMARY_LARGE = SUMMARY.replace("[M1]", "[L1]")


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


def _rebuild_corpus(chunks, tmp_path, monkeypatch):
    """The corpus repository must hold the same chunks the retriever serves."""
    import service.state as state_module
    from service.repositories.corpus import CorpusRepository

    monkeypatch.setattr(state_module, "_corpus", CorpusRepository(
        chunks=chunks, manifest_dir=tmp_path / "manifests", index_dir=tmp_path / "indexes"))


@pytest.fixture()
def explain_client(client, monkeypatch, tmp_path):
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
    _rebuild_corpus(chunks, tmp_path, monkeypatch)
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
    provider.replies = [reply(SUMMARY), reply(SUMMARY_LARGE)]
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


# --------------------------------------------------------------------------
# Task 44: dropped passages, the evidence-based query, labels, drug coverage
# --------------------------------------------------------------------------
HEADER = (
    "> Source: https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=abc\n"
    "> FDA Structured Product Labeling (SPL) from DailyMed. Public domain.\n"
    "> Active moiety: PALBOCICLIB\n> Labeler: Pfizer Laboratories\n"
    "> This is what a drug label states. It is not a recommendation and not medical advice."
)
LONG_A = ("Palbociclib capsules are supplied as 75 mg, 100 mg and 125 mg strengths and should be swallowed whole "
          "with food, and the dose is reduced for neutropenia according to the label table.")


def _use_chunks(chunks, tmp_path, monkeypatch):
    from service.services.pipeline import MANAGER

    MANAGER.state.retriever = FakeRetriever(chunks)
    _rebuild_corpus(chunks, tmp_path, monkeypatch)


def test_header_only_chunks_come_back_in_dropped_passages_with_the_full_text(explain_client, tmp_path, monkeypatch):
    client, _, _ = explain_client
    _use_chunks([
        FakeChunk(chunk_id="clinical_reference/h::0", document_id="clinical_reference/h", text=HEADER,
                  indexed_text=HEADER, title="Ibrance Kit", section="Introduction"),
        FakeChunk(chunk_id="clinical_reference/a::1", document_id="clinical_reference/a", text=LONG_A,
                  indexed_text=LONG_A, title="Palbociclib label", section="How Supplied"),
    ], tmp_path, monkeypatch)
    data = client.post("/api/v1/explain", json=body()).json()
    assert [p["chunk_id"] for p in data["passages"]] == ["clinical_reference/a::1"]
    dropped = data["dropped_passages"]
    assert [d["chunk_id"] for d in dropped] == ["clinical_reference/h::0"]
    assert dropped[0]["text"] == HEADER and dropped[0]["reason_code"] == "header_only"
    assert data["dropped_note"]


def test_when_everything_is_header_only_the_message_is_shown_and_the_dropped_are_listed(explain_client, tmp_path, monkeypatch):
    client, _, _ = explain_client
    _use_chunks([FakeChunk(chunk_id="clinical_reference/h::0", document_id="clinical_reference/h", text=HEADER,
                           indexed_text=HEADER, title="Ibrance Kit", section="Introduction")], tmp_path, monkeypatch)
    data = client.post("/api/v1/explain", json=body()).json()
    assert data["no_more_detail"] is True and data["passages"] == []
    assert data["message"] == "The documentation does not contain more detail on this topic."
    assert len(data["dropped_passages"]) == 1


def test_the_query_is_built_from_the_sections_cited_chunks_not_the_users_words(explain_client):
    client, _, _ = explain_client
    r = client.post("/api/v1/explain", json=body(
        question="what does the label state about it", section_chunk_ids=["clinical_reference/a::1"]))
    data = r.json()
    assert "Palbociclib label" in data["topic_query"] and "Dosage" in data["topic_query"]
    assert "what does the label state" not in data["topic_query"]
    assert data["query_evidence"]["titles"] == ["Palbociclib label"]
    assert "palbociclib" in data["query_evidence"]["drugs"]


def test_each_passage_carries_a_source_label_a_why_line_and_the_stored_title(explain_client):
    client, _, _ = explain_client
    data = client.post("/api/v1/explain", json=body(section_chunk_ids=["clinical_reference/a::1"])).json()
    first = data["passages"][0]
    assert first["label"] == "M1" and first["source_label"] and "PDQ" not in first["source_label"] or first["source_label"] == "NCI PDQ"
    assert first["why"] and first["title"] == "Palbociclib label" and first["title_incomplete"] is False


def test_large_lists_every_document_that_names_the_drug(explain_client):
    client, _, _ = explain_client
    data = client.post("/api/v1/explain", json=body(
        depth="large", question="palbociclib dose", section_chunk_ids=["clinical_reference/a::1"],
        exclude_chunk_ids=["clinical_reference/b::0"])).json()
    coverage = data["drug_coverage"]
    assert coverage and coverage[0]["drug"] == "palbociclib"
    rows = {d["document_id"]: d for d in coverage[0]["documents"]}
    assert "clinical_reference/a" in rows and rows["clinical_reference/a"]["shown"] is True
    assert coverage[0]["total"] >= len(coverage[0]["documents"]) >= 1
    medium = client.post("/api/v1/explain", json=body(depth="medium", section_chunk_ids=["clinical_reference/a::1"])).json()
    assert medium["drug_coverage"] == []                     # Same-drug coverage is Large only


def test_a_summary_cites_labels_only(explain_client):
    client, provider, _ = explain_client
    provider.replies = [reply(SUMMARY)]
    data = client.post("/api/v1/explain", json=body(summary=True)).json()
    assert data["summary_status"] == "verified" and "[M1]" in data["summary"] and "[1]" not in data["summary"]
    assert all(row["supported"] for row in data["summary_support"])
