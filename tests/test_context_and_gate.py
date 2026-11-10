"""Tests for context ordering (Lost in the Middle) and the relevance gate."""

from __future__ import annotations

from dataclasses import dataclass, replace

import pytest

from src.chunking import Chunk
from src.config import CONFIG
from src.context_builder import build_context, reorder_for_position_bias
from src.hybrid_retrieval import RetrievedChunk


def make_chunk(index: int, text: str | None = None) -> Chunk:
    return Chunk(
        chunk_id=f"tier/doc::{index}",
        document_id="tier/doc",
        source_tier="patient_facing",
        title="Doc",
        section=f"S{index}",
        text=text if text is not None else f"unique body text number {index} " * 5,
        doc_path="data/documents/tier/doc.md",
        token_count=25,
    )


def make_retrieved(scores: list[float]) -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk=make_chunk(i),
            score=s,
            method="hybrid+rerank",
            rerank_score=s,
        )
        for i, s in enumerate(scores)
    ]


# ------------------------------------------------------- position reordering
class TestReorderForPositionBias:
    def test_alternates_outward_from_the_ends(self):
        assert reorder_for_position_bias([1, 2, 3, 4, 5]) == [1, 3, 5, 4, 2]

    def test_best_is_first_and_second_best_is_last(self):
        result = reorder_for_position_bias(["a", "b", "c", "d"])
        assert result[0] == "a"
        assert result[-1] == "b"

    def test_weakest_lands_in_the_middle(self):
        """The whole point: least useful material where the model attends least."""
        result = reorder_for_position_bias([1, 2, 3, 4, 5])
        assert result[len(result) // 2] == 5

    def test_short_lists_are_unchanged(self):
        assert reorder_for_position_bias([]) == []
        assert reorder_for_position_bias([1]) == [1]
        assert reorder_for_position_bias([1, 2]) == [1, 2]

    def test_even_length(self):
        assert reorder_for_position_bias([1, 2, 3, 4, 5, 6]) == [1, 3, 5, 6, 4, 2]

    def test_is_a_permutation(self):
        items = list(range(9))
        assert sorted(reorder_for_position_bias(items)) == items


class TestContextOrderingConfig:
    def test_reranked_ordering_is_the_default(self):
        retrieved = make_retrieved([5.0, 4.0, 3.0, 2.0, 1.0])
        context = build_context(retrieved, CONFIG)
        assert [b.score for b in context.blocks] == [5.0, 3.0, 1.0, 2.0, 4.0]

    def test_score_sorted_preserves_best_first(self):
        config = replace(CONFIG, context_ordering="score_sorted")
        retrieved = make_retrieved([5.0, 4.0, 3.0, 2.0, 1.0])
        context = build_context(retrieved, config)
        assert [b.score for b in context.blocks] == [5.0, 4.0, 3.0, 2.0, 1.0]

    def test_citation_numbers_follow_prompt_order(self):
        """[1] must be whatever the model sees first, after reordering."""
        retrieved = make_retrieved([5.0, 4.0, 3.0])
        context = build_context(retrieved, CONFIG)
        assert [b.number for b in context.blocks] == [1, 2, 3]
        assert context.blocks[0].score == 5.0   # best chunk is cited as [1]

    def test_reordering_does_not_change_the_chunk_set(self):
        retrieved = make_retrieved([5.0, 4.0, 3.0, 2.0, 1.0])
        reranked = build_context(retrieved, CONFIG)
        sorted_ctx = build_context(retrieved, replace(CONFIG, context_ordering="score_sorted"))
        assert {b.chunk_id for b in reranked.blocks} == {
            b.chunk_id for b in sorted_ctx.blocks
        }

    def test_invalid_ordering_raises(self):
        with pytest.raises(ValueError, match="CONTEXT_ORDERING"):
            build_context(make_retrieved([1.0, 2.0]), replace(CONFIG, context_ordering="zigzag"))


# -------------------------------------------------------------- relevance gate
class StubProvider:
    """Records whether generate() was called at all."""

    name = "stub"
    called = False

    @property
    def model(self) -> str:
        return "stub-1"

    def is_available(self) -> bool:
        return True

    def generate(self, system_prompt, user_prompt):
        from src.llm_provider import LLMResponse

        StubProvider.called = True
        return LLMResponse(text="## Direct Answer\nAnswered. [1]", provider="stub",
                           model="stub-1")


@dataclass
class FakeRetriever:
    """Returns a fixed result set without loading any index."""

    results: list

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None):
        return list(self.results)


class TestRelevanceGate:
    def _pipeline(self, scores, **overrides):
        """Pipeline with the TIER gate disabled, to isolate the global gate.

        The per-tier gate would otherwise reject the same weak chunks first and
        these tests could not tell which gate fired.
        """
        from src.pipeline import RAGPipeline

        StubProvider.called = False
        overrides.setdefault("tier_relevance_threshold", float("-inf"))
        # These exercise the LEGACY absolute gate; the relative gate is
        # covered separately in TestRelativeGate.
        overrides.setdefault("use_relative_gate", False)
        config = replace(CONFIG, **overrides)
        return RAGPipeline(
            retriever=FakeRetriever(make_retrieved(scores)),
            provider=StubProvider(),
            config=config,
        )

    def test_strong_context_reaches_the_llm(self):
        answer = self._pipeline([5.0, 1.0, 0.0]).answer("q")
        assert StubProvider.called is True
        assert answer.generated is True
        assert answer.error is None

    def test_weak_context_is_refused_without_calling_the_llm(self):
        answer = self._pipeline([-9.0, -9.5, -10.0]).answer("q")
        assert StubProvider.called is False, "the LLM must not be called at all"
        assert answer.generated is False
        assert answer.error == "relevance_gate"

    def test_refusal_uses_the_standard_sentence(self):
        from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE

        answer = self._pipeline([-9.0]).answer("q")
        assert INSUFFICIENT_CONTEXT_MESSAGE in answer.answer

    def test_refusal_explains_itself_with_numbers(self):
        answer = self._pipeline([-9.0]).answer("q")
        assert "-9.00" in answer.answer
        assert "relevance threshold" in answer.answer.lower()

    def test_gate_score_is_recorded(self):
        assert self._pipeline([-9.0]).answer("q").gate_score == pytest.approx(-9.0)

    def test_gate_can_be_disabled(self):
        answer = self._pipeline([-9.0], use_relevance_gate=False).answer("q")
        assert StubProvider.called is True
        assert answer.generated is True

    def test_threshold_is_configurable(self):
        """A score that passes at -6.0 must fail at -2.0."""
        assert self._pipeline([-4.0]).answer("q").generated is True
        answer = self._pipeline([-4.0], relevance_threshold=-2.0).answer("q")
        assert answer.error == "relevance_gate"

    def test_only_the_top_score_is_gated(self):
        """Weak tail chunks must not block an otherwise strong result."""
        answer = self._pipeline([5.0, -20.0, -30.0]).answer("q")
        assert answer.generated is True

    def test_gate_stands_down_without_rerank_scores(self):
        """Fused RRF scores carry no absolute meaning, so nothing to gate on."""
        from src.pipeline import RAGPipeline

        StubProvider.called = False
        retrieved = [
            RetrievedChunk(chunk=make_chunk(i), score=0.03, method="hybrid",
                           rerank_score=None)
            for i in range(3)
        ]
        answer = RAGPipeline(
            retriever=FakeRetriever(retrieved), provider=StubProvider(), config=CONFIG
        ).answer("q")
        assert StubProvider.called is True
        assert answer.gate_score is None


# ---------------------------------------------------------------------------
# Per-tier selection for sectioned answers
# ---------------------------------------------------------------------------
from src.tier_selection import TIER_ORDER, select_by_tier  # noqa: E402


def tiered(entries: list[tuple[str, float]]) -> list[RetrievedChunk]:
    """Build reranked chunks as (tier, score), best-first."""
    out = []
    for index, (tier, score) in enumerate(entries):
        chunk = make_chunk(index)
        chunk.source_tier = tier
        chunk.chunk_id = f"{tier}/doc::{index}"
        chunk.document_id = f"{tier}/doc"
        out.append(
            RetrievedChunk(chunk=chunk, score=score, method="hybrid+rerank",
                           rerank_score=score)
        )
    return sorted(out, key=lambda c: c.rerank_score, reverse=True)


class TestTierSelection:
    def _cfg(self, **kw):
        kw.setdefault("tier_relevance_threshold", -3.0)
        kw.setdefault("use_relative_gate", False)   # legacy absolute path
        return replace(CONFIG, **kw)

    def test_all_three_tiers_pass(self):
        """Passing tiers come back in DISPLAY order, not in score order.

        Asserted against the display-ordered subset rather than against
        TIER_ORDER itself: TIER_ORDER grew from three entries to five when the
        legal tiers were added, and a test that compares to the whole constant
        is really asserting how many tiers the corpus has, which is not what
        this test is about.
        """
        fed = {"patient_facing", "clinical_reference", "wikipedia_general"}
        sel = select_by_tier(
            tiered([("patient_facing", 5.0), ("clinical_reference", 1.0),
                    ("wikipedia_general", -1.0)]), self._cfg())
        assert sel.sections_included == [t for t in TIER_ORDER if t in fed]

    def test_weak_tier_is_rejected(self):
        sel = select_by_tier(
            tiered([("patient_facing", 7.0), ("clinical_reference", -9.0)]),
            self._cfg())
        assert sel.sections_included == ["patient_facing"]
        assert "clinical_reference" in sel.rejected_tiers

    def test_rejected_tier_contributes_no_chunks(self):
        """A rejected tier must be uncitable, not merely unlabelled."""
        sel = select_by_tier(
            tiered([("patient_facing", 7.0), ("clinical_reference", -9.0)]),
            self._cfg())
        assert all(c.chunk.source_tier == "patient_facing" for c in sel.selected)

    def test_sections_follow_display_order_not_score_order(self):
        sel = select_by_tier(
            tiered([("clinical_reference", 9.0), ("wikipedia_general", 2.0),
                    ("patient_facing", 5.0)]), self._cfg())
        assert sel.sections_included == [
            "wikipedia_general", "patient_facing", "clinical_reference"
        ]

    def test_tier_top_k_caps_each_tier(self):
        sel = select_by_tier(
            tiered([("patient_facing", 9.0), ("patient_facing", 8.0),
                    ("patient_facing", 7.0), ("patient_facing", 6.0),
                    ("patient_facing", 5.0)]), self._cfg(tier_top_k=2))
        assert len(sel.selected) == 2

    def test_total_cap_applies_across_tiers(self):
        sel = select_by_tier(
            tiered([("patient_facing", 9.0), ("patient_facing", 8.0),
                    ("clinical_reference", 7.0), ("clinical_reference", 6.0),
                    ("wikipedia_general", 5.0), ("wikipedia_general", 4.0)]),
            self._cfg(tier_top_k=3, max_context_blocks=3))
        assert len(sel.selected) == 3

    def test_sections_recomputed_after_the_cap(self):
        """A tier cut entirely by the cap must NOT be announced as a section.

        Otherwise the answer promises a heading with nothing behind it - the
        exact empty-section failure this feature exists to avoid.
        """
        sel = select_by_tier(
            tiered([("patient_facing", 9.0), ("patient_facing", 8.0),
                    ("wikipedia_general", -2.9)]),
            self._cfg(tier_top_k=3, max_context_blocks=2))
        assert sel.sections_included == ["patient_facing"]
        assert "wikipedia_general" not in {c.chunk.source_tier for c in sel.selected}

    def test_weak_chunks_inside_a_passing_tier_are_dropped(self):
        sel = select_by_tier(
            tiered([("patient_facing", 7.0), ("patient_facing", -9.0)]),
            self._cfg())
        assert len(sel.selected) == 1

    def test_every_tier_rejected_yields_empty_selection(self):
        sel = select_by_tier(
            tiered([("patient_facing", -8.0), ("clinical_reference", -9.0)]),
            self._cfg())
        assert sel.is_empty
        assert sel.sections_included == []

    def test_gate_off_disables_tier_gating_too(self):
        """USE_RELEVANCE_GATE=false must turn off ALL score gating."""
        sel = select_by_tier(
            tiered([("patient_facing", -8.0), ("clinical_reference", -9.0)]),
            self._cfg(use_relevance_gate=False))
        assert not sel.is_empty
        assert len(sel.sections_included) == 2

    def test_empty_input(self):
        assert select_by_tier([], self._cfg()).is_empty

    def test_tier_scores_record_the_best_per_tier(self):
        sel = select_by_tier(
            tiered([("patient_facing", 7.0), ("patient_facing", 2.0),
                    ("clinical_reference", -9.0)]), self._cfg())
        assert sel.tier_scores["patient_facing"] == pytest.approx(7.0)
        assert sel.tier_scores["clinical_reference"] == pytest.approx(-9.0)


# ---------------------------------------------------------------------------
# Section boost for treatment-seeking questions (diagnosed fix, task 10)
# ---------------------------------------------------------------------------
from src.reranker import ANSWER_SECTIONS, wants_treatment_info  # noqa: E402


class TestTreatmentIntent:
    @pytest.mark.parametrize("query", [
        "What medication is typically used to manage hypertension?",
        "Which medicines are first-line for treating high blood pressure?",
        "What is the first medicine offered for type 2 diabetes and how is it dosed?",
        "Which reflux medicine must be taken before a meal?",
        "How is a migraine attack treated?",
        "What drug is indicated for asthma?",
    ])
    def test_fires_on_treatment_questions(self, query):
        assert wants_treatment_info(query) is True

    @pytest.mark.parametrize("query", [
        "What are the symptoms of a common cold?",
        "What is the boxed warning for metformin?",
        "At what eGFR is metformin contraindicated?",
        "What are the red flag symptoms of back pain?",
        "Why does lisinopril cause a dry cough?",
        "What is herd immunity?",
        "What are the adverse reactions of ibuprofen?",
    ])
    def test_does_not_fire_otherwise(self, query):
        """Must not promote Indications over the content actually asked for."""
        assert wants_treatment_info(query) is False


class TestSectionBoost:
    """The boost is applied in CrossEncoderReranker.rerank with a stub model."""

    class StubCE:
        def __init__(self, scores):
            self.scores = scores

        def predict(self, pairs):
            return self.scores[: len(pairs)]

    def _rerank(self, query, sections, scores, **overrides):
        """The boost now defaults OFF, so these tests opt in explicitly."""
        from src.reranker import CrossEncoderReranker

        overrides.setdefault("use_section_boost", True)
        config = replace(CONFIG, **overrides)
        reranker = CrossEncoderReranker(config)
        reranker._model = self.StubCE(scores)

        candidates = []
        for i, section in enumerate(sections):
            chunk = make_chunk(i, text=f"hypertension lisinopril content {i}")
            chunk.section = section
            candidates.append(
                RetrievedChunk(chunk=chunk, score=0.0, method="hybrid")
            )
        return reranker.rerank(query, candidates, top_k=len(sections))

    def test_boosts_indications_on_a_treatment_question(self):
        out = self._rerank(
            "What medication is used to treat hypertension?",
            ["Indications and Usage", "Drug Interactions"],
            [-4.77, -3.81],
        )
        by = {c.chunk.section: c for c in out}
        assert by["Indications and Usage"].rerank_boost == pytest.approx(2.0)
        assert by["Drug Interactions"].rerank_boost == 0.0

    def test_boost_reverses_the_reported_ordering(self):
        """The exact bug: Drug Interactions outranked Indications."""
        out = self._rerank(
            "What medication is used to treat hypertension?",
            ["Drug Interactions", "Indications and Usage"],
            [-3.81, -4.77],
        )
        assert out[0].chunk.section == "Indications and Usage"

    def test_dosage_sections_are_boosted_too(self):
        out = self._rerank(
            "What medication is used to treat hypertension?",
            ["Dosage and Administration > Renal impairment"],
            [-4.0],
        )
        assert out[0].rerank_boost == pytest.approx(2.0)

    def test_no_boost_without_treatment_intent(self):
        out = self._rerank(
            "What are the adverse reactions of ibuprofen?",
            ["Indications and Usage", "Adverse Reactions"],
            [-4.77, -3.81],
        )
        assert all(c.rerank_boost == 0.0 for c in out)

    def test_no_boost_when_the_chunk_shares_no_content_word(self):
        from src.reranker import CrossEncoderReranker

        reranker = CrossEncoderReranker(replace(CONFIG, use_section_boost=True))
        reranker._model = self.StubCE([-4.0])
        chunk = make_chunk(0, text="amoxicillin otitis media sinusitis dosing")
        chunk.section = "Indications and Usage"
        out = reranker.rerank(
            "What medication is used to treat hypertension?",
            [RetrievedChunk(chunk=chunk, score=0.0, method="hybrid")],
            top_k=1,
        )
        assert out[0].rerank_boost == 0.0

    def test_boost_is_off_by_default_now(self):
        """Contextual prefixing replaced the boost; it must not be relied on."""
        assert CONFIG.use_section_boost is False

    def test_boost_can_be_disabled(self):
        out = self._rerank(
            "What medication is used to treat hypertension?",
            ["Indications and Usage"], [-4.77],
            use_section_boost=False,
        )
        assert out[0].rerank_boost == 0.0
        assert out[0].rerank_score == pytest.approx(-4.77)

    def test_base_score_is_preserved_for_the_trace(self):
        out = self._rerank(
            "What medication is used to treat hypertension?",
            ["Indications and Usage"], [-4.77],
        )
        assert out[0].rerank_base_score == pytest.approx(-4.77)
        assert out[0].rerank_score == pytest.approx(-2.77)

    def test_answer_sections_constant(self):
        assert "indications" in ANSWER_SECTIONS and "dosage" in ANSWER_SECTIONS


# ---------------------------------------------------------------------------
# RELATIVE relevance gate (task 13)
# ---------------------------------------------------------------------------
class TestRelativeGate:
    """The bar is set from the pool's own top score, not a fixed number.

    Cross-encoder logits have no stable absolute meaning: a multi-part question
    drags every candidate down together. What stays informative is the gap to
    the best chunk in the same retrieval.
    """

    def _cfg(self, **kw):
        kw.setdefault("use_relative_gate", True)
        kw.setdefault("relative_margin", 9.0)
        kw.setdefault("absolute_floor", -8.0)
        kw.setdefault("tier_top_k", 3)
        return replace(CONFIG, **kw)

    def test_same_gap_survives_a_uniform_downward_shift(self):
        """The property the absolute gate lacked.

        A four-part question shifts every score down together. Relative spacing
        is unchanged, so the verdict must be unchanged too.
        """
        high = select_by_tier(
            tiered([("patient_facing", 5.0), ("clinical_reference", 0.0)]), self._cfg())
        low = select_by_tier(
            tiered([("patient_facing", -1.0), ("clinical_reference", -6.0)]), self._cfg())
        assert high.sections_included == low.sections_included == [
            "patient_facing", "clinical_reference"
        ]

    def test_absolute_gate_would_have_flipped_that_same_pair(self):
        """Contrast: the old gate calls the identical gap differently."""
        absolute = replace(CONFIG, use_relative_gate=False,
                           tier_relevance_threshold=-3.0, tier_top_k=3)
        high = select_by_tier(
            tiered([("patient_facing", 5.0), ("clinical_reference", 0.0)]), absolute)
        low = select_by_tier(
            tiered([("patient_facing", -1.0), ("clinical_reference", -6.0)]), absolute)
        assert high.sections_included == ["patient_facing", "clinical_reference"]
        assert low.sections_included == ["patient_facing"]   # same gap, dropped

    def test_clear_outlier_is_still_rejected(self):
        sel = select_by_tier(
            tiered([("patient_facing", 6.0), ("clinical_reference", -5.0)]),
            self._cfg(relative_margin=4.0))
        assert sel.sections_included == ["patient_facing"]
        assert "clinical_reference" in sel.rejected_tiers

    def test_absolute_floor_rejects_nonsense_even_when_relatively_close(self):
        """A uniformly terrible pool must not pass just because it is uniform."""
        sel = select_by_tier(
            tiered([("patient_facing", -9.0), ("clinical_reference", -10.0)]),
            self._cfg())
        assert sel.is_empty

    def test_floor_is_a_floor_not_the_deciding_bar(self):
        """Above the floor, the relative rule decides - the floor only backstops."""
        sel = select_by_tier(
            tiered([("patient_facing", -1.0), ("clinical_reference", -7.5)]),
            self._cfg())
        assert sel.sections_included == ["patient_facing", "clinical_reference"]

    def test_margin_widens_what_is_kept(self):
        narrow = select_by_tier(
            tiered([("patient_facing", 5.0), ("clinical_reference", -1.0)]),
            self._cfg(relative_margin=3.0))
        wide = select_by_tier(
            tiered([("patient_facing", 5.0), ("clinical_reference", -1.0)]),
            self._cfg(relative_margin=9.0))
        assert narrow.sections_included == ["patient_facing"]
        assert wide.sections_included == ["patient_facing", "clinical_reference"]

    def test_gate_off_still_disables_everything(self):
        sel = select_by_tier(
            tiered([("patient_facing", -20.0), ("clinical_reference", -30.0)]),
            self._cfg(use_relevance_gate=False))
        assert not sel.is_empty


# ------------------------------------------------- the step-25 ordering fix
class TestBudgetIsAppliedBeforeReordering:
    """The context budget must cut the WEAKEST material, not the rank-2 chunk.

    THE BUG THIS PROTECTS AGAINST. Position reordering puts the best chunk
    first and the SECOND-best LAST. If the budget is applied after reordering,
    truncation cuts from the end - so the second-best chunk is the first thing
    dropped whenever the context overflows. On a factor-sectioned answer the
    merge interleaves factors, so rank 2 is the second factor's best chunk:
    measured on "relapsed or refractory AML with a FLT3 mutation", all three
    "Treatment of Refractory or Recurrent AML" chunks were cut while the
    weakest chunk in the pool survived, and the relapsed factor vanished.

    The fix is one line of ordering, and nothing tested it. These do.
    """

    def _tight_budget(self, blocks_that_fit: int) -> int:
        """A budget that admits roughly `blocks_that_fit` of make_chunk()."""
        retrieved = make_retrieved([1.0])
        one = build_context(retrieved, replace(CONFIG, max_context_chars=10 ** 6))
        return len(one.text) * blocks_that_fit + 10

    def test_truncation_drops_the_weakest_not_the_second_best(self):
        retrieved = make_retrieved([5.0, 4.0, 3.0, 2.0, 1.0])
        config = replace(CONFIG, max_context_chars=self._tight_budget(3))
        context = build_context(retrieved, config)

        kept = {block.chunk_id for block in context.blocks}
        best = retrieved[0].chunk.chunk_id
        second = retrieved[1].chunk.chunk_id
        weakest = retrieved[-1].chunk.chunk_id

        assert best in kept, "the top chunk must always survive"
        assert second in kept, (
            "the rank-2 chunk was dropped - the budget is being applied after "
            "position reordering again"
        )
        assert weakest not in kept, "truncation should cut the weakest material"

    def test_the_survivors_are_a_prefix_of_the_best_first_order(self):
        """Whatever fits must be the top-k by score, in any arrangement."""
        retrieved = make_retrieved([9.0, 8.0, 7.0, 6.0, 5.0, 4.0])
        config = replace(CONFIG, max_context_chars=self._tight_budget(4))
        context = build_context(retrieved, config)

        kept = {block.chunk_id for block in context.blocks}
        expected = {item.chunk.chunk_id for item in retrieved[: len(kept)]}
        assert kept == expected

    def test_a_single_oversized_block_is_still_admitted(self):
        """An empty context is worse than a slightly over-budget one."""
        retrieved = make_retrieved([1.0])
        context = build_context(retrieved, replace(CONFIG, max_context_chars=5))
        assert len(context.blocks) == 1


# ------------------------------------------- no raw tier key in a block
class TestNoRawTierKeyReachesThePrompt:
    """A rendered block must not contain a corpus folder name anywhere.

    MEASURED, TWICE. The raw key was on the TIER line, so 3 of 3 answers
    printed it. It was removed, and 97.4% of 78 generated answers still
    printed it - because every block also carried
    `FILE: data/documents/clinical_reference/...` and the model read the
    folder out of the path.

    One leak with two sources. This test asserts the property rather than
    the two lines, so a third source is caught by construction instead of
    by another 97% measurement."""

    def test_no_tier_key_appears_in_the_rendered_context(self):
        from src.config import TIER_LABELS

        retrieved = make_retrieved([5.0, 4.0])
        for tier in TIER_LABELS:
            for item in retrieved:
                item.chunk.source_tier = tier
                item.chunk.doc_path = f"data/documents/{tier}/doc.md"
            context = build_context(retrieved)
            for key in TIER_LABELS:
                assert key not in context.text, (
                    f"the raw tier key {key!r} reached the prompt"
                )

    def test_the_display_label_and_the_filename_are_still_there(self):
        """Removing the key must not remove the provenance."""
        from src.config import TIER_LABELS

        retrieved = make_retrieved([5.0])
        retrieved[0].chunk.source_tier = "clinical_reference"
        retrieved[0].chunk.doc_path = (
            "data/documents/clinical_reference/breast_cancer.md"
        )
        context = build_context(retrieved)
        assert TIER_LABELS["clinical_reference"] in context.text
        assert "breast_cancer.md" in context.text

