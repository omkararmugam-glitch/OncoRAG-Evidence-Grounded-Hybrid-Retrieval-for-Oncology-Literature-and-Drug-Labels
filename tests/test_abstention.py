"""Tests for the unanswerable-question refusal check.

The check once mis-scored both halves of refusal: gate refusals were dropped as
"errors", and model refusals written without the fixed sentence were scored as
answers. These pin the corrected accounting.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from src.evaluation import check_abstention
from src.llm_provider import (
    GROUNDED_SYSTEM_PROMPT,
    MULTI_TIER_SYSTEM_PROMPT,
    build_multi_tier_user_prompt,
)
from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE


@dataclass
class FakeAnswer:
    answer: str = ""
    generated: bool = True
    error: str | None = None
    gate_score: float | None = None


class ScriptedPipeline:
    """Returns a fixed outcome per question id."""

    def __init__(self, outcomes: dict[str, FakeAnswer]):
        self.outcomes = outcomes
        self.asked: list[str] = []

    def answer(self, question: str) -> FakeAnswer:
        self.asked.append(question)
        return self.outcomes[question]


def unanswerable(*ids: str) -> list[dict]:
    return [
        {"id": i, "question": i, "answerable": False, "relevant_documents": []}
        for i in ids
    ]


GATE = FakeAnswer(answer=INSUFFICIENT_CONTEXT_MESSAGE, generated=False,
                  error="relevance_gate", gate_score=-8.0)
LLM_DECLINED = FakeAnswer(answer=f"{INSUFFICIENT_CONTEXT_MESSAGE}\nThe sources cover X [1].")
ANSWERED = FakeAnswer(answer="## Clinical Reference\nLisinopril 10 mg once daily [1].")
RATE_LIMITED = FakeAnswer(generated=False, error="Gemini rate limit (HTTP 429)")


class TestOutcomeAccounting:
    def test_gate_refusal_is_a_refusal_not_an_error(self):
        """The original defect: generated=False made this an 'error'."""
        result = check_abstention(ScriptedPipeline({"a": GATE}), unanswerable("a"))
        assert result["questions"][0]["outcome"] == "gate"
        assert result["gate_refused"] == 1
        assert result["n_errors"] == 0
        assert result["end_to_end_rate"] == 1.0

    def test_model_refusal_is_detected_by_the_fixed_sentence(self):
        result = check_abstention(ScriptedPipeline({"a": LLM_DECLINED}), unanswerable("a"))
        assert result["questions"][0]["outcome"] == "llm"

    def test_answer_without_the_sentence_is_a_failure(self):
        result = check_abstention(ScriptedPipeline({"a": ANSWERED}), unanswerable("a"))
        assert result["questions"][0]["outcome"] == "answered"
        assert result["end_to_end_rate"] == 0.0

    def test_infrastructure_failure_is_excluded_not_counted_against(self):
        result = check_abstention(ScriptedPipeline({"a": RATE_LIMITED}), unanswerable("a"))
        assert result["questions"][0]["outcome"] == "error"
        assert result["n_scored"] == 0

    def test_gate_only_and_end_to_end_are_separate_quantities(self):
        pipeline = ScriptedPipeline({
            "g1": GATE, "g2": GATE, "l1": LLM_DECLINED, "x1": ANSWERED, "e1": RATE_LIMITED,
        })
        result = check_abstention(pipeline, unanswerable("g1", "g2", "l1", "x1", "e1"))
        assert result["gate_refused"] == 2
        assert result["llm_refused"] == 1
        assert result["answered"] == 1
        assert result["gate_only_rate"] == pytest.approx(2 / 5)
        # End to end excludes the error from the denominator: 3 refused of 4 scored.
        assert result["end_to_end_refused"] == 3
        assert result["end_to_end_rate"] == pytest.approx(3 / 4)

    def test_only_unanswerable_questions_are_asked(self):
        pipeline = ScriptedPipeline({"u": GATE})
        questions = unanswerable("u") + [
            {"id": "a", "question": "a", "answerable": True, "relevant_documents": ["x/y"]}
        ]
        check_abstention(pipeline, questions)
        assert pipeline.asked == ["u"]


class TestRefusalSentenceIsShared:
    """The checker and every answer prompt must agree on ONE refusal sentence."""

    def test_single_section_prompt_requires_it(self):
        assert INSUFFICIENT_CONTEXT_MESSAGE in GROUNDED_SYSTEM_PROMPT

    def test_multi_tier_system_prompt_requires_it(self):
        """Missing before: the default answer path gave the model no way to decline."""
        assert INSUFFICIENT_CONTEXT_MESSAGE in MULTI_TIER_SYSTEM_PROMPT

    def test_multi_tier_user_prompt_repeats_it(self):
        prompt = build_multi_tier_user_prompt("q?", "ctx", ["clinical_reference"])
        assert INSUFFICIENT_CONTEXT_MESSAGE in prompt

    def test_multi_tier_prompt_forbids_substitute_content(self):
        assert "NEVER use material about a different drug" in MULTI_TIER_SYSTEM_PROMPT
