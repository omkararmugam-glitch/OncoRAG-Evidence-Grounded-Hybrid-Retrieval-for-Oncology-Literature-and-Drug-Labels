"""
Part 3(5): the passage shown for citation [n] must be the passage the model
was given for [n].

WHY THIS NEEDS A TEST RATHER THAN A GLANCE. The property currently holds by
construction: `build_query_response` serialises `ContextBlock.text` straight
from the `RAGAnswer` the pipeline returned, so the API cannot show anything
other than what went into the prompt. That is a strong guarantee, and it is
also a fragile one - it survives only as long as nobody "improves" the
response by re-reading the chunk from the index or the document to get a
longer excerpt, a cleaner one, or one with the citation markers restored.

If that ever happens the failure is invisible from the outside: the answer
cites [3], the UI shows a passage, the passage is about the right topic, and
it is not the text the claim was generated from. The anti-hallucination
verifier would then be checking the answer against one string while the reader
checks it against another.

So these tests assert the identity, not the similarity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from src.citations import verify_citations
from src.context_builder import ContextBlock, build_context
from src.hybrid_retrieval import RetrievedChunk
from src.chunking import Chunk


def make_chunk(index: int, text: str) -> Chunk:
    return Chunk(
        chunk_id=f"tier/doc::{index}",
        document_id="tier/doc",
        source_tier="clinical_reference",
        title="Label",
        section=f"Section {index}",
        text=text,
        doc_path="data/documents/tier/doc.md",
        token_count=30,
    )


BODIES = [
    "The recommended dose is 8 mg/kg as a loading dose, then 6 mg/kg every "
    "three weeks for a total of one year.",
    "Disease-free survival improved with a hazard ratio of 0.54 in the "
    "pivotal randomised trial.",
    "Grade 3 or higher neutropenia occurred in 12% of treated patients and "
    "required dose interruption.",
]


@pytest.fixture
def blocks() -> list[ContextBlock]:
    retrieved = [
        RetrievedChunk(chunk=make_chunk(i, body), score=5.0 - i,
                       method="hybrid+rerank", rerank_score=5.0 - i)
        for i, body in enumerate(BODIES)
    ]
    return build_context(retrieved).blocks


# --------------------------------------------------------------------------
# The identity the API depends on
# --------------------------------------------------------------------------
def test_the_api_serialises_the_same_text_object_it_was_given(blocks):
    """`build_query_response` must copy the block text, never re-derive it.

    Compared character for character against the blocks the prompt was built
    from, because a re-fetched excerpt would still be "about the right topic"
    and would still look right in the UI.
    """
    from service.services.answer import build_query_response

    answer = _fake_answer(
        "The recommended dose is 8 mg/kg as a loading dose [1]. "
        "Disease-free survival improved with a hazard ratio of 0.54 [2].",
        blocks,
    )
    response = build_query_response(
        answer, state=_FakeState(), request_id="r1", cached=False
    )

    served = {ref.number: ref.text for ref in response.context_blocks}
    expected = {block.number: block.text for block in blocks}
    assert served == expected
    for number, text in served.items():
        assert text is expected[number] or text == expected[number]


def test_every_cited_number_resolves_to_a_block_with_that_text(blocks):
    """The round trip a reader makes: read [n], find block n, read the passage."""
    answer_text = (
        "The recommended dose is 8 mg/kg as a loading dose [1]. "
        "Neutropenia occurred in 12% of patients [3]."
    )
    report = verify_citations(answer_text, blocks)
    by_number = {block.number: block for block in blocks}
    for citation in report.cited:
        assert citation.chunk_id == by_number[citation.number].chunk_id


def test_citation_numbers_survive_position_reordering(blocks):
    """Numbering is assigned AFTER reordering, so [1] is whatever block 1 is.

    The reorder puts the best chunk first and the second-best last. If
    numbering were assigned before, [1] in the prompt and block 1 in the API
    would be different chunks.
    """
    numbers = [block.number for block in blocks]
    assert numbers == sorted(numbers)
    assert numbers == list(range(1, len(blocks) + 1))
    # Block 1 is the strongest chunk, by the reordering contract.
    assert blocks[0].chunk_id == "tier/doc::0"


def test_a_citation_beyond_the_block_count_is_reported_not_resolved(blocks):
    """A hallucinated [9] must not silently resolve to some other block."""
    report = verify_citations("A claim with a bad citation [9].", blocks)
    assert 9 in report.invalid_numbers


def test_the_served_text_is_not_truncated_relative_to_the_prompt(blocks):
    """A UI excerpt is a presentation choice; the API payload is the record.

    If the API shortened the text, the verifier's "this number is in the cited
    block" would be checked against a longer string than the reader ever sees.
    """
    from service.services.answer import build_query_response

    answer = _fake_answer("A dose of 8 mg/kg is stated [1].", blocks)
    response = build_query_response(
        answer, state=_FakeState(), request_id="r2", cached=False
    )
    for ref, block in zip(response.context_blocks, blocks):
        assert len(ref.text) == len(block.text)


# --------------------------------------------------------------------------
# A RAGAnswer stand-in: the fields build_query_response reads, nothing else.
# --------------------------------------------------------------------------
@dataclass
class _FakeState:
    """The two fields build_query_response reads from pipeline state."""

    index_version: str = "test-index-version"
    prompt_hash: str = "test-prompt-hash"


@dataclass
class _FakeContext:
    text: str
    blocks: list[ContextBlock]
    dropped_duplicates: int = 0


@dataclass
class _FakeAnswer:
    question: str
    answer: str
    context: _FakeContext
    retrieved: list[Any] = field(default_factory=list)
    citations: Any = None
    provider: str = "test"
    model: str = "test-model"
    generated: bool = True
    error: str | None = None
    gate_score: float | None = 1.0
    sections_included: list[str] = field(default_factory=list)
    tier_scores: dict = field(default_factory=dict)
    rejected_tiers: dict = field(default_factory=dict)
    disclaimers_added: list[str] = field(default_factory=list)
    decomposition: Any = None
    sub_retrievals: list = field(default_factory=list)
    chunk_sources: dict = field(default_factory=dict)
    factor_combination_blocks: dict = field(default_factory=dict)
    factor_check: Any = None
    verification: dict | None = None
    verification_outcome: str = "passed"
    withheld_answer: str = ""
    timings: dict = field(default_factory=dict)

    @property
    def was_decomposed(self) -> bool:
        return False

    @property
    def refused_by(self) -> str:
        return "none"

    @property
    def refused(self) -> bool:
        return False

    @property
    def retrieval_ms(self) -> float:
        return 1.0

    @property
    def generation_ms(self) -> float:
        return 1.0


def _fake_answer(text: str, blocks: list[ContextBlock]) -> _FakeAnswer:
    answer = _FakeAnswer(
        question="What is the dose?",
        answer=text,
        context=_FakeContext(text="\n".join(b.text for b in blocks), blocks=blocks),
    )
    answer.citations = verify_citations(text, blocks)
    return answer
