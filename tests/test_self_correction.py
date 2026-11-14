"""
The bounded correction loop: one passing and one failing case per repair type,
plus the caps and invariants that make it safe to run at all.

A fake provider is used throughout, with a scripted reply per call. That is
deliberate: the loop's contract is about WHICH repair it chooses, HOW MANY
calls it makes and WHAT IT REFUSES TO ACCEPT - none of which should depend on
a model's behaviour. Tests that called a real model would measure the model.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from src import self_correction as sc
from src.context_builder import ContextBlock

QUESTION = "What is the trastuzumab dose for HER2-positive breast cancer?"


def block(number: int, text: str, title: str = "Label",
          section: str = "Dosage", tier: str = "clinical_reference") -> ContextBlock:
    return ContextBlock(
        number=number, chunk_id=f"chunk-{number}", document_id="doc",
        title=title, section=section, source_tier=tier,
        doc_path="data/documents/x.md", text=text, score=1.0,
    )


@dataclass
class FakeResponse:
    text: str
    ok: bool = True
    provider: str = "fake"
    model: str = "fake-model"
    error: str | None = None


class FakeProvider:
    """Replies from a script, and counts the calls."""

    def __init__(self, replies: list[str] | None = None, ok: bool = True) -> None:
        self.replies = list(replies or [])
        self.calls: list[tuple[str, str]] = []
        self.ok = ok

    def generate(self, system_prompt: str, user_prompt: str) -> FakeResponse:
        self.calls.append((system_prompt, user_prompt))
        if not self.ok:
            return FakeResponse("", ok=False, error="simulated failure")
        text = self.replies.pop(0) if self.replies else ""
        return FakeResponse(text, ok=bool(text))


@pytest.fixture
def blocks() -> list[ContextBlock]:
    return [
        block(1, "Trastuzumab is given with chemotherapy for HER2-positive "
                 "breast cancer. The recommended dose is 8 mg/kg as a loading "
                 "dose, then 6 mg/kg every 3 weeks."),
        block(2, "Disease-free survival improved with a hazard ratio of 0.54 "
                 "in the pivotal randomised trial."),
    ]


# --------------------------------------------------------------------------
# Nothing to do
# --------------------------------------------------------------------------
def test_a_verified_answer_is_returned_untouched(blocks):
    answer = (
        "Trastuzumab is given with chemotherapy for HER2-positive breast "
        "cancer [1]. The recommended dose is 8 mg/kg as a loading dose, then "
        "6 mg/kg every 3 weeks [1].\n"
    )
    provider = FakeProvider()
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert result.outcome == "passed"
    assert result.text == answer
    assert result.llm_calls == 0
    assert result.corrections == []


def test_a_refusal_is_never_corrected(blocks):
    """Invariant 7. Turning a refusal into an answer would be the worst
    possible correction, so the loop does not run on one."""
    refusal = "The documentation does not contain information to answer this."
    provider = FakeProvider(["this should never be requested"])
    result = sc.correct_answer(
        question=QUESTION, answer_text=refusal, blocks=blocks,
        provider=provider, is_refusal=True,
    )
    assert result.outcome == "skipped_refusal"
    assert result.text == refusal
    assert provider.calls == []


# --------------------------------------------------------------------------
# Repair (a): citation_fix, in code, no LLM call
# --------------------------------------------------------------------------
def test_a_miscited_claim_is_repaired_in_code(blocks):
    """The hazard ratio is real and retrieved - the citation points at the
    wrong block. That is fixable without a model, so no call is made."""
    answer = "The hazard ratio was 0.54 [1].\n"
    provider = FakeProvider()
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert provider.calls == [], "a citation fix must not cost an LLM call"
    citation_fixes = [c for c in result.corrections if c.repair == "citation_fix"]
    assert citation_fixes
    assert "[2]" in result.text, "the supporting block must now be cited"
    assert "0.54" in result.text, "the value itself must survive"


def test_a_citation_fix_adds_rather_than_replaces(blocks):
    """Removing the existing citation could drop a correct attribution: a
    sentence may make two claims, one supported by each block."""
    body = "Dosing is 8 mg/kg and the hazard ratio was 0.54 [1]."
    repaired = sc.add_citation(body, body, [2])
    assert "[1]" in repaired and "[2]" in repaired


def test_a_claim_supported_nowhere_is_not_a_citation_fix(blocks):
    """9 mg/kg is in no block, so there is no citation that would make it
    true. It must not be classified as a citation repair."""
    from src.answer_verifier import verify_answer

    report = verify_answer("The loading dose is 9 mg/kg [1].", blocks,
                           question=QUESTION)
    numeric = [f for f in report.blocking if f.check == "numeric"]
    assert numeric
    assert sc.classify(numeric[0], blocks) == "re_retrieved"


# --------------------------------------------------------------------------
# Repair (b): regenerate the failing section only
# --------------------------------------------------------------------------
def test_only_the_failing_section_is_regenerated(blocks):
    """Part 1.7. Regenerating a whole answer to repair one sentence puts the
    correct sections back at risk - the second draft is a new sample and
    nothing holds the good parts still."""
    answer = (
        "## Clinical Reference\n"
        "The recommended dose is 8 mg/kg as a loading dose [1].\n"
        "\n"
        "## Practical Example\n"
        "A patient might receive 14 mg/kg in the first cycle [1].\n"
    )
    provider = FakeProvider([
        "The documentation describes a loading dose of 8 mg/kg [1]."
    ])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert len(provider.calls) == 1, "exactly one section needed repair"
    # The section that passed is still in the answer, word for word.
    assert "The recommended dose is 8 mg/kg as a loading dose [1]." in result.text
    assert "14 mg/kg" not in result.text
    sections = [c.section for c in result.corrections]
    assert "Practical Example" in sections
    assert "Clinical Reference" not in sections


def test_the_sources_section_is_never_repaired(blocks):
    """It is a bibliography. The verifier already excludes it from claim
    checks; the loop must not try to rewrite it either."""
    answer = (
        "The dose is 8 mg/kg [1].\n"
        "\n"
        "## Sources\n"
        "- [1] Label - Dosage\n"
    )
    provider = FakeProvider(["should not be called"])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert all(c.section.lower() != "sources" for c in result.corrections)


# --------------------------------------------------------------------------
# Invariant 5: a repair may not drop a supported value
# --------------------------------------------------------------------------
def test_a_repair_that_drops_a_supported_number_is_rejected(blocks):
    """THE STOP CONDITION, enforced in code rather than asked for in the
    prompt. A rewrite that loses "8 mg/kg" is not a safe simplification: it
    removes the answer to the question."""
    answer = (
        "## Dosage\n"
        "The dose is 8 mg/kg, and survival improved by 99% [1].\n"
    )
    provider = FakeProvider([
        # First attempt drops the supported dose: must be rejected.
        "The documentation describes a loading dose for this indication [1].",
        # Second attempt, now told what to keep, gets it right.
        "The documentation states a loading dose of 8 mg/kg [1].",
    ])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    rejected = [c for c in result.corrections if not c.succeeded]
    assert rejected, "the rejection must be recorded, not silent"
    assert "8 mg/kg" in " ".join(result.protected_token_violations)
    # The rejection is fed back, so the second round is told what to keep
    # rather than re-rolling the same request.
    assert "KEEP THESE EXACTLY" in provider.calls[-1][1]
    assert "8 mg/kg" in result.text, "the supported dose survives the repair"
    assert "99%" not in result.text, "the unsupported figure is gone"


def test_a_section_is_withheld_when_both_attempts_drop_the_value(blocks):
    """Part 1.6 requires withholding an unverifiable section, and that costs
    the supported value its place in the PROSE. The mitigation is the one
    Part 1.6 also requires - the retrieved passages are shown with their
    citations - so the reader can still read the dose in the source. Stated
    here because it is a real trade-off, not an oversight."""
    answer = (
        "## Dosage\n"
        "The dose is 8 mg/kg, and survival improved by 99% [1].\n"
    )
    provider = FakeProvider([
        "The documentation describes a loading dose for this indication [1].",
        "The documentation describes dosing for this indication [1].",
    ])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert result.outcome in ("withheld", "partially_withheld")
    assert sc.WITHHELD_SECTION_TEXT in result.text
    assert "99%" not in result.text, "unverified prose is never returned"
    assert len([c for c in result.corrections if not c.succeeded]) >= 2


def test_an_unsupported_number_may_be_removed(blocks):
    """Only SUPPORTED values are protected. A number the model invented is
    exactly what the repair exists to remove."""
    lost = sc.lost_supported_tokens(
        "The dose is 8 mg/kg and survival improved by 99%.",
        "The dose is 8 mg/kg.",
        blocks,
    )
    assert lost == [], "99% is unsupported, so dropping it is not a violation"


def test_dropping_a_supported_number_is_detected(blocks):
    lost = sc.lost_supported_tokens(
        "The dose is 8 mg/kg.", "The documentation describes dosing.", blocks,
    )
    assert "8 mg/kg" in lost


# --------------------------------------------------------------------------
# Budget: invariant 3
# --------------------------------------------------------------------------
def test_the_loop_never_exceeds_two_rounds(blocks):
    """A model that keeps producing unsupported text must not produce an
    unbounded number of calls."""
    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["The dose is 11 mg/kg [1]."] * 10)
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert result.rounds_used <= sc.MAX_ROUNDS
    assert len(provider.calls) <= sc.MAX_ROUNDS


def test_only_one_targeted_re_retrieval_is_allowed(blocks):
    calls: list[str] = []

    def retrieve(claim: str) -> list[ContextBlock]:
        calls.append(claim)
        return []

    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["The dose is 12 mg/kg [1]."] * 5)
    sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks,
        provider=provider, retrieve=retrieve,
    )
    assert len(calls) <= sc.MAX_RETRIEVALS


def test_the_call_budget_short_circuits_to_no_quota(blocks):
    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["anything"])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks,
        provider=provider, call_budget=0,
    )
    assert result.outcome == "skipped_no_quota"
    assert provider.calls == []
    assert result.text == answer, "the unverified answer is returned unchanged"


# --------------------------------------------------------------------------
# Repair (d): one targeted re-retrieval
# --------------------------------------------------------------------------
def test_a_re_retrieved_block_is_numbered_after_the_existing_ones(blocks):
    """Renumbering an existing block would silently repoint every citation
    already in the answer at a different chunk."""
    extra = block(99, "A loading dose of 9 mg/kg has also been described.")

    def retrieve(claim: str) -> list[ContextBlock]:
        return [extra]

    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["The documentation describes 9 mg/kg [3]."])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks,
        provider=provider, retrieve=retrieve,
    )
    assert result.retrieval_used
    assert extra.number == 3, "numbered after blocks 1 and 2"


def test_nothing_retrieved_leads_to_a_withheld_section(blocks):
    """Invariant 6: never invent a fact to close a gap."""
    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["The dose is 9 mg/kg [1]."] * 3)
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks,
        provider=provider, retrieve=lambda claim: [],
    )
    assert result.outcome in ("withheld", "partially_withheld")
    assert sc.WITHHELD_SECTION_TEXT in result.text
    assert "9 mg/kg" not in result.text


# --------------------------------------------------------------------------
# Visibility: invariant 4
# --------------------------------------------------------------------------
def test_every_correction_is_recorded_with_before_and_after(blocks):
    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(["The documentation describes 8 mg/kg [1]."])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    assert result.corrections
    for correction in result.corrections:
        assert correction.repair in sc.REPAIRS
        assert correction.before_text, "a correction with no before_text is not auditable"
        assert correction.after_text
    summary = result.summary()
    assert summary["outcome"] in sc.OUTCOMES
    assert set(summary["by_repair"]) == set(sc.REPAIRS)


def test_the_provider_failing_leaves_the_answer_alone(blocks):
    answer = "## Dosage\nThe dose is 9 mg/kg [1].\n"
    provider = FakeProvider(ok=False)
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
    )
    # No silent edit: either withheld or unchanged, never a half-repair.
    assert result.outcome in ("withheld", "partially_withheld", "corrected")
    assert "9 mg/kg" not in result.text or result.text == answer


# --------------------------------------------------------------------------
# Section splitting, which everything else depends on
# --------------------------------------------------------------------------
def test_sections_round_trip_when_nothing_changes():
    answer = (
        "## One\n"
        "First body.\n"
        "\n"
        "## Two\n"
        "Second body.\n"
    )
    sections = sc.split_sections(answer)
    assert [s.heading for s in sections] == ["One", "Two"]
    rebuilt = sc.join_sections(sections)
    assert "## One" in rebuilt and "First body." in rebuilt
    assert "## Two" in rebuilt and "Second body." in rebuilt


def test_text_before_the_first_heading_is_its_own_section():
    sections = sc.split_sections("Opening line.\n\n## One\nBody.\n")
    assert sections[0].heading == ""
    assert "Opening line." in sections[0].body


def test_the_repair_prompt_carries_the_safety_rules():
    """A repair prompt that wrote its own safety rules would be a second,
    quietly divergent copy of the contract - and the one place a weaker rule
    would never be noticed is the path that only runs after something has
    already gone wrong."""
    from src.answer_verifier import Finding

    system, user = sc.build_repair_prompt(
        QUESTION, "Dosage", "The dose is 9 mg/kg [1].",
        "[1] SOURCE: Label\n    CONTENT:\nThe dose is 8 mg/kg.\n",
        [Finding("numeric", "doc", "9 mg/kg", "not in any retrieved block")],
    )
    assert "REPORT, NEVER RECOMMEND" in system
    assert "GROUNDING RULES" in system
    assert "9 mg/kg" in user
    assert "KEEP every number" in system


def test_the_repair_prompt_shows_no_raw_tier_key():
    """The audit measured this leak at 97% of answers and found four sources.
    A fifth here would be the same defect in a new place."""
    from src.config import TIER_LABELS

    rendered = sc._render_blocks([block(1, "Body text.", tier="clinical_reference")])
    for key in TIER_LABELS:
        assert key not in rendered
    assert TIER_LABELS["clinical_reference"] in rendered


# --------------------------------------------------------------------------
# Part 3: the corrective retrieval guard, before generation
# --------------------------------------------------------------------------
def test_a_factor_with_no_supporting_chunk_is_reported():
    """A question naming a factor the context cannot support is the setup
    for the model filling the gap from memory - and the correction loop
    cannot see that failure, because a confident sentence with no block to
    check it against has nothing to fail."""
    question = (
        "What does the documentation say about HER2-positive stage III "
        "breast cancer?"
    )
    covered_only = [block(1, "HER2-positive breast cancer is treated with trastuzumab.")]
    coverage, blocks_out = sc.check_factor_coverage(question, covered_only)
    assert "Stage III" in coverage.missing
    assert "HER2-Positive Disease" in coverage.covered
    assert coverage.fired
    assert blocks_out == covered_only, "nothing retrieved, nothing added"


def test_a_fully_covered_question_does_not_fire_the_guard():
    question = "What does the documentation say about breast cancer?"
    covered = [block(1, "Breast cancer treatment is described here.")]
    coverage, _ = sc.check_factor_coverage(question, covered)
    assert coverage.missing == []
    assert not coverage.fired
    assert coverage.note == ""


def test_the_note_is_attributed_to_the_system_not_the_documents():
    """A reader has to be able to tell "the documents are silent" from
    "the documents say no". The note says which."""
    note = sc._uncovered_note(["Stage III"])
    assert "contains nothing about Stage III" in note
    assert "does not address it" in note
    two = sc._uncovered_note(["Stage III", "EGFR Mutation"])
    assert "or EGFR Mutation" in two


def test_a_recovered_factor_leaves_no_note():
    """If the targeted retrieval finds the factor, there is nothing to warn
    about - and a note would be wrong."""
    question = "What about stage III breast cancer?"
    found = block(9, "Stage III breast cancer is treated with chemotherapy and surgery.")

    coverage, blocks_out = sc.check_factor_coverage(
        question,
        [block(1, "Breast cancer overview.")],
        retrieve=lambda query: [found],
    )
    assert "Stage III" in coverage.recovered
    assert coverage.still_missing == []
    assert coverage.note == ""
    assert found.number == 2, "numbered after the existing block"


def test_the_guard_makes_at_most_one_retrieval():
    calls: list[str] = []

    def retrieve(query: str):
        calls.append(query)
        return []

    question = (
        "What about HER2-positive stage III previously untreated breast "
        "cancer?"
    )
    sc.check_factor_coverage(question, [block(1, "Unrelated text.")],
                             retrieve=retrieve)
    assert len(calls) <= sc.MAX_RETRIEVALS


# --------------------------------------------------------------------------
# Invariant 7: an enforced disclaimer survives a correction
# --------------------------------------------------------------------------
DISCLAIMER = ("This describes documented treatment approaches, not a "
              "recommendation.")


def test_a_rewrite_that_drops_the_disclaimer_gets_it_back(blocks):
    """Found by reading the A/B output, not by its metric: 5 of 22 changed
    answers had lost a closing disclaimer from a section that still had
    content. The token check cannot see it - a disclaimer holds no number -
    so the guarantee has to be in code, not in the prompt."""
    answer = (
        "## Clinical Reference\n"
        "A patient might receive 14 mg/kg in the first cycle [1].\n"
        f"{DISCLAIMER}\n"
    )
    provider = FakeProvider([
        "The documentation describes a loading dose of 8 mg/kg [1]."
    ])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
        required_lines=(DISCLAIMER,),
    )
    assert "14 mg/kg" not in result.text
    assert DISCLAIMER in result.text
    assert result.disclaimers_restored == [DISCLAIMER]
    assert result.summary()["disclaimers_restored"] == [DISCLAIMER]


def test_a_withheld_section_does_not_take_the_disclaimer_with_it(blocks):
    answer = (
        "## Clinical Reference\n"
        "A patient might receive 14 mg/kg in the first cycle [1].\n"
        f"{DISCLAIMER}\n"
    )
    # Both rewrites keep the unsupported value, so the section is withheld.
    provider = FakeProvider([
        "A patient might receive 14 mg/kg [1].",
        "A patient might receive 14 mg/kg [1].",
    ])
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks, provider=provider,
        required_lines=(DISCLAIMER,),
    )
    assert sc.WITHHELD_SECTION_TEXT in result.text
    assert DISCLAIMER in result.text


def test_a_disclaimer_that_survived_is_not_duplicated(blocks):
    answer = (
        "## Clinical Reference\n"
        "The recommended dose is 8 mg/kg as a loading dose [1].\n"
        f"{DISCLAIMER}\n"
    )
    result = sc.correct_answer(
        question=QUESTION, answer_text=answer, blocks=blocks,
        provider=FakeProvider(), required_lines=(DISCLAIMER,),
    )
    assert result.text.count(DISCLAIMER) == 1
    assert result.disclaimers_restored == []


def test_the_loop_does_not_add_a_line_the_answer_never_had():
    """Which lines an answer needs is the pipeline's decision, from the tiers
    in its context. The loop's job is only never to subtract one."""
    text, restored = sc.restore_required_lines(
        "An answer with no closing line.", "A rewritten answer.", (DISCLAIMER,))
    assert text == "A rewritten answer."
    assert restored == []

