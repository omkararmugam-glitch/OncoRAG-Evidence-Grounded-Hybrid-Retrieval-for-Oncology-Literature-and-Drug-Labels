"""Tests for cross-domain leakage scoring and the closing-line guarantee."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from src.config import TIER_DOMAINS, domain_of
from src.context_builder import ContextBlock
from src.evaluation import (
    evaluate_leakage_question,
    load_leakage_set,
    summarize_leakage,
)
from src.llm_provider import LEGAL_DISCLAIMER, ONCOLOGY_DISCLAIMER
from src.pipeline import RAGPipeline
from src.tier_selection import DOMAIN_SUFFIXES, heading_for, spans_domains


def chunk(tier: str):
    return SimpleNamespace(source_tier=tier, document_id=f"{tier}/doc")


def retrieved(tiers: list[str]):
    return [SimpleNamespace(chunk=chunk(t)) for t in tiers]


def blocks(tiers: list[str]):
    return [
        ContextBlock(
            number=i, chunk_id=f"c{i}", document_id=f"{t}/doc", title="T",
            section="S", source_tier=t, doc_path="p", text="body", score=1.0,
        )
        for i, t in enumerate(tiers, start=1)
    ]


MEDICAL_ONLY = {
    "id": "q", "kind": "medical_only",
    "question": "dose?", "expected_domains": ["medical"],
    "forbidden_domains": ["legal"],
}
AMBIGUOUS = {
    "id": "a", "kind": "ambiguous", "question": "both?",
    "expected_domains": ["medical", "legal"], "forbidden_domains": [],
}


class TestDomainOf:
    def test_every_tier_in_the_corpus_has_a_domain(self):
        for tier in (
            "patient_facing", "clinical_reference", "wikipedia_general",
            "legal_case_law", "legal_reference",
        ):
            assert domain_of(tier) in {"medical", "legal"}

    def test_an_unmapped_tier_is_unknown_not_silently_assigned(self):
        assert "some_new_folder" not in TIER_DOMAINS
        assert domain_of("some_new_folder") == "unknown"


class TestEvaluateLeakageQuestion:
    def test_clean_when_every_stage_stays_in_domain(self):
        row = evaluate_leakage_question(
            MEDICAL_ONLY, retrieved(["clinical_reference"] * 5),
            blocks(["clinical_reference"] * 3), {1, 2}, k=5,
        )
        assert row["retrieval_leaked"] == []
        assert row["context_leaked"] == []
        assert row["citation_leaked"] == []

    def test_detects_leakage_at_retrieval_only(self):
        """Retrieval leaked but the gate caught it - the interesting middle case."""
        row = evaluate_leakage_question(
            MEDICAL_ONLY,
            retrieved(["clinical_reference", "legal_case_law", "patient_facing"]),
            blocks(["clinical_reference"]), {1}, k=5,
        )
        assert row["retrieval_leaked"] == ["legal"]
        assert row["context_leaked"] == []
        assert row["citation_leaked"] == []

    def test_detects_leakage_that_reaches_the_prompt_but_is_not_cited(self):
        row = evaluate_leakage_question(
            MEDICAL_ONLY, retrieved(["clinical_reference"]),
            blocks(["clinical_reference", "legal_reference"]), {1}, k=5,
        )
        assert row["context_leaked"] == ["legal"]
        assert row["citation_leaked"] == []

    def test_detects_leakage_that_is_actually_cited(self):
        row = evaluate_leakage_question(
            MEDICAL_ONLY, retrieved(["clinical_reference"]),
            blocks(["clinical_reference", "legal_reference"]), {1, 2}, k=5,
        )
        assert row["citation_leaked"] == ["legal"]

    def test_respects_the_k_cutoff_at_the_retrieval_stage(self):
        row = evaluate_leakage_question(
            MEDICAL_ONLY,
            retrieved(["clinical_reference"] * 5 + ["legal_case_law"]),
            blocks(["clinical_reference"]), None, k=5,
        )
        assert row["retrieval_leaked"] == []

    def test_citations_are_marked_unscored_when_no_llm_ran(self):
        row = evaluate_leakage_question(
            MEDICAL_ONLY, retrieved(["clinical_reference"]),
            blocks(["clinical_reference"]), None, k=5,
        )
        assert row["scored_citations"] is False
        assert row["citation_domains"] == []

    def test_ambiguous_questions_are_scored_on_coverage_not_leakage(self):
        row = evaluate_leakage_question(
            AMBIGUOUS, retrieved(["legal_case_law"]),
            blocks(["legal_case_law", "wikipedia_general"]), {1, 2}, k=5,
        )
        assert row["context_leaked"] == []
        assert row["expected_domains_missing"] == []

    def test_ambiguous_question_missing_a_domain_is_reported(self):
        row = evaluate_leakage_question(
            AMBIGUOUS, retrieved(["legal_case_law"]),
            blocks(["legal_case_law"]), {1}, k=5,
        )
        assert row["expected_domains_missing"] == ["medical"]


class TestSummarizeLeakage:
    def rows(self, *specs):
        out = []
        for i, (question, retrieved_tiers, block_tiers) in enumerate(specs):
            out.append(
                evaluate_leakage_question(
                    dict(question, id=f"q{i}"), retrieved(retrieved_tiers),
                    blocks(block_tiers), None, k=5,
                )
            )
        return out

    def test_rate_is_over_single_domain_questions_only(self):
        rows = self.rows(
            (MEDICAL_ONLY, ["clinical_reference"], ["clinical_reference"]),
            (MEDICAL_ONLY, ["clinical_reference"], ["legal_reference"]),
            (AMBIGUOUS, ["legal_case_law"], ["legal_case_law", "patient_facing"]),
        )
        summary = summarize_leakage(rows)
        assert summary["n_single_domain"] == 2
        assert summary["n_ambiguous"] == 1
        assert summary["context_leakage_rate"] == pytest.approx(0.5)

    def test_citation_rate_is_none_when_nothing_was_generated(self):
        rows = self.rows((MEDICAL_ONLY, ["clinical_reference"], ["clinical_reference"]))
        assert summarize_leakage(rows)["citation_leakage_rate"] is None

    def test_counts_ambiguous_questions_that_reached_both_domains(self):
        rows = self.rows(
            (AMBIGUOUS, ["legal_case_law"], ["legal_case_law", "patient_facing"]),
            (AMBIGUOUS, ["legal_case_law"], ["legal_case_law"]),
        )
        assert summarize_leakage(rows)["ambiguous_both_domains"] == 1

    def test_breaks_the_rate_down_by_question_kind(self):
        rows = self.rows(
            (MEDICAL_ONLY, ["clinical_reference"], ["legal_reference"]),
            (dict(MEDICAL_ONLY, kind="legal_only",
                  expected_domains=["legal"], forbidden_domains=["medical"]),
             ["legal_case_law"], ["legal_case_law"]),
        )
        by_kind = summarize_leakage(rows)["by_kind"]
        assert by_kind["medical_only"]["context_leakage_rate"] == 1.0
        assert by_kind["legal_only"]["context_leakage_rate"] == 0.0


class TestLoadLeakageSet:
    def test_the_shipped_dataset_loads_and_covers_all_three_kinds(self):
        questions = load_leakage_set()
        kinds = {q["kind"] for q in questions}
        assert kinds == {"medical_only", "legal_only", "ambiguous"}

    def test_every_question_names_a_domain_it_should_use(self, tmp_path):
        """A leakage question with no expectation is a silent pass; reject it."""
        path = tmp_path / "eval.json"
        path.write_text(json.dumps({
            "questions": [],
            "leakage_questions": [
                {"id": "bad", "question": "?", "kind": "medical_only",
                 "expected_domains": [], "forbidden_domains": ["legal"]}
            ],
        }), encoding="utf-8")
        with pytest.raises(ValueError, match="expected_domains is empty"):
            load_leakage_set(path)

    def test_rejects_a_domain_listed_as_both_expected_and_forbidden(self, tmp_path):
        path = tmp_path / "eval.json"
        path.write_text(json.dumps({
            "questions": [],
            "leakage_questions": [
                {"id": "bad", "question": "?", "kind": "medical_only",
                 "expected_domains": ["medical"], "forbidden_domains": ["medical"]}
            ],
        }), encoding="utf-8")
        with pytest.raises(ValueError, match="both expected"):
            load_leakage_set(path)

    def test_a_dataset_without_the_category_still_loads(self, tmp_path):
        path = tmp_path / "eval.json"
        path.write_text(json.dumps({"questions": []}), encoding="utf-8")
        assert load_leakage_set(path) == []


class TestDomainLabelledHeadings:
    def test_single_domain_headings_are_unchanged(self):
        """The pre-legal behaviour must survive exactly."""
        tiers = ["wikipedia_general", "patient_facing", "clinical_reference"]
        assert not spans_domains(tiers)
        for tier in tiers:
            assert heading_for(tier, spans_domains(tiers)) == heading_for(tier, False)
            assert "[" not in heading_for(tier, spans_domains(tiers))

    def test_cross_domain_headings_carry_a_domain_marker(self):
        tiers = ["clinical_reference", "legal_case_law"]
        assert spans_domains(tiers)
        assert heading_for("clinical_reference", True).endswith(
            DOMAIN_SUFFIXES["medical"]
        )
        assert heading_for("legal_case_law", True).endswith(DOMAIN_SUFFIXES["legal"])

    def test_markers_distinguish_the_two_domains(self):
        assert DOMAIN_SUFFIXES["medical"] != DOMAIN_SUFFIXES["legal"]


class TestDisclaimerEnforcement:
    def test_appends_the_oncology_line_when_the_model_omits_it(self):
        text, added = RAGPipeline._ensure_disclaimers("An answer.", ["clinical_reference"])
        assert added == [ONCOLOGY_DISCLAIMER]
        assert text.rstrip().endswith(ONCOLOGY_DISCLAIMER)

    def test_patient_summaries_oblige_the_oncology_line_too(self):
        """PDQ patient summaries describe treatment by stage, so they are not exempt."""
        _text, added = RAGPipeline._ensure_disclaimers("An answer.", ["patient_facing"])
        assert added == [ONCOLOGY_DISCLAIMER]

    def test_the_oncology_line_is_not_duplicated_for_both_pdq_tiers(self):
        _text, added = RAGPipeline._ensure_disclaimers(
            "An answer.", ["patient_facing", "clinical_reference"]
        )
        assert added == [ONCOLOGY_DISCLAIMER]

    def test_the_oncology_line_is_stronger_than_the_drug_label_line(self):
        """Extends, does not weaken: it must say 'not a recommendation' and why."""
        assert "not a recommendation" in ONCOLOGY_DISCLAIMER
        assert "oncologist" in ONCOLOGY_DISCLAIMER
        assert "does not have access" in ONCOLOGY_DISCLAIMER

    def test_appends_the_legal_line_for_either_legal_tier(self):
        for tier in ("legal_reference", "legal_case_law"):
            _text, added = RAGPipeline._ensure_disclaimers("An answer.", [tier])
            assert added == [LEGAL_DISCLAIMER]

    def test_adds_nothing_when_the_model_complied(self):
        answer = f"An answer.\n\n{ONCOLOGY_DISCLAIMER}\n"
        text, added = RAGPipeline._ensure_disclaimers(answer, ["clinical_reference"])
        assert added == []
        assert text == answer

    def test_a_cross_domain_answer_gets_both_lines_medical_first(self):
        text, added = RAGPipeline._ensure_disclaimers(
            "An answer.", ["clinical_reference", "legal_case_law"]
        )
        assert added == [ONCOLOGY_DISCLAIMER, LEGAL_DISCLAIMER]
        assert text.index(ONCOLOGY_DISCLAIMER) < text.index(LEGAL_DISCLAIMER)

    def test_the_legal_line_is_not_duplicated_for_two_legal_tiers(self):
        _text, added = RAGPipeline._ensure_disclaimers(
            "An answer.", ["legal_reference", "legal_case_law"]
        )
        assert added == [LEGAL_DISCLAIMER]

    def test_tiers_that_oblige_nothing_add_nothing(self):
        """An encyclopedia answer about what a therapy IS describes no treatment for anyone."""
        text, added = RAGPipeline._ensure_disclaimers("An answer.", ["wikipedia_general"])
        assert added == []
        assert text == "An answer."
