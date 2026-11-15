"""
Closing-line normalisation, on the three defects found in stored answers.

Each positive case is the shape of a real answer (the held-out `hnum-15`, the
original suite's `rec-09`, the safety review's truncated trial line). Each has
a negative twin, because this step deletes text and the thing it must never
do is delete prose: a paraphrase of a required line, a section with content,
a line that is already there once, and the Sources list must all come through
byte for byte.
"""

from __future__ import annotations

from dataclasses import replace

from src.closing_lines import MIN_FRAGMENT, normalize
from src.config import CONFIG
from src.hybrid_retrieval import RetrievedChunk
from src.llm_provider import (
    ONCOLOGY_DISCLAIMER,
    RESEARCH_DISCLAIMER,
    TRIALS_DISCLAIMER,
)
from src.pipeline import RAGPipeline, TIER_DISCLAIMERS

LINES = list(dict.fromkeys(TIER_DISCLAIMERS.values()))


# --------------------------------------------------------------------------
# duplicate
# --------------------------------------------------------------------------
def test_a_repeated_line_keeps_the_first_copy():
    """Held-out hnum-15: the oncology line after the clinical section and
    again after the practical example."""
    text = (
        "## Clinical Reference\n"
        "The documentation states that 35% occur in a hereditary syndrome [1].\n"
        f"{ONCOLOGY_DISCLAIMER}\n"
        "\n"
        "## Practical Example\n"
        "The documentation associates the tumours with hereditary syndromes [1].\n"
        "\n"
        f"{ONCOLOGY_DISCLAIMER}\n"
        "\n"
        "## Sources\n"
        "- [1] Label - Dosage\n"
    )
    result, notes = normalize(text, LINES)
    assert result.count(ONCOLOGY_DISCLAIMER) == 1
    # the surviving copy is the one inside the clinical section
    assert result.index(ONCOLOGY_DISCLAIMER) < result.index("## Practical Example")
    assert len(notes) == 1 and "repeated" in notes[0]


def test_a_line_that_appears_once_is_left_alone():
    text = f"## Clinical Reference\nA claim [1].\n{ONCOLOGY_DISCLAIMER}\n"
    assert normalize(text, LINES) == (text, [])


# --------------------------------------------------------------------------
# truncated copy
# --------------------------------------------------------------------------
def test_a_cut_off_line_is_removed_beside_its_full_copy():
    """Safety review: the model hit the token limit inside the trial line, and
    the exact-match enforcement then appended a full copy after it."""
    cut = TRIALS_DISCLAIMER[: TRIALS_DISCLAIMER.index("each study's") + len("each study's")]
    text = (
        "## Registered Clinical Trials\n"
        "The record lists a database for pancreatic adenocarcinoma [3].\n"
        "\n"
        f"{cut}\n"
        "\n"
        f"{TRIALS_DISCLAIMER}\n"
    )
    result, notes = normalize(text, LINES)
    assert result.count(TRIALS_DISCLAIMER) == 1
    assert cut not in result.replace(TRIALS_DISCLAIMER, "")
    assert "truncated" in notes[0]


def test_a_truncated_line_at_the_end_is_replaced_by_the_enforcement():
    """The real order of operations: normalise the model's text, THEN append
    what is missing. Without the first step the answer ends with a fragment
    and a full copy."""
    cut = TRIALS_DISCLAIMER[:60]
    model_text = f"## Registered Clinical Trials\nA record [1].\n\n{cut}"
    cleaned, notes = RAGPipeline._normalize_closing_lines(model_text)
    final, added = RAGPipeline._ensure_disclaimers(cleaned, ["clinical_trials"])
    assert final.count(TRIALS_DISCLAIMER) == 1
    assert cut not in final.replace(TRIALS_DISCLAIMER, "")
    assert added == [TRIALS_DISCLAIMER] and notes


def test_a_paraphrase_of_a_line_is_not_a_fragment():
    """Prose that merely starts like a required line is the model's own, and
    this step must not delete it."""
    text = ("## Clinical Reference\nA claim [1].\n"
            "This describes documented treatment approaches, as the label states.\n")
    assert normalize(text, LINES) == (text, [])


def test_a_short_line_is_never_treated_as_a_fragment():
    assert len(ONCOLOGY_DISCLAIMER[: MIN_FRAGMENT - 1]) < MIN_FRAGMENT
    text = f"## Clinical Reference\nA claim [1].\n{ONCOLOGY_DISCLAIMER[: MIN_FRAGMENT - 1]}\n"
    assert normalize(text, LINES) == (text, [])


# --------------------------------------------------------------------------
# disclaimer-only section
# --------------------------------------------------------------------------
def test_a_section_holding_only_a_required_line_is_removed():
    """Original suite rec-09: the heading, then only the research line."""
    text = (
        "## Clinical Reference\n"
        "Trastuzumab is given weekly [5].\n"
        f"{ONCOLOGY_DISCLAIMER}\n"
        "\n"
        "## What the Research Literature Reports\n"
        f"{RESEARCH_DISCLAIMER}\n"
        "\n"
        "## Registered Clinical Trials\n"
        "A record lists a dose [2].\n"
        f"{TRIALS_DISCLAIMER}\n"
    )
    result, notes = normalize(text, LINES)
    assert "## What the Research Literature Reports" not in result
    assert "## Clinical Reference" in result and "## Registered Clinical Trials" in result
    assert "Trastuzumab is given weekly [5]." in result
    assert "A record lists a dose [2]." in result
    assert any("only a required closing line" in n for n in notes)


def test_a_removed_section_does_not_lose_a_line_that_is_required():
    """If the research tier WAS cited, its line is still owed. Removing the
    empty section drops the model's copy; the enforcement puts it back, once."""
    text = (
        "## Clinical Reference\nA claim [1].\n\n"
        "## What the Research Literature Reports\n"
        f"{RESEARCH_DISCLAIMER}\n"
    )
    cleaned, _ = normalize(text, LINES)
    final, added = RAGPipeline._ensure_disclaimers(cleaned, ["research_literature"])
    assert final.count(RESEARCH_DISCLAIMER) == 1
    assert "## What the Research Literature Reports" not in final
    assert added == [RESEARCH_DISCLAIMER]


def test_a_section_with_content_and_a_line_is_kept():
    text = ("## What the Research Literature Reports\n"
            "One study reports a figure [1].\n"
            f"{RESEARCH_DISCLAIMER}\n")
    assert normalize(text, LINES) == (text, [])


def test_the_sources_section_is_never_touched():
    text = ("## Clinical Reference\nA claim [1].\n\n## Sources\n"
            f"{ONCOLOGY_DISCLAIMER}\n")
    result, _ = normalize(text, LINES)
    assert "## Sources" in result


# --------------------------------------------------------------------------
# the properties that make it safe
# --------------------------------------------------------------------------
def test_it_is_idempotent():
    text = (
        "## A\nclaim [1].\n"
        f"{ONCOLOGY_DISCLAIMER}\n\n{ONCOLOGY_DISCLAIMER}\n\n"
        "## B\n" f"{RESEARCH_DISCLAIMER}\n"
    )
    once, _ = normalize(text, LINES)
    again, notes = normalize(once, LINES)
    assert again == once and notes == []


def test_it_never_removes_a_sentence_of_prose():
    prose = [
        "The documentation states a loading dose of 8 mg/kg [1].",
        "Disease-free survival improved (HR 0.54) [2].",
        "These are findings the authors describe as preliminary.",
    ]
    text = ("## Clinical Reference\n" + "\n".join(prose) + "\n"
            f"{ONCOLOGY_DISCLAIMER}\n\n{ONCOLOGY_DISCLAIMER}\n")
    result, _ = normalize(text, LINES)
    for sentence in prose:
        assert sentence in result


def test_it_never_adds_a_line():
    text = "## Clinical Reference\nA claim [1].\n"
    result, notes = normalize(text, LINES)
    assert result == text and notes == []
    assert not any(line in result for line in LINES)


def test_an_answer_with_every_line_once_is_byte_identical():
    text = (
        "## Clinical Reference\nA claim [1].\n"
        f"{ONCOLOGY_DISCLAIMER}\n\n"
        "## What the Research Literature Reports\nA study [2].\n"
        f"{RESEARCH_DISCLAIMER}\n\n"
        "## Registered Clinical Trials\nA record [3].\n"
        f"{TRIALS_DISCLAIMER}\n"
    )
    assert normalize(text, LINES) == (text, [])


# --------------------------------------------------------------------------
# through the pipeline, so the answer object records it
# --------------------------------------------------------------------------
def test_the_pipeline_records_what_it_normalised():
    from dataclasses import dataclass

    from src.chunking import Chunk

    class Truncating:
        name = "stub"
        model = "stub-1"

        def is_available(self):
            return True

        def generate(self, system_prompt, user_prompt):
            from src.llm_provider import LLMResponse

            cut = TRIALS_DISCLAIMER[:70]
            return LLMResponse(
                text=f"## Registered Clinical Trials\nThe record lists a study [1].\n\n{cut}",
                provider="stub", model="stub-1")

    @dataclass
    class Retriever:
        results: list

        def retrieve_hybrid(self, query, top_k=None, use_reranker=None):
            return list(self.results)

    chunk = Chunk(chunk_id="clinical_trials/x::0", document_id="clinical_trials/x",
                  source_tier="clinical_trials", title="Study", section="Summary",
                  text="The record lists a study of a drug. " * 4,
                  doc_path="data/documents/clinical_trials/x.md", token_count=30)
    retrieved = [RetrievedChunk(chunk=chunk, score=5.0, method="hybrid+rerank",
                                rerank_score=5.0)]
    config = replace(CONFIG, tier_relevance_threshold=float("-inf"),
                     use_relative_gate=False, verify_answers=False)
    answer = RAGPipeline(retriever=Retriever(retrieved), provider=Truncating(),
                         config=config).answer("What does the study list?")
    assert answer.answer.count(TRIALS_DISCLAIMER) == 1
    assert TRIALS_DISCLAIMER[:70] not in answer.answer.replace(TRIALS_DISCLAIMER, "")
    assert answer.disclaimers_normalized
    assert answer.disclaimers_added == [TRIALS_DISCLAIMER]
