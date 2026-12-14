"""The opt-in modes: classic is untouched, and each other mode does only what it says."""

from __future__ import annotations

import pytest

from rag import orchestrator as orc
from rag.orchestrator import agentic, grader, llm_cache, router
from src.answer_verifier import VerificationReport
from src.chunking import Chunk
from src.hybrid_retrieval import RetrievedChunk
from src.llm_provider import LLMResponse
from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE, RAGPipeline

QUESTION = "What dose of imatinib is described for chronic myeloid leukemia?"


def chunk(cid: str, text: str, title: str = "Imatinib label", tier: str = "clinical_reference") -> Chunk:
    return Chunk(chunk_id=cid, document_id=cid.split("::")[0], source_tier=tier, title=title, section="Dosage",
                 text=text, doc_path=f"{tier}/x.md", token_count=20)


def item(c: Chunk, score: float = 5.0) -> RetrievedChunk:
    return RetrievedChunk(chunk=c, score=score, method="hybrid+rerank", rerank_score=score)


GOOD = chunk("a::1", "Imatinib 400 mg once daily for chronic myeloid leukemia.")
OTHER = chunk("b::1", "Sorafenib 400 mg twice daily for hepatocellular carcinoma.", title="Sorafenib label")


class Retriever:
    def __init__(self, *results):
        self.results, self.queries = list(results), []
        self.vector_index = type("V", (), {"chunks": [GOOD, OTHER]})()

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None, **kwargs):
        self.queries.append(query)
        return list(self.results)


class Provider:
    name = model = "fake"

    def __init__(self):
        self.prompts = []

    def generate(self, system_prompt, user_prompt):
        self.prompts.append((system_prompt, user_prompt))
        return LLMResponse(text="Imatinib 400 mg once daily for chronic myeloid leukemia [1].", provider="fake", model="fake")


def pipeline(*results) -> RAGPipeline:
    return RAGPipeline(retriever=Retriever(*results), provider=Provider())


def test_classic_is_the_pipeline_itself_byte_for_byte(tmp_path):
    a, b = pipeline(item(GOOD), item(OTHER, 1.0)), pipeline(item(GOOD), item(OTHER, 1.0))
    direct = a.answer(QUESTION)
    via, trace = orc.run(b, QUESTION, "classic", cache_dir=tmp_path)
    assert trace is None
    assert via.answer == direct.answer
    assert b.provider.prompts == a.provider.prompts
    assert b.retriever.queries == a.retriever.queries
    assert not list(tmp_path.iterdir())          # classic never touches the cache


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        orc.run(pipeline(), QUESTION, "turbo")


@pytest.mark.parametrize(("question", "expected"), [
    ("What is the capital of France?", router.OUT_OF_SCOPE),
    ("What dose of imatinib is described?", router.SINGLE),
    ("Compare imatinib and dasatinib for chronic myeloid leukemia.", router.COMPARISON),
    ("What is described for stage III colon cancer after surgery?", router.MULTI),
])
def test_router(question, expected):
    assert router.route(question)[0] == expected


def test_out_of_scope_refuses_without_retrieval_or_model(tmp_path):
    p = pipeline(item(GOOD))
    answer, trace = orc.run(p, "What is the capital of France?", "adaptive", cache_dir=tmp_path)
    assert answer.refused and INSUFFICIENT_CONTEXT_MESSAGE in answer.answer
    assert p.retriever.queries == [] and p.provider.prompts == [] and trace["refused_before_model"]


def test_grader():
    wanted = grader.entities(QUESTION)
    assert grader.grade(GOOD, 5.0, wanted) == "CORRECT"
    assert grader.grade(OTHER, 5.0, wanted) == "INCORRECT"            # the named drug is absent
    assert grader.grade(GOOD, -5.0, wanted) == "INCORRECT"            # below the floor
    other_cancer = chunk("c::1", "Imatinib for gastrointestinal stromal tumours, a sarcoma.")
    assert grader.grade(other_cancer, 5.0, wanted) == "AMBIGUOUS"


def test_rewrite_expands_abbreviations():
    assert "non-small cell lung cancer" in grader.rewrite("What treats NSCLC?")


def test_corrective_drops_incorrect_chunks(tmp_path):
    p = pipeline(item(GOOD), item(OTHER))
    _, trace = orc.run(p, QUESTION, "corrective", cache_dir=tmp_path)
    assert "Sorafenib" not in p.provider.prompts[0][1]
    assert {g["grade"] for g in trace["grades"]} == {"CORRECT", "INCORRECT"}


def test_corrective_refuses_weak_evidence_after_one_rewrite(tmp_path):
    p = pipeline(item(OTHER))
    answer, trace = orc.run(p, "What dose of imatinib is described for CML?", "corrective", cache_dir=tmp_path)
    assert answer.refused and p.provider.prompts == []
    assert len(p.retriever.queries) == 2 and len(trace["rewrites"]) == 1


def test_reflective_records_three_checks(tmp_path):
    answer, trace = orc.run(pipeline(item(GOOD)), QUESTION, "reflective", cache_dir=tmp_path)
    assert answer.generated
    assert all({"relevant", "supported", "useful"} <= set(row) for row in trace["reflection"])


@pytest.mark.parametrize("action", [
    {"action": "web_search", "args": {"query": "x"}},
    {"action": "search", "args": {"tier": "the_web", "query": "x"}},
    {"action": "search", "args": {"tier": "all"}},
    {"action": "read_section", "args": {"doc_id": "never_seen", "section": "Dosage"}},
    {"action": "finish", "args": {"verdict": "maybe"}},
    "finish",
])
def test_invalid_actions_are_rejected(action):
    with pytest.raises(agentic.Rejected):
        agentic.validate(action, [], set())


def test_action_limits():
    search = {"action": "search", "args": {"tier": "all", "query": "x"}}
    with pytest.raises(agentic.Rejected, match="repeated"):
        agentic.validate(search, [search], set())
    two = [{"action": "search", "args": {"tier": "all", "query": q}} for q in "ab"]
    with pytest.raises(agentic.Rejected, match="tier"):
        agentic.validate(search, two, set())
    with pytest.raises(agentic.Rejected, match="step limit"):
        agentic.validate(search, two * 2, set())


def test_agentic_stays_within_four_steps_and_keeps_a_trace(tmp_path):
    answer, trace = orc.run(pipeline(item(GOOD), item(OTHER)), QUESTION, "agentic", cache_dir=tmp_path)
    actions = [s["action"] for s in trace["steps"] if not str(s["observation"]).startswith("rejected") and s["args"]]
    assert answer.generated and len(actions) <= agentic.MAX_STEPS and actions[-1] == "finish"
    assert all(s["reason"] for s in trace["steps"])


def test_cache_and_call_cap(tmp_path):
    inner = Provider()
    first = llm_cache.CachedProvider(inner, tmp_path, cap=2)
    first.generate("s", "u")
    assert llm_cache.CachedProvider(inner, tmp_path).generate("s", "u").ok and len(inner.prompts) == 1
    first.generate("s", "v")
    assert not first.generate("s", "w").ok and len(inner.prompts) == 2


def test_a_reflective_answer_the_loop_could_not_check_is_withheld(tmp_path, monkeypatch):
    monkeypatch.setattr(RAGPipeline, "_verify_answer", lambda self, q, text, *a: (text, VerificationReport(), "skipped_no_quota", ""))
    answer, _ = orc.run(pipeline(item(GOOD)), QUESTION, "reflective", cache_dir=tmp_path)
    assert answer.verification_outcome == "withheld" and "400 mg" not in answer.answer and "400 mg" in answer.withheld_draft


def test_a_citation_to_a_block_the_reader_never_sees_is_withheld(tmp_path, monkeypatch):
    monkeypatch.setattr(RAGPipeline, "_verify_answer",
                        lambda self, q, text, *a: ("Imatinib 400 mg [7].", VerificationReport(), "corrected", ""))
    answer, _ = orc.run(pipeline(item(GOOD)), QUESTION, "reflective", cache_dir=tmp_path)
    assert answer.verification_outcome == "withheld" and "[7]" not in answer.answer
