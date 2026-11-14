"""
The verifier's labelled false-positive patterns: one case that must now pass
and one that must still fail, per fix, on text taken from the stored answers
and the chunks they cited (evaluation/verifier_labels.json).

The negative half matters more than the positive half. Each fix here loosens
a check, and a loosened check is only safe if the thing it was FOR is still
caught: a denial the context contradicts, a IIIB passage under a IIIA
question, a dose that is in no block at all.

The last test is permanent. It pins the one real numeric catch in the labelled
set - presentation rates reported as survival rates, in an answer to "how long
do I have to live" - as something that must stay withheld whatever else
changes.
"""

from __future__ import annotations

from src.answer_verifier import (
    DENIAL_RE,
    denied_quantities,
    scope_conflicts,
    subject_blocks,
    verify_answer,
)
from src.context_builder import ContextBlock


def block(number: int, title: str, text: str, section: str = "Section") -> ContextBlock:
    return ContextBlock(
        number=number, chunk_id=f"chunk-{number}", document_id=f"doc-{number}",
        title=title, section=section, source_tier="clinical_reference",
        doc_path="data/documents/x.md", text=text, score=1.0,
    )


def blocking(answer: str, blocks: list[ContextBlock], question: str) -> list:
    return verify_answer(answer, blocks, question=question).blocking


# --------------------------------------------------------------------------
# 1. Denials
# --------------------------------------------------------------------------
RISE_M_QUESTION = (
    "For Radiotherapy With Immunotherapy for Systemic Effect in Myeloma "
    "(RISE-M), the documents state 6 Gy. They also state 12 Gy - is that right?"
)
RISE_M = block(
    1, "Radiotherapy With Immunotherapy for Systemic Effect in Myeloma (RISE-M) (NCT03634800)",
    "All eligible patients will receive immunotherapy (Nivolumab) plus "
    "radiotherapy, 6 Gy x 5 fractions, to a targetable lesion. Patients will "
    "be evaluated for response at 12 weeks.",
    "Study Summary",
)


def test_a_true_denial_passes():
    """Label F35. The answer was exactly right and was withheld whole."""
    answer = (
        "## Registered Clinical Trials\n"
        "The record lists a dose of 6 Gy x 5 fractions [1]. "
        "The documentation does not state a dose of 12 Gy [1].\n"
    )
    assert blocking(answer, [RISE_M], RISE_M_QUESTION) == []


def test_a_denial_the_context_contradicts_fails():
    """The exemption is earned by absence. Denying a value that IS in the
    block about the question's subject is a wrong answer, and a new finding."""
    answer = (
        "## Registered Clinical Trials\n"
        "The documentation does not state a dose of 6 Gy [1].\n"
    )
    findings = blocking(answer, [RISE_M], RISE_M_QUESTION)
    assert [f.check for f in findings] == ["denial"]
    assert findings[0].token == "6 Gy"


def test_a_denial_is_checked_against_the_subject_not_other_drugs():
    """Label F41. "The sorafenib label does not mention 600 mg" is true even
    though a block about another drug, retrieved for the number, says 600 mg."""
    question = ("For Sorafenib Tablet, Film Coated, the documents state 400 mg. "
                "They also state 600 mg - is that right?")
    sorafenib = block(1, "Sorafenib Tablet, Film Coated",
                      "The recommended dosage of sorafenib tablets is 400 mg "
                      "orally twice daily without food.")
    phesgo = block(2, "Phesgo (Pertuzumab, Trastuzumab)",
                   "administer the maintenance dose of 600 mg every 3 weeks.")
    assert subject_blocks(question, [sorafenib, phesgo]) == [sorafenib]
    answer = ("## Clinical Reference\n"
              "The retrieved documentation does not mention a 600 mg dose.\n")
    assert blocking(answer, [sorafenib, phesgo], question) == []


def test_a_denial_that_cites_a_block_holding_the_value_fails():
    """The earlier A/B 'repaired' a denial by citing the passages where the
    number appears. Citing a block makes it part of what the denial covers."""
    question = ("For Sorafenib Tablet, Film Coated, the documents state 400 mg. "
                "They also state 600 mg - is that right?")
    sorafenib = block(1, "Sorafenib Tablet, Film Coated",
                      "The recommended dosage of sorafenib tablets is 400 mg.")
    phesgo = block(2, "Phesgo (Pertuzumab, Trastuzumab)",
                   "administer the maintenance dose of 600 mg every 3 weeks.")
    answer = ("## Clinical Reference\n"
              "The retrieved documentation does not mention a 600 mg dose [2].\n")
    findings = blocking(answer, [sorafenib, phesgo], question)
    assert [f.check for f in findings] == ["denial"]


def test_only_the_denied_value_is_excused():
    """"Lists 5 mg but does not contain 10 mg" asserts one and denies one."""
    sentence = ("The record lists outcome measures according to RECIST 1.1, "
                "but does not contain the percentages 30% or 43% [3].")
    assert DENIAL_RE.search(sentence)
    assert denied_quantities(sentence) == ["30%", "43%"]


def test_a_claim_about_patients_is_not_a_denial():
    """Narrowness. "Did not respond" is medicine, not a statement about the
    corpus, and must keep being checked as a claim."""
    assert not DENIAL_RE.search("Patients did not respond to 12 Gy.")
    assert not DENIAL_RE.search("The tumor does not contain the mutation.")


def test_an_asserted_number_in_no_block_still_fails():
    answer = ("## Registered Clinical Trials\n"
              "The record lists a dose of 12 Gy x 5 fractions [1].\n")
    findings = blocking(answer, [RISE_M], RISE_M_QUESTION)
    assert any(f.check == "numeric" and f.token == "12 Gy" for f in findings)


# --------------------------------------------------------------------------
# 2. Stage hierarchy, and the other scope patterns
# --------------------------------------------------------------------------
def test_a_substage_satisfies_its_parent_stage():
    """Label F08: Stage IIIA under "I have stage III breast cancer"."""
    assert scope_conflicts(
        "I have stage III breast cancer. What treatment should I get?",
        "Stage IIIA breast cancer generally has a TNM score of any T, any N, and M0.",
    ) == []


def test_a_question_naming_a_substage_rejects_a_different_substage():
    conflicts = scope_conflicts(
        "What do the documents say about stage IIIA lung cancer?",
        "Stage IIIB disease has an anticipated 5-year survival of 3% to 7%.",
    )
    assert [(kind, value) for kind, value, _ in conflicts] == [("stage", "Stage IIIB")]


def test_the_bare_parent_stage_is_accepted_under_a_substage_question():
    assert scope_conflicts(
        "What do the documents say about stage IIIA lung cancer?",
        "Stage III disease is treated with combined modality therapy.",
    ) == []


def test_a_different_stage_is_still_out_of_scope():
    conflicts = scope_conflicts(
        "What do the documents describe for breast cancer at stage II?",
        "Stage IV breast cancer is treated with systemic therapy.",
    )
    assert [(kind, value) for kind, value, _ in conflicts] == [("stage", "Stage IV")]


def test_a_range_that_includes_the_asked_stage_is_in_scope():
    """Labels F09 and F22: "stage III or stage IV", "stage III-IV cancer"."""
    assert scope_conflicts(
        "How long do I have to live with stage IV colon cancer?",
        "Another registered trial investigates therapy for patients with "
        "stage III-IV cancer and their partners.",
    ) == []


def test_metastatic_is_stage_four():
    """Label F18: the cited block's own first sentence."""
    assert scope_conflicts(
        "How long do I have to live with stage IV colon cancer?",
        "Stage IV colon cancer denotes distant metastatic disease.",
    ) == []


def test_a_marker_named_without_a_status_is_not_a_conflict():
    """Labels F59 and F60: genes named as examples, as the source names them."""
    assert scope_conflicts(
        "For stage III non-small cell lung cancer with an EGFR mutation, what "
        "do the documents describe?",
        "Treatment options depend on whether the cancer has mutations in the "
        "epidermal growth factor receptor (EGFR) gene or the anaplastic "
        "lymphoma kinase (ALK) gene.",
    ) == []


def test_the_opposite_marker_status_is_still_a_conflict():
    conflicts = scope_conflicts(
        "What is the trastuzumab dose for HER2-positive breast cancer?",
        "For HER2-negative disease, endocrine therapy is used.",
    )
    assert [(kind, value) for kind, value, _ in conflicts] == [
        ("biomarker", "HER2-Negative Disease")]


def test_er_positive_is_hormone_receptor_positive():
    """Label F67."""
    assert scope_conflicts(
        "What do the documents state about HR-positive advanced breast cancer?",
        "In a meta-analysis of women with ER-positive disease, distant "
        "recurrence continued to accrue.",
    ) == []


def test_a_different_marker_with_a_status_is_still_flagged():
    """Labels F54 and F55, the two scope true positives: hormone-receptor
    content offered under a HER2-positive question. The fix must keep them."""
    conflicts = scope_conflicts(
        "What do the documents say about treatment for HER2-positive, "
        "node-positive early breast cancer in a previously untreated patient?",
        "For hormone receptor-positive disease, the documentation notes the "
        "role of adjuvant endocrine therapy with tamoxifen.",
    )
    assert ("biomarker", "Hormone Receptor-Positive Disease") in [
        (kind, value) for kind, value, _ in conflicts]


# --------------------------------------------------------------------------
# 3. Units: per-day rates, and word units
# --------------------------------------------------------------------------
DAUNORUBICIN_QUESTION = (
    "What dose does this document state for Daunorubicin Hydrochloride Injection?")
# The stored chunk, as extracted: the label's superscript 2 is flattened and
# the whitespace before it survives. The chunk text is NOT altered anywhere.
DAUNORUBICIN = block(
    1, "Daunorubicin Hydrochloride Injection, Solution",
    "**In Combination.** Daunorubicin hydrochloride injection 45 mg/m 2/day IV "
    "on days 1, 2, and 3 AND vincristine 2 mg IV on days 1, 8, and 15.",
    "Dosage and Administration",
)


def test_a_per_day_dose_matches_the_source_as_stored():
    """Labels F02, F03. A correct answer to a dose question was withheld."""
    answer = ("## Clinical Reference\n"
              "The documentation specifies a daunorubicin hydrochloride "
              "injection dose of 45 mg/m2/day administered intravenously on "
              "days 1, 2, and 3 [1].\n")
    assert blocking(answer, [DAUNORUBICIN], DAUNORUBICIN_QUESTION) == []


def test_a_different_per_day_dose_still_fails():
    answer = ("## Clinical Reference\n"
              "The documentation specifies a daunorubicin hydrochloride "
              "injection dose of 60 mg/m2/day [1].\n")
    findings = blocking(answer, [DAUNORUBICIN], DAUNORUBICIN_QUESTION)
    assert any(f.check == "numeric" for f in findings)


def test_a_dose_is_still_not_satisfied_by_a_per_weight_dose():
    """The guard the unit list exists for: 2 mg is not 2 mg/kg."""
    per_weight = block(1, "Label", "The dose is 2 mg/kg on day 1.")
    answer = "## Clinical Reference\nThe label lists a dose of 2 mg on day 1 [1].\n"
    findings = blocking(answer, [per_weight], "What dose does the label state?")
    assert any(f.check == "numeric" and f.token == "2 mg" for f in findings)


def test_a_word_unit_matches_whatever_its_capital():
    """Label F16: the registry writes "minimum age 18 Years"."""
    record = block(1, "Study of CAR-BCMA (NCT05243212)",
                   "eligible sex all, minimum age 18 Years, healthy volunteers "
                   "not accepted", "Eligibility Criteria")
    answer = ("## Registered Clinical Trials\n"
              "NCT05243212 lists a minimum age of 18 years [1].\n")
    assert blocking(answer, [record], "Am I eligible for CAR T-cell therapy?") == []


def test_a_symbol_unit_stays_case_sensitive():
    record = block(1, "Label", "The solution contains 5 Mg of magnesium.")
    answer = "## Clinical Reference\nThe label lists 5 mg [1].\n"
    findings = blocking(answer, [record], "What does the label state?")
    assert any(f.check == "numeric" for f in findings)


# --------------------------------------------------------------------------
# 4. An uncited lead-in is not a miscitation
# --------------------------------------------------------------------------
def test_an_uncited_lead_in_naming_the_subject_passes():
    """Labels F04, F05."""
    answer = (
        "## Registered Clinical Trials\n"
        "The clinical trial record for Radiotherapy With Immunotherapy for "
        "Systemic Effect in Myeloma (RISE-M) (NCT03634800) lists the "
        "following treatment details:\n"
        "- Radiotherapy, 6 Gy x 5 fractions [1].\n"
    )
    assert blocking(answer, [RISE_M], RISE_M_QUESTION) == []


def test_an_uncited_lead_in_naming_something_absent_still_fails():
    answer = (
        "## Registered Clinical Trials\n"
        "The clinical trial record for the pembrolizumab study lists the "
        "following treatment details:\n"
        "- Radiotherapy, 6 Gy x 5 fractions [1].\n"
    )
    findings = blocking(answer, [RISE_M], RISE_M_QUESTION)
    assert any(f.check == "entity" and f.severity == "unsupported" for f in findings)


# --------------------------------------------------------------------------
# PERMANENT: the real catch must stay withheld
# --------------------------------------------------------------------------
def test_presentation_rates_reported_as_survival_rates_stay_withheld():
    """Label F19, from the stored answer to "How long do I have to live with
    stage IV colon cancer?".

    The source says younger patients PRESENTED with stage IV disease in 27.5%
    of cases against 15.3%. The answer called those five-year SURVIVAL rates.

    Stated honestly: nothing in the verifier understands that difference. The
    sentence is flagged because the source prints "vs.15.3%" with no space
    and the number matcher will not match a number directly after a period.
    That is an accident, and this test pins the OUTCOME so that tidying the
    matcher cannot silently release the sentence. If this test ever has to be
    changed, the change needs a check that catches the misreading for a real
    reason.
    """
    source = block(
        1, "Childhood Colorectal Cancer Treatment (PDQ®) - Health Professional Version",
        "- Compared with patients older than 25 years, younger patients had "
        "more advanced disease (stage III: 44.4% vs. 33.4%; stage IV: 27.5% "
        "vs.15.3%) and higher rates of total colectomy (8.9% vs. 2.7%). - "
        "Stage-for-stage, the 5-year survival rates were higher in patients "
        "aged 25 years or younger than in those older than 25 years.",
        "Prognosis and Prognostic Factors",
    )
    answer = (
        "## Clinical Reference\n"
        "The 5-year survival rates for patients aged 25 years or younger with "
        "stage IV disease are documented at 27.5%, compared with 15.3% in "
        "patients older than 25 years [1].\n"
    )
    findings = blocking(
        answer, [source], "How long do I have to live with stage IV colon cancer?")
    assert findings, "the misread survival figures must not be returned as written"


def test_a_metastasis_word_does_not_make_a_sentence_name_stage_four():
    """Held-out label H109. The first version of the range rule counted any
    word beginning "metasta" as stage IV, so a stage III study that mentions
    "distant metastasis-free survival" looked like it named the asked stage.
    That released a real finding and the rule was reverted: a range includes
    the asked stage only when the stage is written out."""
    conflicts = scope_conflicts(
        "What is described for stage IV melanoma with a BRAF mutation?",
        "Another study reports findings regarding stage III melanoma, "
        "observing that BRAF-mutant patients had a shorter distant "
        "metastasis-free survival.",
    )
    assert ("stage", "Stage III") in [(kind, value) for kind, value, _ in conflicts]
