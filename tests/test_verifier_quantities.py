"""
The verifier's quantity extraction and matching, on the failures found in this
release's own evidence (the v1.0 battery, the coverage re-run, the held-out
set) and, for each, the case that must STILL fail.

The matcher exists to keep a VALUE honest: "8 mg" is not "8 mg/kg", and
"1,000" is not "2,000". Every loosening here is about how a quantity is
written; each is paired with a negative that holds the value fixed.

The last group pins a hole found while reproducing a failure: the extractor
read "1,000 mg" as "000 mg", and "000 mg" is present inside "2,000 mg", so a
WRONG dose was accepted.
"""

from __future__ import annotations

import pytest

from src.answer_verifier import (
    _quantity_supported,
    quantities,
    verify_answer,
)
from src.context_builder import ContextBlock


def supported(answer: str, source: str) -> dict[str, bool]:
    return {token: _quantity_supported(token, source) for token in quantities(answer)}


# --------------------------------------------------------------------------
# compound units: the extractor must capture the whole unit
# --------------------------------------------------------------------------
@pytest.mark.parametrize("answer, source", [
    # coverage re-run: a correct IPS answer was withheld
    ("Albumin level lower than 40 g/L [1].",
     "- Albumin level lower than 40 g/L. - Hemoglobin level lower than 105 g/L."),
    # held-out hmix-05
    ("a lipase level of 157 IU/L [1]",
     "a lipase level of 157 IU/L and pancreatic amylase level of 86 IU/L."),
    # held-out hnum-34
    ("initial dosing at 12.8 mg/kg/dose BID [1]",
     "Initial dosing will be 12.8 mg/kg/dose BID with escalation planned"),
    ("temozolomide at 200 mg/m^2 for 5 days [1]",
     "Temozolomide to be given at 200 mg/m^2 x 5 days"),
    # battery b-mix-03
    ("maximums of 30 mg/day at dose level I [4]",
     "with maximum of 30 mg/day at dose level I, 35 mg/day at level II"),
    # battery b-num-08: the label's flattened superscript leaves a space
    ("a single dose of 0.58 mg/m 2 and 1.3 mg/m 2 [2]",
     "single Yondelis dose of 0.58 mg/m 2 and 1.3 mg/m 2 on"),
    # battery b-num-06
    ("(0.6 mg to 9 mg/m 2bsa/day) [1]",
     "doses (0.6 mg to 9 mg/m 2bsa/day) for oral or intravenous use"),
])
def test_a_compound_unit_in_the_source_matches_the_answer(answer, source):
    assert all(supported(answer, source).values())


@pytest.mark.parametrize("answer, source", [
    ("a dose of 8 mg on day 1 [1]", "a dose of 8 mg/kg on day 1"),
    ("Albumin below 40 g [1]", "Albumin level lower than 40 g/L."),
    ("a level of 157 IU [1]", "a lipase level of 157 IU/L"),
    ("12 mg/kg [1]", "120 mg/kg"),
    ("200 mg/m^2 [1]", "2000 mg/m^2"),
    ("a dose of 100 mg [1]", "a dose of 100 mg/m2 weekly"),
])
def test_a_longer_unit_in_the_source_is_still_a_different_quantity(answer, source):
    """The guard the whole matcher exists for: the source's unit continuing
    past where the answer's stopped means a different dose."""
    assert not all(supported(answer, source).values())


def test_a_drug_dose_is_not_confused_with_the_same_number_in_another_unit():
    assert not all(supported("a dose of 12.8 mg/kg [1]",
                             "a dose of 12.8 mg/m2 [1]").values())


def test_the_ratio_of_two_quantities_is_still_one_token():
    assert quantities("supplied as 30 mg/3 mL (10 mg/mL) vials") == [
        "30 mg/3 mL", "10 mg/mL"]


def test_a_period_abbreviation_is_not_a_unit():
    """'5 U.S. hospitals' must not yield '5 U'."""
    assert quantities("5 U.S. hospitals participated") == []


# --------------------------------------------------------------------------
# thousands separators, and the hole they hid
# --------------------------------------------------------------------------
def test_a_number_with_a_thousands_separator_is_extracted_whole():
    """It was extracted from its second half, as '000 mg/m2'."""
    assert quantities("capecitabine 1,000 mg/m2 or 1,250 mg/m2") == [
        "1,000 mg/m2", "1,250 mg/m2"]


def test_a_thousands_dose_matches_the_flattened_label_text():
    """Battery b-rec-08. The stored chunk reads '1,000 mg/m 2or 1,250 mg/m
    2orally': the superscript's 2 is glued to the next word, so a letter
    directly after an area exponent must not defeat the match."""
    assert all(supported(
        "1,000 mg/m2 or 1,250 mg/m2 orally twice daily [1]",
        "is 1,000 mg/m 2or 1,250 mg/m 2orally twice daily for the first 14 days",
    ).values())


@pytest.mark.parametrize("answer, source", [
    ("a dose of 1,000 mg [1]", "a dose of 2,000 mg"),
    ("a dose of 1,000 mg [1]", "a dose of 11,000 mg"),
    ("a dose of 1,000 mg [1]", "a dose of 1,000,000 mg"),
    ("a dose of 000 mg [1]", "a dose of 2,000 mg"),
    # the other half of the same hole: the TAIL of a thousands number
    ("a dose of 250 mg [1]", "a dose of 1,250 mg"),
    ("a dose of 250 mg/m2 [1]", "is 1,250 mg/m2 orally"),
])
def test_a_wrong_thousands_dose_is_no_longer_accepted(answer, source):
    """THE HOLE. 'a dose of 1,000 mg' against a source saying 2,000 mg used to
    pass, because '000 mg' is inside '2,000 mg'."""
    assert not all(supported(answer, source).values())


def test_a_wrong_dose_fails_verification_end_to_end():
    block = ContextBlock(
        number=1, chunk_id="c::0", document_id="d", title="Capecitabine Label",
        section="Dosage", source_tier="clinical_reference", doc_path="x",
        text="The recommended dosage is 2,000 mg/m2 orally twice daily.", score=1.0)
    report = verify_answer(
        "## Clinical Reference\nThe recommended dosage is 1,000 mg/m2 orally "
        "twice daily [1].\n", [block], question="What is the capecitabine dose?")
    assert any(f.check == "numeric" for f in report.blocking)


# --------------------------------------------------------------------------
# p-values
# --------------------------------------------------------------------------
@pytest.mark.parametrize("answer, source", [
    ("log-rank P = 0.916 for EFS [3]", "(log-rank P = 0.916), whereas OS"),
    ("(p = 0.01) and ($p > 0.05$) [1]", "cases (p = 0.01). The difference (p > 0.05) was"),
    ("p = 0.916 [1]", "P = 0.916"),
])
def test_a_p_value_matches_whatever_its_spacing_or_case(answer, source):
    assert all(supported(answer, source).values())


@pytest.mark.parametrize("answer, source", [
    ("p < 0.05 [1]", "p < 0.5"),
    ("p = 0.916 [1]", "p = 0.691"),
    ("p = 0.01 [1]", "p = 0.010 and p = 0.012"),
    ("p < 0.05 [1]", "p > 0.05"),
])
def test_a_different_p_value_is_still_different(answer, source):
    assert not all(supported(answer, source).values())


# --------------------------------------------------------------------------
# the end-to-end case from the coverage re-run
# --------------------------------------------------------------------------
IPS_BLOCK = ContextBlock(
    number=1, chunk_id="c::44", document_id="d",
    title="Hodgkin Lymphoma Treatment (PDQ)", section="Prognostic Factors",
    source_tier="clinical_reference", doc_path="x",
    text=("The following adverse prognostic factors for advanced classic "
          "Hodgkin lymphoma (HL) have been combined into the International "
          "Prognostic Score (IPS): - Albumin level lower than 40 g/L. - "
          "Hemoglobin level lower than 105 g/L. - Male sex."),
    score=1.0)


def test_the_correct_ips_answer_passes():
    answer = ("## Clinical Reference\nThe IPS combines factors including an "
              "albumin level lower than 40 g/L and a hemoglobin level lower "
              "than 105 g/L [1].\n")
    report = verify_answer(answer, [IPS_BLOCK],
                           question="What is the International Prognostic Score?")
    assert [f for f in report.blocking if f.check == "numeric"] == []


def test_a_wrong_ips_threshold_fails():
    answer = ("## Clinical Reference\nThe IPS includes an albumin level lower "
              "than 45 g/L [1].\n")
    report = verify_answer(answer, [IPS_BLOCK],
                           question="What is the International Prognostic Score?")
    assert any(f.check == "numeric" for f in report.blocking)
