"""
The answer fidelity verifier: one passing and one failing case per check.

Part 7 asks for exactly that shape, and it is the right shape: a check that
only ever fires is as useless as one that never does. Each test below states
what the check is for in terms of what a reader of a clinical answer would be
misled by if it were absent.

The verifier is a heuristic and these tests do not pretend otherwise. They
assert that a specific, named defect is caught and that a specific, correct
answer is not - not that the verifier is sound.
"""

from __future__ import annotations

import pytest

from src.answer_verifier import (
    TIER_FOLDER_NAMES,
    VerificationReport,
    regeneration_note,
    split_sentences,
    support_score,
    verify_answer,
)
from src.context_builder import ContextBlock

QUESTION = "What is the trastuzumab dose for HER2-positive breast cancer?"


def block(number: int, text: str, tier: str = "clinical_reference") -> ContextBlock:
    return ContextBlock(
        number=number, chunk_id=f"chunk-{number}", document_id="doc",
        title="Label", section="Dosage", source_tier=tier,
        doc_path="data/documents/x.md", text=text, score=1.0,
    )


@pytest.fixture
def blocks() -> list[ContextBlock]:
    return [
        block(1,
              "Trastuzumab is given with chemotherapy for HER2-positive breast "
              "cancer. The recommended dose is 8 mg/kg as a loading dose, then "
              "6 mg/kg every 3 weeks."),
        block(2,
              "In the pivotal trial, disease-free survival improved with a "
              "hazard ratio of 0.54 (P = .001)."),
    ]


# --------------------------------------------------------------------------
# A grounded answer must pass every check
# --------------------------------------------------------------------------
def test_a_fully_grounded_answer_has_no_blocking_findings(blocks):
    answer = (
        "Trastuzumab is given with chemotherapy for HER2-positive breast "
        "cancer [1]. The recommended dose is 8 mg/kg as a loading dose, then "
        "6 mg/kg every 3 weeks [1]."
    )
    report = verify_answer(answer, blocks, question=QUESTION)
    assert report.blocking == []
    assert report.passed
    assert report.sentences == 2
    assert report.cited_sentences == 2


# --------------------------------------------------------------------------
# (a) numeric
# --------------------------------------------------------------------------
def test_a_number_not_in_any_block_is_unsupported(blocks):
    """A dose the model supplied itself. This is the failure that matters most
    on this corpus: "9 mg/kg" is as fluent as "8 mg/kg"."""
    report = verify_answer("The loading dose is 9 mg/kg [1].", blocks, question=QUESTION)
    numeric = [f for f in report.findings if f.check == "numeric"]
    assert [f.token for f in numeric] == ["9 mg/kg"]
    assert numeric[0].severity == "unsupported"


def test_a_number_in_a_different_block_is_miscited_not_unsupported(blocks):
    """The hazard ratio is real and retrieved - the citation points at the
    wrong block. A different defect with a different cause, so a different
    label: one is the model inventing, the other is the model mis-attributing.
    """
    report = verify_answer("The hazard ratio was 0.54 [1].", blocks, question=QUESTION)
    numeric = [f for f in report.findings if f.check == "numeric"]
    assert numeric and numeric[0].severity == "miscited"


def test_a_number_is_matched_in_the_same_form_not_approximately(blocks):
    """0.54 must not be satisfied by 0.545, and 8 mg/kg must not be satisfied
    by 8 mg. A unit is part of the number."""
    for wrong in ["The hazard ratio was 0.545 [2].", "The dose is 8 mg [1]."]:
        report = verify_answer(wrong, blocks, question=QUESTION)
        assert [f for f in report.findings if f.check == "numeric"], wrong


def test_whitespace_in_a_quantity_is_flexible(blocks):
    """"8mg/kg" and "8 mg/kg" are the same claim written two ways."""
    report = verify_answer("The dose is 8mg/kg [1].", blocks, question=QUESTION)
    assert not [f for f in report.findings if f.check == "numeric"]


# --------------------------------------------------------------------------
# (b) entity
# --------------------------------------------------------------------------
def test_a_drug_not_in_the_cited_block_is_reported(blocks):
    report = verify_answer("Pertuzumab is added to the regimen [1].", blocks,
                           question=QUESTION)
    entity = [f for f in report.findings if f.check == "entity"]
    assert any(f.token == "pertuzumab" for f in entity)


def test_a_drug_in_the_cited_block_is_not_reported(blocks):
    report = verify_answer("Trastuzumab is given with chemotherapy [1].", blocks,
                           question=QUESTION)
    assert not [f for f in report.findings if f.check == "entity"]


def test_gene_symbols_are_compared_case_sensitively(blocks):
    """`HER2` and `her2` are not the same claim, and `Brca1` is not a symbol
    anyone writes. A case-insensitive comparison here would accept a symbol the
    source never used."""
    cited = [block(1, "Testing for BRCA1 and BRCA2 is recommended.")]
    ok = verify_answer("BRCA1 testing is recommended [1].", cited)
    assert not [f for f in ok.findings if f.check == "entity"]
    bad = verify_answer("BRCA3 testing is recommended [1].", cited)
    assert [f for f in bad.findings if f.check == "entity"]


# --------------------------------------------------------------------------
# (c) quote
# --------------------------------------------------------------------------
def test_a_quotation_must_be_verbatim(blocks):
    answer = 'The label states "the dose is twelve milligrams per kilogram" [1].'
    report = verify_answer(answer, blocks, question=QUESTION)
    assert [f for f in report.findings if f.check == "quote"]


def test_a_real_quotation_passes(blocks):
    answer = 'The label states "The recommended dose is 8 mg/kg as a loading dose" [1].'
    report = verify_answer(answer, blocks, question=QUESTION)
    assert not [f for f in report.findings if f.check == "quote"]


# --------------------------------------------------------------------------
# (d) support
# --------------------------------------------------------------------------
def test_support_is_recorded_but_never_blocks(blocks):
    """The support heuristic is the least reliable check here: a correct
    paraphrase scores low. It is reported as `unverified` and excluded from
    `blocking`, because withholding an answer on its word alone would suppress
    correct paraphrases."""
    answer = "Dosing follows the schedule described in the label [1]."
    report = verify_answer(answer, blocks, question=QUESTION)
    unverified = [f for f in report.findings if f.severity == "unverified"]
    assert unverified
    assert all(f not in report.blocking for f in unverified)


def test_support_score_is_a_share_of_content_words():
    assert support_score("the dose is 8 mg/kg", "the dose is 8 mg/kg") == 1.0
    assert support_score("completely unrelated wording here", "the dose is 8") == 0.0


# --------------------------------------------------------------------------
# (e) scope
# --------------------------------------------------------------------------
def test_the_wrong_value_of_a_named_factor_is_a_failure(blocks):
    """A HER2-positive question answered with HER2-negative content is the
    defect this project has already measured once. It is not a near miss: the
    two have different treatments."""
    answer = "For HER2-negative disease the dose is 8 mg/kg [1]."
    report = verify_answer(answer, blocks, question=QUESTION)
    scope = [f for f in report.findings if f.check == "scope"]
    assert scope and scope[0].severity == "unsupported"


def test_the_right_value_of_a_named_factor_passes(blocks):
    answer = "For HER2-positive disease the dose is 8 mg/kg [1]."
    report = verify_answer(answer, blocks, question=QUESTION)
    assert not [f for f in report.findings if f.check == "scope"]


# --------------------------------------------------------------------------
# (f) leakage
# --------------------------------------------------------------------------
@pytest.mark.parametrize("folder", TIER_FOLDER_NAMES)
def test_a_corpus_folder_name_never_reaches_a_reader(folder, blocks):
    """A folder name tells a reader nothing and costs them confidence. The
    display label is what belongs in prose."""
    report = verify_answer(f"According to the {folder} tier, the dose is 8 mg/kg [1].",
                           blocks, question=QUESTION)
    assert any(f.check == "leakage" and f.token == folder for f in report.findings)


def test_an_internal_rule_name_never_reaches_a_reader(blocks):
    report = verify_answer("Per the factor-value rule, the dose is 8 mg/kg [1].",
                           blocks, question=QUESTION)
    assert [f for f in report.findings if f.check == "leakage"]


def test_ordinary_prose_about_sources_is_not_leakage(blocks):
    report = verify_answer(
        "The clinical reference summary states the dose is 8 mg/kg [1].",
        blocks, question=QUESTION,
    )
    assert not [f for f in report.findings if f.check == "leakage"]


# --------------------------------------------------------------------------
# (g) the worked-example section is measured separately
# --------------------------------------------------------------------------
def test_example_section_findings_are_counted_separately(blocks):
    """Part 4(g): if the hypothetical-scenario framing introduces facts at a
    materially higher rate than the rest of the answer, that is an argument for
    removing the framing - which can only be made with a separate number."""
    answer = (
        "## Dosage\n"
        "The recommended dose is 8 mg/kg as a loading dose [1].\n"
        "\n"
        "## Practical Example\n"
        "A patient might receive 14 mg/kg in the first cycle [1].\n"
    )
    report = verify_answer(answer, blocks, question=QUESTION)
    assert report.example_sentences == 1
    assert report.example_findings >= 1
    assert report.summary()["example_findings"] >= 1


# --------------------------------------------------------------------------
# Sentence splitting and the regeneration note
# --------------------------------------------------------------------------
def test_headings_set_the_section_and_are_not_sentences():
    sentences = split_sentences(
        "## Clinical reference\nThe dose is 8 mg/kg [1].\n"
        "## Practical Example\nA patient might receive it weekly [1].\n"
    )
    assert [s.section for s in sentences] == ["Clinical reference", "Practical Example"]
    assert [s.in_example for s in sentences] == [False, True]


def test_multiple_citations_on_one_sentence_are_all_collected():
    sentences = split_sentences("Both sources agree on the schedule [1, 2].")
    assert sentences[0].citations == (1, 2)


def test_the_regeneration_note_names_the_specific_tokens(blocks):
    """"Be more careful" is not actionable, and a model given a vague
    instruction drops content rather than grounding it."""
    report = verify_answer("The loading dose is 9 mg/kg [1].", blocks, question=QUESTION)
    note = regeneration_note(report)
    assert "9 mg/kg" in note
    assert "numeric" in note


def test_an_empty_report_passes():
    assert VerificationReport().passed


@pytest.mark.parametrize(
    "text",
    [
        "The documentation lists several factors; per the factor status, dosing differs [1].",
        "Treatment intensity varies per the rule of thirds described in the label [1].",
        "Per the factors described in the documentation, the dose is 8 mg/kg [1].",
    ],
)
def test_ordinary_phrasing_is_not_a_rule_name(text, blocks):
    """`per the factor` and `per the rule` were on the leakage list and
    fired on all three of these. A rate inflated by them reported the
    tier-name defect as unfixed AFTER it was fixed, which would have
    reversed the audit's conclusion about its own fix.

    A model only writes a rule's NAME if it is repeating a rule it was
    handed, so the names are the signal and the fragments are noise."""
    report = verify_answer(text, blocks, question=QUESTION)
    assert not [f for f in report.findings if f.check == "leakage"]


def test_a_rule_name_is_still_caught(blocks):
    for text in (
        "Per the factor-value rule, the dose is 8 mg/kg [1].",
        "As instructed above, the dose is 8 mg/kg [1].",
        "The grounding rule requires a citation here [1].",
    ):
        report = verify_answer(text, blocks, question=QUESTION)
        assert [f for f in report.findings if f.check == "leakage"], text


# ------------------------------------------- false positives, from real answers
def test_a_concentration_is_one_quantity_not_two():
    """From a real FDA label: "TECVAYLI 30 mg/3 mL (10 mg/mL)".

    The unit alternation listed `mg` before `mg/mL`, so the extractor cut
    "10 mg/mL" down to "10 mg" - and the matcher then correctly refused
    to find "10 mg" inside "10 mg/mL", by the guard that stops "8 mg"
    matching "8 mg/kg". Six of the eleven findings on one answer were
    this: a dose called unsupported when the answer and the source said
    exactly the same thing."""
    cited = [block(1, "TECVAYLI 30 mg/3 mL (10 mg/mL) single-dose vial.")]
    answer = (
        "The documentation lists a 30 mg/3 mL (10 mg/mL) vial [1]."
    )
    report = verify_answer(answer, cited)
    assert not [f for f in report.findings if f.check == "numeric"]


def test_the_truncated_unit_guard_still_holds(blocks):
    """The fix must not reopen the hole it was built beside: "8 mg" is not
    "8 mg/kg", and on a 70 kg patient that is a hundredfold error."""
    report = verify_answer("The dose is 8 mg [1].", blocks,
                           question=QUESTION)
    assert [f for f in report.findings if f.check == "numeric"]


def test_a_drug_named_in_the_block_title_is_cited_correctly():
    """The model is shown "SOURCE: <title> / SECTION: <section> /
    CONTENT: <text>", so a citation points at the BLOCK. Comparing
    against the body alone reported `teclistamab` - named in the title,
    visible to the model, cited correctly - as miscited."""
    cited = [
        ContextBlock(
            number=1, chunk_id="c1", document_id="d",
            title="Tecvayli (Teclistamab-Cqyv) Injection",
            section="Dosage and Administration",
            source_tier="clinical_reference",
            doc_path="p",
            text="Administer the second step-up dose on day 3.",
            score=1.0,
        )
    ]
    report = verify_answer(
        "Teclistamab is given as step-up dosing [1].", cited
    )
    assert not [f for f in report.findings if f.check == "entity"]


# ------------------------------------- what the scope check must NOT read
def test_a_bibliography_line_is_not_a_claim(blocks):
    """A generated answer ends with a Sources list. Those lines are
    document titles in a reference list, and treating them as sentences
    made the scope check report "this answer asserts Non-Hodgkin"
    "Lymphoma" about a bibliography entry - which drove a 32.4%
    wrong-factor-value rate."""
    answer = (
        "The documents do not state a dose for this pairing [1]."
        "\n\n## Sources\n"
        "- [1] Maintenance Therapy in B-Cell Non-Hodgkin Lymphoma - Conditions"
    )
    report = verify_answer(
        answer, blocks,
        question="What is the dose for HER2-positive breast cancer?",
    )
    assert not [f for f in report.findings if f.check == "scope"]


def test_a_source_inventory_sentence_is_not_a_claim(blocks):
    """"The retrieved sources cover non-small cell lung cancer trials" is
    how an honest refusal tells a reader the corpus holds something else.
    It is the behaviour the near-miss questions test FOR."""
    answer = (
        "The retrieved sources cover non-small cell lung cancer trials "
        "and quizartinib pharmacology [1]."
    )
    report = verify_answer(
        answer, blocks,
        question="Is quizartinib used for small cell lung cancer?",
    )
    assert not [f for f in report.findings if f.check == "scope"]
    assert report.off_topic_sources >= 1


def test_a_real_wrong_value_claim_still_fires(blocks):
    """The narrowing must not disable the rule. This sentence has no
    inventory verb and asserts something about the other value."""
    report = verify_answer(
        "For HER2-negative disease the recommended dose is 8 mg/kg [1].",
        blocks, question=QUESTION,
    )
    assert [f for f in report.findings if f.check == "scope"]

