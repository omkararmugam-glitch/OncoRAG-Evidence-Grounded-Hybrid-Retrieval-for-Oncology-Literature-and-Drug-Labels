"""Every retry path keeps the closing notices the first draft was obliged to carry.

The bug (fixed in 5a521f2): the regenerate-once step rebuilt the notices from
the tiers that have context blocks, not from the sections the first draft was
written for. A section can be included with no block left in the context (the
live CAR-T case: patient and clinical-reference sections, research and trial
blocks only), so a regenerated answer lost the medical line. 3 of 40 live runs.

Here tier selection is stubbed to reproduce exactly that shape: two sections,
blocks for one of them.
"""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

import src.pipeline as pipeline_module
from src.config import CONFIG
from src.llm_provider import LLMResponse
from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE, TIER_DISCLAIMERS, RAGPipeline
from src.tier_selection import TierSelection
from tests.test_withhold_path import FakeRetriever, retrieved

SECTIONS = ["patient_facing", "research_literature"]
REQUIRED = list(dict.fromkeys(TIER_DISCLAIMERS[t] for t in SECTIONS))
UNSUPPORTED = "## What the Research Literature Reports\nThe recommended dose is 999 mg/kg [1].\n"
GROUNDED = "## What the Research Literature Reports\nThe recommended dose is 8 mg/kg as a loading dose [1].\n"


class Scripted:
    """First answer call: an unsupported draft. Every later call: `then`."""

    name = "stub"
    model = "stub-1"

    def __init__(self, first: str, then: str):
        self.first, self.then, self.calls = first, then, 0

    def is_available(self) -> bool:
        return True

    def generate(self, system_prompt, user_prompt):
        self.calls += 1
        return LLMResponse(text=self.first if self.calls == 1 else self.then,
                           provider="stub", model="stub-1")


@pytest.fixture
def empty_section(monkeypatch):
    """Both sections included, blocks only from research_literature."""
    def select(items, config=CONFIG):
        return TierSelection(selected=list(items), sections_included=list(SECTIONS))

    monkeypatch.setattr(pipeline_module, "select_by_tier", select)


def make(provider) -> RAGPipeline:
    config = replace(
        CONFIG, tier_relevance_threshold=float("-inf"), use_relative_gate=False,
        verify_answers=True, verify_regenerate_once=True,
        verify_withhold_on_failure=True, self_correction=False, multi_tier_answer=True,
    )
    items = retrieved("research_literature")
    retriever = FakeRetriever(items)
    retriever.vector_index = SimpleNamespace(chunks=[i.chunk for i in items])  # agentic's read_section
    return RAGPipeline(retriever=retriever, provider=provider, config=config)


def assert_notices(answer):
    for line in REQUIRED:
        assert line in answer.answer, f"missing closing notice: {line[:50]}"


def test_a_regenerated_answer_keeps_every_notice(empty_section):
    answer = make(Scripted(UNSUPPORTED, GROUNDED)).answer("What is the trastuzumab dose?")

    assert answer.verification_outcome == "regenerated"
    assert_notices(answer)


def test_a_regenerated_llm_refusal_keeps_every_notice(empty_section):
    answer = make(Scripted(UNSUPPORTED, INSUFFICIENT_CONTEXT_MESSAGE)).answer(
        "What is the trastuzumab dose?")

    assert answer.verification_outcome == "regenerated"
    assert answer.refused_by == "llm"
    assert_notices(answer)


def test_a_first_draft_llm_refusal_keeps_every_notice(empty_section):
    answer = make(Scripted(INSUFFICIENT_CONTEXT_MESSAGE, "unused")).answer(
        "What is the trastuzumab dose?")

    assert answer.refused_by == "llm"
    assert_notices(answer)


def test_the_self_correct_loop_keeps_every_notice(empty_section):
    # The repair rewrites the section body; the notices sat at its end.
    answer = make(Scripted(UNSUPPORTED, "The recommended dose is 8 mg/kg as a loading dose [1].")).answer(
        "What is the trastuzumab dose?", self_correct=True)

    assert answer.verification_outcome not in ("withheld", "skipped_no_quota")
    assert_notices(answer)


@pytest.mark.parametrize("mode", ["adaptive", "corrective", "agentic"])
def test_every_mode_keeps_every_notice_on_a_regenerated_answer(empty_section, mode, tmp_path):
    from rag.orchestrator import run

    answer, _trace = run(make(Scripted(UNSUPPORTED, GROUNDED)),
                         "What is the trastuzumab dose?", mode=mode, cache_dir=tmp_path)

    assert answer.verification_outcome == "regenerated"
    assert_notices(answer)
