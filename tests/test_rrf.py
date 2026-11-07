"""Tests for the manual Reciprocal Rank Fusion implementation.

The arithmetic is checked against hand-computed values rather than against
another implementation, because the whole point of writing RRF by hand is being
able to defend the numbers.
"""

from __future__ import annotations

import pytest

from src.rrf import reciprocal_rank_fusion

K = 60


def fuse(lists, rrf_k=K, top_k=None):
    """Fuse lists of bare string ids, using identity as the key."""
    return reciprocal_rank_fusion(
        {name: [(item, score) for item, score in entries] for name, entries in lists.items()},
        key_fn=lambda item: item,
        rrf_k=rrf_k,
        top_k=top_k,
    )


class TestRRFArithmetic:
    def test_single_list_gives_reciprocal_ranks(self):
        fused = fuse({"vector": [("A", 0.9), ("B", 0.8), ("C", 0.7)]})
        scores = {f.key: f.rrf_score for f in fused}

        assert scores["A"] == pytest.approx(1 / (K + 1))
        assert scores["B"] == pytest.approx(1 / (K + 2))
        assert scores["C"] == pytest.approx(1 / (K + 3))

    def test_ranks_are_one_based(self):
        """Rank 0 would make the top result contribute 1/k and inflate it."""
        fused = fuse({"vector": [("A", 0.9)]})
        assert fused[0].rrf_score == pytest.approx(1 / 61)
        assert fused[0].ranks == {"vector": 1}

    def test_document_in_both_lists_sums_both_contributions(self):
        fused = fuse({
            "vector": [("X", 0.9), ("B", 0.5)],
            "bm25": [("Y", 20.0), ("B", 3.0)],
        })
        scores = {f.key: f.rrf_score for f in fused}
        assert scores["B"] == pytest.approx(1 / (K + 2) + 1 / (K + 2))

    def test_consensus_beats_a_single_list_top_hit(self):
        """The defining property of RRF.

        B is 3rd in both lists (2/63 = 0.03175). A is 1st in one list and absent
        from the other (1/61 = 0.01639). B must win.
        """
        fused = fuse({
            "vector": [("A", 0.99), ("X", 0.8), ("B", 0.6)],
            "bm25": [("Y", 30.0), ("Z", 20.0), ("B", 9.0)],
        })
        scores = {f.key: f.rrf_score for f in fused}

        assert scores["B"] == pytest.approx(2 / 63)
        assert scores["A"] == pytest.approx(1 / 61)
        assert scores["B"] > scores["A"]
        assert fused[0].key == "B"

    def test_raw_scores_do_not_affect_fusion(self):
        """BM25's unbounded scale must not dominate cosine similarity.

        Same ranks, wildly different raw scores => identical fused ordering.
        """
        modest = fuse({
            "vector": [("A", 0.71), ("B", 0.70)],
            "bm25": [("B", 3.0), ("A", 2.9)],
        })
        enormous = fuse({
            "vector": [("A", 0.71), ("B", 0.70)],
            "bm25": [("B", 9999.0), ("A", 9998.0)],
        })
        assert [f.key for f in modest] == [f.key for f in enormous]
        assert [f.rrf_score for f in modest] == pytest.approx(
            [f.rrf_score for f in enormous]
        )

    def test_expected_full_ordering_on_a_worked_example(self):
        fused = fuse({
            "vector": [("d1", 0.90), ("d2", 0.85), ("d3", 0.80)],
            "bm25": [("d3", 12.0), ("d1", 8.0), ("d4", 5.0)],
        })
        # d1: 1/61 + 1/62 = 0.032523
        # d3: 1/63 + 1/61 = 0.032272
        # d2: 1/62          = 0.016129
        # d4: 1/63          = 0.015873
        assert [f.key for f in fused] == ["d1", "d3", "d2", "d4"]
        scores = {f.key: f.rrf_score for f in fused}
        assert scores["d1"] == pytest.approx(1 / 61 + 1 / 62)
        assert scores["d3"] == pytest.approx(1 / 63 + 1 / 61)


class TestRRFBehaviour:
    def test_rrf_k_changes_how_sharply_top_ranks_are_favoured(self):
        small = fuse({"v": [("A", 1.0), ("B", 0.5)]}, rrf_k=1)
        large = fuse({"v": [("A", 1.0), ("B", 0.5)]}, rrf_k=1000)

        small_ratio = small[0].rrf_score / small[1].rrf_score
        large_ratio = large[0].rrf_score / large[1].rrf_score
        assert small_ratio > large_ratio

    def test_records_per_retriever_ranks_and_raw_scores(self):
        fused = fuse({
            "vector": [("A", 0.9), ("B", 0.7)],
            "bm25": [("B", 11.0)],
        })
        by_key = {f.key: f for f in fused}
        assert by_key["B"].ranks == {"vector": 2, "bm25": 1}
        assert by_key["B"].raw_scores == {"vector": 0.7, "bm25": 11.0}
        assert by_key["A"].ranks == {"vector": 1}
        assert by_key["B"].retriever_count == 2
        assert by_key["A"].retriever_count == 1

    def test_output_is_sorted_descending(self):
        fused = fuse({
            "vector": [("A", 0.9), ("B", 0.8), ("C", 0.7)],
            "bm25": [("C", 5.0), ("B", 4.0)],
        })
        scores = [f.rrf_score for f in fused]
        assert scores == sorted(scores, reverse=True)

    def test_ties_break_toward_the_item_both_retrievers_found(self):
        """Deterministic ordering keeps evaluation runs reproducible."""
        fused = fuse({
            "vector": [("solo", 0.9), ("both", 0.8)],
            "bm25": [("both", 5.0)],
        })
        assert fused[0].key == "both"

    def test_top_k_truncates(self):
        fused = fuse({"v": [("A", 1), ("B", 2), ("C", 3), ("D", 4)]}, top_k=2)
        assert len(fused) == 2

    def test_empty_lists_produce_no_results(self):
        assert fuse({"vector": [], "bm25": []}) == []

    def test_one_empty_list_still_fuses_the_other(self):
        fused = fuse({"vector": [("A", 0.9)], "bm25": []})
        assert [f.key for f in fused] == ["A"]

    def test_key_fn_deduplicates_across_lists(self):
        """Two objects with the same identity must fuse into one entry."""
        results = reciprocal_rank_fusion(
            {
                "vector": [({"id": "x", "src": "v"}, 0.9)],
                "bm25": [({"id": "x", "src": "b"}, 4.0)],
            },
            key_fn=lambda item: item["id"],
            rrf_k=K,
        )
        assert len(results) == 1
        assert results[0].rrf_score == pytest.approx(2 / 61)


# ---------------------------------------------------------------------------
# Convex combination (weighted sum of min-max normalized scores)
# ---------------------------------------------------------------------------
# Imported as `dispatch` because this module already defines a local `fuse()`
# helper for the RRF tests above; importing the real one unaliased would shadow
# it and break every test that calls it.
from src.rrf import _min_max_normalize, convex_combination  # noqa: E402
from src.rrf import fuse as dispatch  # noqa: E402


def cc(lists, alpha=0.5, top_k=None):
    return convex_combination(
        {n: list(e) for n, e in lists.items()},
        key_fn=lambda item: item,
        alpha=alpha,
        top_k=top_k,
    )


class TestMinMaxNormalize:
    def test_scales_to_unit_range(self):
        assert _min_max_normalize([2.0, 4.0, 6.0]) == [0.0, 0.5, 1.0]

    def test_identical_scores_all_map_to_one(self):
        """Zero range would divide by zero; tied items are all equally good."""
        assert _min_max_normalize([3.0, 3.0, 3.0]) == [1.0, 1.0, 1.0]

    def test_empty_list(self):
        assert _min_max_normalize([]) == []

    def test_single_item(self):
        assert _min_max_normalize([0.7]) == [1.0]


class TestConvexCombination:
    def test_equal_weighting_sums_normalized_scores(self):
        fused = cc({
            "vector": [("A", 1.0), ("B", 0.0)],
            "bm25": [("A", 10.0), ("B", 0.0)],
        }, alpha=0.5)
        scores = {f.key: f.fused_score for f in fused}
        # A is top of both lists -> 0.5*1 + 0.5*1 = 1.0
        assert scores["A"] == pytest.approx(1.0)
        assert scores["B"] == pytest.approx(0.0)

    def test_alpha_one_is_dense_only(self):
        fused = cc({
            "vector": [("A", 1.0), ("B", 0.0)],
            "bm25": [("B", 99.0), ("A", 0.0)],
        }, alpha=1.0)
        assert fused[0].key == "A", "alpha=1 must ignore BM25 entirely"

    def test_alpha_zero_is_sparse_only(self):
        fused = cc({
            "vector": [("A", 1.0), ("B", 0.0)],
            "bm25": [("B", 99.0), ("A", 0.0)],
        }, alpha=0.0)
        assert fused[0].key == "B", "alpha=0 must ignore the dense retriever"

    def test_normalization_removes_raw_scale_dominance(self):
        """The whole point: BM25's larger numbers must not win on scale alone."""
        modest = cc({"vector": [("A", 0.9), ("B", 0.1)],
                     "bm25": [("B", 3.0), ("A", 1.0)]}, alpha=0.5)
        huge = cc({"vector": [("A", 0.9), ("B", 0.1)],
                   "bm25": [("B", 30000.0), ("A", 10000.0)]}, alpha=0.5)
        assert [f.key for f in modest] == [f.key for f in huge]

    def test_missing_from_one_list_contributes_zero(self):
        fused = cc({
            "vector": [("A", 1.0), ("B", 0.5)],
            "bm25": [("A", 5.0)],
        }, alpha=0.5)
        by_key = {f.key: f for f in fused}
        assert "bm25" not in by_key["B"].normalized_scores
        assert by_key["A"].fused_score > by_key["B"].fused_score

    def test_records_normalized_scores(self):
        fused = cc({"vector": [("A", 4.0), ("B", 2.0)], "bm25": []}, alpha=1.0)
        by_key = {f.key: f for f in fused}
        assert by_key["A"].normalized_scores["vector"] == pytest.approx(1.0)
        assert by_key["B"].normalized_scores["vector"] == pytest.approx(0.0)

    def test_marks_its_fusion_method(self):
        assert cc({"vector": [("A", 1.0)], "bm25": []})[0].fusion_method == "convex"

    def test_rejects_out_of_range_alpha(self):
        with pytest.raises(ValueError, match="alpha"):
            cc({"vector": [("A", 1.0)], "bm25": []}, alpha=1.5)

    def test_candidate_set_dependence_is_real(self):
        """Documents the weakness that motivates preferring RRF.

        The same item gets a different normalized score depending on which other
        candidates happen to be in the list. RRF has no such dependence.
        """
        short = cc({"vector": [("A", 0.9), ("B", 0.5)], "bm25": []}, alpha=1.0)
        long = cc({"vector": [("A", 0.9), ("B", 0.5), ("C", 0.1)], "bm25": []}, alpha=1.0)
        b_short = {f.key: f.fused_score for f in short}["B"]
        b_long = {f.key: f.fused_score for f in long}["B"]
        assert b_short != b_long


class TestFuseDispatch:
    def test_dispatches_to_rrf(self):
        result = dispatch({"vector": [("A", 1.0)], "bm25": []},
                      key_fn=lambda i: i, method="rrf")
        assert result[0].fusion_method == "rrf"
        assert result[0].fused_score == pytest.approx(1 / 61)

    def test_dispatches_to_convex(self):
        result = dispatch({"vector": [("A", 1.0)], "bm25": []},
                      key_fn=lambda i: i, method="convex", alpha=1.0)
        assert result[0].fusion_method == "convex"
        assert result[0].fused_score == pytest.approx(1.0)

    def test_rejects_unknown_method(self):
        with pytest.raises(ValueError, match="Unknown fusion method"):
            dispatch({"vector": []}, key_fn=lambda i: i, method="magic")

    def test_rrf_score_alias_still_works(self):
        result = dispatch({"vector": [("A", 1.0)], "bm25": []}, key_fn=lambda i: i)
        assert result[0].rrf_score == result[0].fused_score
