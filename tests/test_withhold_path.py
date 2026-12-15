"""
What a reader receives when the DEFAULT system withholds an answer.

The correction loop is off by default, so this path - verify, regenerate
once, withhold - is the one every reader is on. It had three defects that no
metric showed, because each is about what reaches the screen:

  * the withheld notice travelled in `error` beside an EMPTY answer, and the
    service turned it into "the language model is rate limited", because the
    notice contains the word "generated" and the mapping looked for "rate";
  * so no closing disclaimer was shown with a withheld answer at all;
  * the gate's refusal text printed raw tier keys such as
    "(research_literature)".

Plus the loop's doubled citations, "[1][2][3][1][2][3]".
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from src import self_correction as sc
from src.answer_verifier import TIER_FOLDER_NAMES, WITHHELD_NOTICE
from src.chunking import Chunk
from src.config import CONFIG
from src.context_builder import build_context
from src.hybrid_retrieval import RetrievedChunk
from src.pipeline import (
    ONCOLOGY_DISCLAIMER,
    TIER_DISCLAIMERS,
    WITHHELD_ERROR,
    RAGPipeline,
)


def chunk(index: int, tier: str = "patient_facing") -> Chunk:
    return Chunk(
        chunk_id=f"{tier}/doc::{index}", document_id=f"{tier}/doc",
        source_tier=tier, title="Trastuzumab Label", section=f"S{index}",
        text="The recommended dose is 8 mg/kg as a loading dose. " * 3,
        doc_path=f"data/documents/{tier}/doc.md", token_count=30,
    )


def retrieved(tier: str = "patient_facing", score: float = 5.0) -> list[RetrievedChunk]:
    return [RetrievedChunk(chunk=chunk(i, tier), score=score,
                           method="hybrid+rerank", rerank_score=score)
            for i in range(3)]


@dataclass
class FakeRetriever:
    results: list

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None):
        return list(self.results)


class UnsupportedProvider:
    """Always states a dose that is in no block, so both drafts fail."""

    name = "stub"
    calls = 0

    @property
    def model(self) -> str:
        return "stub-1"

    def is_available(self) -> bool:
        return True

    def generate(self, system_prompt, user_prompt):
        from src.llm_provider import LLMResponse

        UnsupportedProvider.calls += 1
        return LLMResponse(
            text="## Patient Information\nThe recommended dose is 999 mg/kg [1].\n",
            provider="stub", model="stub-1")


def withheld_answer():
    UnsupportedProvider.calls = 0
    config = replace(
        CONFIG, tier_relevance_threshold=float("-inf"), use_relative_gate=False,
        verify_answers=True, verify_regenerate_once=True,
        verify_withhold_on_failure=True, self_correction=False,
    )
    return RAGPipeline(retriever=FakeRetriever(retrieved()),
                       provider=UnsupportedProvider(), config=config).answer(
        "What is the trastuzumab dose?")


def test_a_withheld_answer_shows_the_notice_exactly_once():
    answer = withheld_answer()
    assert answer.verification_outcome == "withheld"
    assert answer.answer.count(WITHHELD_NOTICE) == 1


def test_a_withheld_answer_keeps_its_required_disclaimer():
    """The prose is gone; the retrieved passages are still shown beneath, and
    they are what the closing line is about."""
    answer = withheld_answer()
    assert answer.answer.count(ONCOLOGY_DISCLAIMER) == 1


def test_the_unverified_draft_is_not_in_the_answer_text():
    answer = withheld_answer()
    assert "999 mg/kg" not in answer.answer
    assert "999 mg/kg" in answer.withheld_answer, "kept for the record, not shown"
    assert answer.generated is False
    assert answer.error == WITHHELD_ERROR


def test_withholding_follows_exactly_one_regeneration():
    withheld_answer()
    assert UnsupportedProvider.calls == 2


def test_the_service_does_not_report_a_withheld_answer_as_a_rate_limit():
    """The old notice-in-`error` contained "generated", which matched the
    service's "rate" test: a withheld answer was shown as "The language model
    is rate limited right now"."""
    from service.services.answer import _generation_unavailable

    assert _generation_unavailable(withheld_answer()) is None


def test_every_tier_gets_its_own_closing_line():
    from src.pipeline import RESEARCH_DISCLAIMER, TRIALS_DISCLAIMER

    text = RAGPipeline.withheld_answer_text(
        ["clinical_reference", "research_literature", "clinical_trials"])
    assert text.count(WITHHELD_NOTICE) == 1
    for line in (ONCOLOGY_DISCLAIMER, RESEARCH_DISCLAIMER, TRIALS_DISCLAIMER):
        assert text.count(line) == 1


def test_a_gate_refusal_names_no_raw_tier_key():
    """Label F11: "(research_literature)" in a refusal's list of nearest
    documents. The verifier's leakage check flagged it, correctly."""
    config = replace(CONFIG, tier_relevance_threshold=float("-inf"),
                     use_relative_gate=False)
    for tier in ("research_literature", "clinical_trials", "patient_facing",
                 "clinical_reference", "wikipedia_general"):
        answer = RAGPipeline(
            retriever=FakeRetriever(retrieved(tier, score=-9.0)),
            provider=UnsupportedProvider(), config=config).answer("q")
        assert answer.error == "relevance_gate"
        for folder in TIER_FOLDER_NAMES:
            assert folder not in answer.answer, (tier, folder)


def test_two_findings_on_one_sentence_cite_it_once():
    """From the stored A/B: "...treatment details:[1][2][3][1][2][3]"."""
    sentence = "The clinical trial record lists the following treatment details:"
    body = sentence + "\n- Radiotherapy, 6 Gy x 5 fractions [1].\n"
    once = sc.add_citation(body, sentence, [1, 2, 3])
    twice = sc.add_citation(once, sentence, [1, 2, 3])
    assert once.count("[1][2][3]") == 1
    assert twice == once


def test_a_second_fix_adds_only_what_is_new():
    sentence = "The record lists the following treatment details:"
    once = sc.add_citation(sentence, sentence, [1])
    twice = sc.add_citation(once, sentence, [1, 2])
    assert twice == sentence + "[1][2]"


def test_a_regenerated_answer_keeps_lines_for_sections_with_no_blocks():
    class Grounded(UnsupportedProvider):
        def generate(self, system_prompt, user_prompt):
            from src.llm_provider import LLMResponse

            return LLMResponse(
                text="The recommended dose is 8 mg/kg as a loading dose [1].\n",
                provider="stub", model="stub-1")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), provider=Grounded())
    text, _, outcome, _ = pipeline._verify_answer(
        "What is the trastuzumab dose?", "The recommended dose is 999 mg/kg [1].",
        build_context(retrieved("research_literature")), "system", "user", {},
        ["patient_facing", "research_literature"])

    assert outcome == "regenerated"
    assert TIER_DISCLAIMERS["patient_facing"] in text
    assert TIER_DISCLAIMERS["research_literature"] in text
