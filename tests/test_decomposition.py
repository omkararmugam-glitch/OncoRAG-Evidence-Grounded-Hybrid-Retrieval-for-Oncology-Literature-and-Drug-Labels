"""Tests for query decomposition (iterative multi-step retrieval).

The layer has to be deterministic, so most of these pin exact splits. The
questions are the real evaluation-set questions wherever possible - a splitter
that only passes invented examples proves nothing about the questions it was
built for.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.chunking import Chunk
from src.config import CONFIG
from src.context_builder import build_context
from src.decomposition import (
    SubQuestion,
    SubRetrieval,
    decompose,
    decompose_by_rule,
    merge_sub_retrievals,
)
from src.hybrid_retrieval import RetrievedChunk
from src.llm_provider import LLMResponse, build_multi_tier_user_prompt

Q67 = ("What is hypertension, why does it increase the risk of heart problems, "
       "what medication is typically used to manage it, and is it connected to "
       "stroke risk?")


# ------------------------------------------------------------------ helpers
def chunk(doc: str, index: int, tier: str = "patient_facing", section: str = "S") -> Chunk:
    return Chunk(
        chunk_id=f"{tier}/{doc}::{index}",
        document_id=f"{tier}/{doc}",
        source_tier=tier,
        title=doc.title(),
        section=section,
        text=f"distinct body for {doc} number {index} " * 4,
        doc_path=f"data/documents/{tier}/{doc}.md",
        token_count=20,
    )


def hit(doc: str, index: int, score: float, tier: str = "patient_facing") -> RetrievedChunk:
    return RetrievedChunk(
        chunk=chunk(doc, index, tier), score=score,
        method="hybrid+rerank", rerank_score=score,
    )


def sub_retrieval(index: int, items: list[RetrievedChunk]) -> SubRetrieval:
    return SubRetrieval(
        sub_question=SubQuestion(index=index, text=f"part {index}?", source_span=""),
        selected=items,
        tier_scores={i.chunk.source_tier: i.rerank_score for i in items},
        top_score=items[0].rerank_score if items else None,
    )


# ------------------------------------------------------------- detection
class TestDetection:
    @pytest.mark.parametrize("question", [
        "What is the maximum recommended daily dose of metformin?",
        "What is the boxed warning for metformin?",
        "Why should omeprazole not be taken with clopidogrel?",
    ])
    def test_single_intent_questions_are_not_split(self, question):
        result = decompose_by_rule(question)
        assert not result.is_multi_intent
        assert result.sub_questions == []

    @pytest.mark.parametrize("question", [
        # A conjunction between two noun phrases or two verbs is ONE intent.
        "How long must I wait between stopping an MAOI and starting sertraline?",
        "What are the signs and symptoms of asthma?",
        "What's the difference between a cold and the flu?",
    ])
    def test_conjunctions_joining_nouns_do_not_split(self, question):
        assert not decompose_by_rule(question).is_multi_intent

    def test_q67_splits_into_its_four_intents(self):
        result = decompose_by_rule(Q67)
        assert result.method == "rule"
        assert result.texts == [
            "What is hypertension?",
            "why does it increase the risk of heart problems?",
            "what medication is typically used to manage it?",
            "is it connected to stroke risk?",
        ]

    def test_and_plus_question_word_splits(self):
        result = decompose_by_rule(
            "What is the first medicine offered for type 2 diabetes and how is it dosed?"
        )
        assert result.texts == [
            "What is the first medicine offered for type 2 diabetes?",
            "how is it dosed?",
        ]

    def test_trailing_verb_conjunction_stays_with_its_clause(self):
        """q41: 'started and stopped' must not become a third sub-question."""
        result = decompose_by_rule(
            "Which SSRI is used for anxiety disorders and how is treatment "
            "started and stopped?"
        )
        assert result.texts == [
            "Which SSRI is used for anxiety disorders?",
            "how is treatment started and stopped?",
        ]

    def test_separate_question_marks_are_separate_intents(self):
        result = decompose_by_rule("What is an aura? How long does a migraine last?")
        assert len(result.sub_questions) == 2

    def test_introductory_phrase_is_not_a_sub_question(self):
        """leak_law_02 once produced the 'sub-question' 'Under the Federal Arbitration Act?'."""
        result = decompose_by_rule(
            "Under the Federal Arbitration Act, when is a written arbitration "
            "agreement enforceable?"
        )
        assert not result.is_multi_intent

    def test_context_statement_folds_into_the_question_after_it(self):
        result = decompose_by_rule(
            "Courts have considered deceptive marketing of light cigarettes; what "
            "did they hold, and what do the medical sources say about "
            "cardiovascular disease risk?"
        )
        assert result.texts == [
            "Courts have considered deceptive marketing of light cigarettes; what did they hold?",
            "what do the medical sources say about cardiovascular disease risk?",
        ]

    def test_rejected_boundary_keeps_the_users_own_connective(self):
        """Re-joining with a fixed 'and' turned 'unfair or deceptive' into 'unfair and deceptive'."""
        result = decompose_by_rule(
            "What does federal law say about unfair or deceptive advertising, and "
            "what do public health sources say about smoking?"
        )
        assert result.sub_questions[0].text == (
            "What does federal law say about unfair or deceptive advertising?"
        )

    def test_imperative_first_clause_can_still_lead_a_split(self):
        result = decompose_by_rule("Describe the symptoms of GERD, and how is it treated?")
        assert len(result.sub_questions) == 2

    def test_is_deterministic(self):
        assert decompose_by_rule(Q67).texts == decompose_by_rule(Q67).texts

    def test_cap_folds_overflow_into_the_last_part_rather_than_dropping_it(self):
        config = replace(CONFIG, decomposition_max_sub_questions=2)
        result = decompose_by_rule(Q67, config)
        assert len(result.sub_questions) == 2
        # Nothing the user asked is silently lost.
        assert "stroke" in result.sub_questions[-1].text

    def test_disabled_config_short_circuits(self):
        config = replace(CONFIG, use_query_decomposition=False)
        result = decompose(Q67, config=config)
        assert result.method == "disabled"
        assert not result.is_multi_intent


# ------------------------------------------------------------- anchoring
class TestTopicAnchoring:
    def test_pronoun_sub_questions_get_the_topic(self):
        parts = decompose_by_rule(Q67).sub_questions
        assert parts[2].query == "what medication is typically used to manage it (hypertension)?"
        assert parts[2].anchor == "hypertension"

    def test_display_text_is_never_altered(self):
        """The anchor is for the retriever only; the reader sees their own words."""
        parts = decompose_by_rule(Q67).sub_questions
        assert parts[2].text == "what medication is typically used to manage it?"

    def test_first_sub_question_is_never_anchored(self):
        assert decompose_by_rule(Q67).sub_questions[0].anchor == ""

    def test_self_contained_sub_question_is_left_alone(self):
        result = decompose_by_rule(
            "What lifestyle changes reduce cardiovascular risk, and which "
            "blood pressure medicines are used?"
        )
        assert result.sub_questions[1].anchor == ""
        assert result.sub_questions[1].query == result.sub_questions[1].text


# ------------------------------------------------------------ LLM fallback
class ScriptedProvider:
    """Returns a canned response and counts calls."""

    name = "scripted"
    model = "scripted-1"

    def __init__(self, text: str = "", ok: bool = True):
        self.text, self.ok, self.calls = text, ok, 0

    def is_available(self) -> bool:
        return True

    def generate(self, system_prompt, user_prompt):
        self.calls += 1
        return LLMResponse(text=self.text, provider=self.name, model=self.model,
                           ok=self.ok, error=None if self.ok else "boom")


AMBIGUOUS = "What is metformin and its most serious side effects in elderly patients?"


class TestLLMFallback:
    def test_ambiguous_question_is_flagged_by_the_rules(self):
        result = decompose_by_rule(AMBIGUOUS)
        assert result.ambiguous and not result.is_multi_intent

    def test_off_by_default_so_no_call_is_made(self):
        provider = ScriptedProvider('{"multi_intent": true, "sub_questions": ["a b", "c d"]}')
        result = decompose(AMBIGUOUS, provider)
        assert provider.calls == 0
        assert result.method == "single"

    def test_consulted_only_when_rules_are_unsure(self):
        config = replace(CONFIG, decomposition_llm_fallback=True)
        provider = ScriptedProvider(
            '{"multi_intent": true, "sub_questions": '
            '["What is metformin?", "What are metformin side effects in elderly patients?"]}'
        )
        result = decompose(AMBIGUOUS, provider, config)
        assert provider.calls == 1
        assert result.method == "llm"
        assert len(result.sub_questions) == 2

    def test_not_consulted_when_rules_already_split(self):
        config = replace(CONFIG, decomposition_llm_fallback=True)
        provider = ScriptedProvider('{"multi_intent": false, "sub_questions": []}')
        result = decompose(Q67, provider, config)
        assert provider.calls == 0
        assert result.method == "rule"

    @pytest.mark.parametrize("provider", [
        ScriptedProvider("I think there are two questions here.", ok=True),
        ScriptedProvider("", ok=False),
    ])
    def test_failed_or_unparseable_call_falls_back_to_the_rules(self, provider):
        config = replace(CONFIG, decomposition_llm_fallback=True)
        result = decompose(AMBIGUOUS, provider, config)
        assert result.method == "single"

    def test_code_fenced_json_is_accepted(self):
        config = replace(CONFIG, decomposition_llm_fallback=True)
        provider = ScriptedProvider(
            '```json\n{"multi_intent": true, "sub_questions": ["one thing", "other thing"]}\n```'
        )
        assert decompose(AMBIGUOUS, provider, config).method == "llm"


# ------------------------------------------------------------------ merge
class TestMerge:
    def test_every_contributing_sub_question_is_represented(self):
        """The property decomposition exists to buy."""
        strong = sub_retrieval(0, [hit("a", i, 9.0 - i) for i in range(6)])
        weak = sub_retrieval(1, [hit("b", 0, -4.0)])
        merged = merge_sub_retrievals([strong, weak], replace(CONFIG, max_context_blocks=4))
        docs = {i.chunk.document_id for i in merged.selected}
        assert "patient_facing/b" in docs

    def test_merge_does_not_rank_across_sub_questions_by_score(self):
        """Scores from different queries are not comparable - rank order is used."""
        high = sub_retrieval(0, [hit("a", i, 9.0) for i in range(4)])
        low = sub_retrieval(1, [hit("b", i, -5.0) for i in range(4)])
        merged = merge_sub_retrievals([high, low], replace(CONFIG, max_context_blocks=4))
        docs = [i.chunk.document_id for i in merged.selected]
        assert docs.count("patient_facing/a") == 2
        assert docs.count("patient_facing/b") == 2

    def test_budget_is_a_cap_not_a_quota(self):
        """Leftover slots stay empty rather than filling from a weak pool's tail."""
        short = sub_retrieval(0, [hit("a", 0, 5.0)])
        long = sub_retrieval(1, [hit("b", i, 5.0 - i) for i in range(8)])
        merged = merge_sub_retrievals([short, long], replace(CONFIG, max_context_blocks=8))
        # share = 8 // 2 = 4: one from `short`, four from `long`, and no more.
        assert len(merged.selected) == 5

    def test_shared_chunk_is_kept_once_and_credited_to_both(self):
        shared = hit("a", 0, 5.0)
        first = sub_retrieval(0, [shared])
        second = sub_retrieval(1, [hit("a", 0, 3.0)])
        merged = merge_sub_retrievals([first, second])
        assert len(merged.selected) == 1
        assert merged.chunk_sources["patient_facing/a::0"] == ["sub-question 1", "sub-question 2"]

    def test_sections_follow_the_fixed_tier_order(self):
        merged = merge_sub_retrievals([
            sub_retrieval(0, [hit("x", 0, 5.0, tier="clinical_reference")]),
            sub_retrieval(1, [hit("y", 0, 5.0, tier="wikipedia_general")]),
        ])
        assert merged.sections_included == ["wikipedia_general", "clinical_reference"]

    def test_tier_seen_but_never_accepted_is_reported_rejected(self):
        """A legal tier at -11.29 was once labelled 'included' in a hypertension answer."""
        first = sub_retrieval(0, [hit("a", 0, 5.0)])
        first.tier_scores["legal_case_law"] = -11.29
        merged = merge_sub_retrievals([first])
        assert merged.rejected_tiers == {"legal_case_law": -11.29}
        assert "patient_facing" not in merged.rejected_tiers

    def test_tier_rejected_by_one_part_but_accepted_by_another_is_not_rejected(self):
        rejects = sub_retrieval(0, [hit("a", 0, 5.0)])
        rejects.tier_scores["clinical_reference"] = -9.0
        accepts = sub_retrieval(1, [hit("x", 0, 2.0, tier="clinical_reference")])
        merged = merge_sub_retrievals([rejects, accepts])
        assert "clinical_reference" not in merged.rejected_tiers
        assert merged.tier_scores["clinical_reference"] == 2.0

    def test_nothing_contributing_yields_an_empty_merge(self):
        empty = sub_retrieval(0, [])
        # As select_by_tier reports it: a rejected tier is still scored.
        empty.tier_scores = {"patient_facing": -9.0}
        empty.rejected_tiers = {"patient_facing": -9.0}
        merged = merge_sub_retrievals([empty])
        assert merged.is_empty
        assert merged.rejected_tiers == {"patient_facing": -9.0}


# ------------------------------------------------- prompt is unchanged when single
class TestSinglePassIsUntouched:
    def test_context_has_no_answers_line_without_sources(self):
        context = build_context([hit("a", 0, 5.0)], CONFIG)
        assert "ANSWERS:" not in context.text
        assert context.blocks[0].sub_questions == []

    def test_context_tags_blocks_when_sources_given(self):
        context = build_context(
            [hit("a", 0, 5.0)], CONFIG, {"patient_facing/a::0": ["sub-question 2"]}
        )
        assert "ANSWERS: sub-question 2" in context.text
        assert context.blocks[0].sub_questions == ["sub-question 2"]

    def test_user_prompt_is_byte_identical_without_sub_questions(self):
        base = build_multi_tier_user_prompt("q?", "ctx", ["patient_facing"])
        same = build_multi_tier_user_prompt("q?", "ctx", ["patient_facing"], sub_questions=None)
        assert base == same
        assert "PARTS" not in base

    def test_user_prompt_lists_parts_when_decomposed(self):
        prompt = build_multi_tier_user_prompt(
            "q?", "ctx", ["patient_facing"], sub_questions=["one?", "two?"]
        )
        assert "THIS QUESTION HAS 2 PARTS" in prompt
        assert "(2) two?" in prompt


# ---------------------------------------------------------- pipeline routing
class RecordingRetriever:
    """Returns a result per query and records every query it was asked."""

    def __init__(self, default: list, per_query: dict | None = None):
        self.default, self.per_query, self.queries = default, per_query or {}, []

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None):
        self.queries.append(query)
        return list(self.per_query.get(query, self.default))


class NoCallProvider:
    name, model = "stub", "stub-1"

    def is_available(self):
        return True

    def generate(self, system_prompt, user_prompt):
        return LLMResponse(text="## Overview\nAnswered [1].", provider="stub", model="stub-1")


def pipeline(retriever):
    from src.pipeline import RAGPipeline

    return RAGPipeline(retriever=retriever, provider=NoCallProvider(), config=CONFIG)


class TestPipelineRouting:
    def test_single_intent_question_retrieves_exactly_once(self):
        """No added retrieval cost for the common case."""
        retriever = RecordingRetriever([hit("a", 0, 5.0)])
        answer = pipeline(retriever).answer("What is the boxed warning for metformin?")
        assert len(retriever.queries) == 1
        assert not answer.was_decomposed
        assert answer.decomposition.method == "single"

    def test_decomposed_question_retrieves_whole_plus_each_part(self):
        retriever = RecordingRetriever([hit("a", 0, 5.0)])
        answer = pipeline(retriever).answer(Q67)
        # 1 whole-question gate check + 4 sub-questions.
        assert len(retriever.queries) == 5
        assert retriever.queries[0] == Q67
        assert answer.was_decomposed
        assert len(answer.sub_retrievals) == 4

    def test_whole_question_gate_refuses_before_any_sub_retrieval(self):
        """Decomposition decides WHICH chunks, never WHETHER to answer (q48)."""
        retriever = RecordingRetriever(
            default=[hit("a", 0, 6.0)],               # every part alone looks fine
            per_query={Q67: [hit("a", 0, -9.0)]},     # the question as asked does not
        )
        answer = pipeline(retriever).answer(Q67)
        assert answer.error == "relevance_gate"
        assert answer.generated is False
        assert retriever.queries == [Q67]

    def test_junk_sub_question_contributes_nothing(self):
        parts = decompose_by_rule(Q67).sub_questions
        retriever = RecordingRetriever(
            default=[hit("good", 0, 5.0)],
            per_query={parts[3].query: [hit("junk", 0, -9.0)]},
        )
        answer = pipeline(retriever).answer(Q67)
        assert answer.sub_retrievals[3].gated_out
        assert all(b.document_id != "patient_facing/junk" for b in answer.context.blocks)

    def test_blocks_carry_their_sub_question_tags(self):
        retriever = RecordingRetriever([hit("a", 0, 5.0)])
        answer = pipeline(retriever).answer(Q67)
        assert answer.context.blocks[0].sub_questions
        assert "ANSWERS:" in answer.context.text
