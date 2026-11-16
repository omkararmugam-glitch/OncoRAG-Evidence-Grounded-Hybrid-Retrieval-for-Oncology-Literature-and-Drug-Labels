"""
Corpus repairs: one positive and one negative example per class, with real text.

THE PROPERTY THAT MATTERS: a repair removes only what is approved and inserts no
word. Each test states what must go and, as importantly, what must stay.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest

from src.answer_verifier import _token_present, fold_dashes
from src.corpus_raw import raw_word_set, words
from src.corpus_repair import (
    carries_claim,
    drop_empty_headings,
    family_of,
    fix_pdq_version_label,
    remove_dangling_cross_references,
    repair_markdown,
    unescape_registry_text,
)

PDQ_HEADER = (
    "# Test Cancer Treatment (PDQ®) - Patient Version\n\n"
    "> Source: https://www.cancer.gov/x\n"
    "> NCI PDQ(R) cancer information summary, patient version. Public domain.\n\n"
)


# ---------------------------------------------------------------- boilerplate
def test_pdq_navigation_lines_are_removed_and_claims_are_kept():
    text = (PDQ_HEADER + "## Overview\n\nGo to Health Professional Version\n\n"
            "Stage II breast cancer is treated with surgery.\n\n"
            "Learn more about Chemotherapy to Treat Cancer.\n\n"
            "Other PDQ summaries containing information related to breast cancer include:\n\n"
            "- Breast Cancer Prevention\n- Breast Cancer Screening\n\n"
            "Radiation uses high-energy rays.\n")
    out = repair_markdown(text)
    assert "Go to Health Professional Version" not in out
    assert "Learn more about" not in out
    assert "Other PDQ summaries" not in out and "Breast Cancer Prevention" not in out
    assert "Stage II breast cancer is treated with surgery." in out        # a claim stays
    assert "Radiation uses high-energy rays." in out


def test_a_navigation_looking_line_that_carries_a_claim_is_kept():
    # A learn-more line naming a drug, a number or a gene symbol is not boilerplate.
    for line in ("Learn more about trastuzumab for HER2 disease.",
                 "Learn more about the 5-year survival rate.",
                 "Learn more about EGFR testing."):
        assert carries_claim(line)
        out = repair_markdown(PDQ_HEADER + "## Overview\n\n" + line + "\n\nOther text.\n")
        assert line in out


def test_medlineplus_banner_is_removed_only_as_a_whole_line():
    head = "# T\n\n> MedlinePlus health topic, U.S. National Library of Medicine.\n\n"
    out = repair_markdown(head + "## A\n\nBody text.\n\nNIH: National Cancer Institute\n")
    assert "NIH: National Cancer Institute" not in out and "Body text." in out
    kept = repair_markdown(head + "## A\n\nResearch at the NIH: National Cancer Institute found it.\n")
    assert "NIH: National Cancer Institute" in kept


def test_journal_footer_sections_are_dropped_but_a_results_section_is_not():
    head = "# T\n\n> Open-access research article, full text from Europe PMC / PMC OA.\n\n"
    text = (head + "## Results\n\nThe response rate was 40%.\n\n"
            "## Publisher’s note\n\nAll claims expressed in this article are solely those of the authors.\n\n"
            "## Generative AI statement\n\nThe author(s) declared that generative AI was not used.\n")
    out = repair_markdown(text)
    assert "Publisher" not in out and "Generative AI" not in out
    assert "The response rate was 40%." in out


# ------------------------------------------------------------------- headings
def test_a_heading_left_with_no_body_is_removed():
    out = drop_empty_headings("# Title\n\n## Used\n\nBody.\n\n## Description\n")
    assert "## Description" not in out and "## Used" in out


def test_a_parent_heading_over_a_subheading_is_kept():
    text = "# Title\n\n## Parent\n\n### Child\n\nBody.\n"
    assert drop_empty_headings(text) == text


# --------------------------------------------------------- dangling references
def test_dangling_see_is_removed_but_a_real_reference_is_kept():
    assert remove_dangling_cross_references("rejection (see). Next") == "rejection. Next"
    assert remove_dangling_cross_references("a [see,] b") == "a b"
    kept = "see Warnings and Precautions for details"
    assert remove_dangling_cross_references(kept) == kept


# ------------------------------------------------------------ registry entities
def test_registry_entities_are_decoded_once_and_twice_encoded_ones_too():
    assert unescape_registry_text("aged \\&gt;18 years") == "aged >18 years"
    assert unescape_registry_text("the \\&#34;gold standard\\&#34;") == 'the "gold standard"'
    assert unescape_registry_text("Cann et al.\\&amp;#39;s") == "Cann et al.'s"


def test_text_without_entities_is_untouched_by_the_entity_repair():
    text = "ANC >= 1.5 and 3 < 5"
    assert unescape_registry_text(text) == text        # the registry's own ASCII comparators stay


# ------------------------------------------------------------- pdq header label
def test_patient_version_header_is_corrected_from_the_title():
    text = ("# Grief (PDQ®) - Patient Version\n\n> Source: https://x\n"
            "> NCI PDQ(R) cancer information summary, health professional version. Public domain.\n")
    assert "patient version. Public" in fix_pdq_version_label(text)


def test_a_real_health_professional_header_is_left_alone():
    text = ("# Breast (PDQ®) - Health Professional Version\n\n> Source: https://x\n"
            "> NCI PDQ(R) cancer information summary, health professional version. Public domain.\n")
    assert fix_pdq_version_label(text) == text


# ------------------------------------------------------------- family and idempotence
def test_family_detection_and_idempotence():
    assert family_of(PDQ_HEADER) == "pdq"
    sample = PDQ_HEADER + "## A\n\nGo to Patient Version\n\nBody.\n\n## B\n"
    once = repair_markdown(sample)
    assert repair_markdown(once) == once


def test_a_repair_never_inserts_a_word():
    sample = (PDQ_HEADER + "## Overview\n\nGo to Health Professional Version\n\nText about surgery.\n\n"
              "Learn more about Surgery for Cancer.\n\n## Empty\n")
    before, after = set(words(sample)), set(words(repair_markdown(sample)))
    assert after <= before


# --------------------------------------------------------- dailymed superscripts
def _flatten_xml(xml: str) -> str:
    from src.dailymed_cleaner import _clean, _flatten

    return _clean(_flatten(ET.fromstring(xml)))


def test_unit_exponent_with_source_whitespace_is_repaired():
    xml = "<text><paragraph>a dose of 300 mg/m\n     <sup>2</sup>intravenously (IV) daily</paragraph></text>"
    assert _flatten_xml(xml) == "a dose of 300 mg/m2 intravenously (IV) daily"


def test_exponent_of_ten_is_written_unambiguously():
    xml = "<text><paragraph>count of 50 x 10\n <sup>9</sup>/L or more</paragraph></text>"
    assert _flatten_xml(xml) == "count of 50 x 10^9/L or more"


def test_a_footnote_digit_is_not_fused_to_the_preceding_word():
    xml = "<text><paragraph>Follow special handling procedures.<sup>1</sup> Next sentence</paragraph></text>"
    assert "procedures.1" in _flatten_xml(xml)          # unchanged: nothing before it is a unit
    xml2 = "<text><paragraph>the dose <sup>1</sup> was given</paragraph></text>"
    assert "dose" in _flatten_xml(xml2) and "dose1" not in _flatten_xml(xml2)


def test_repaired_words_exist_in_the_raw_reading():
    raw = "<p>300 mg/m\n   <sup>2</sup>intravenously and 10<sup>9</sup>/L</p>"
    cleaned = _flatten_xml("<text><paragraph>300 mg/m\n   <sup>2</sup>intravenously and 10<sup>9</sup>/L</paragraph></text>")
    assert set(words(cleaned)) <= raw_word_set(raw) | {"m2"}
    assert "m2" in raw_word_set(raw.replace("\n   ", ""))      # the joined reading contains it


# -------------------------------------------------------------- wikipedia templates
def test_nbsp_template_becomes_a_space_not_a_fusion():
    from src.wikipedia_cleaner import clean_wikitext

    cleaned = clean_wikitext("Chips ship 46{{nbsp}}million units. A rise above 0.2{{nbs}}ng/mL is notable.")
    assert "46 million" in cleaned and "0.2 ng/mL" in cleaned
    assert "46million" not in cleaned and "0.2ng" not in cleaned


def test_other_templates_are_still_removed():
    from src.wikipedia_cleaner import clean_wikitext

    assert "Short description" not in clean_wikitext("{{Short description|Blood cancer}}Leukemia is a cancer.")


# -------------------------------------------------------------- verifier dash folding
@pytest.mark.parametrize("answer_token, source", [
    ("18–75 years", "aged 18-75 years"), ("18-75 years", "aged 18–75 years"),
    ("ECOG 0–2", "ECOG 0-2"), ("1–3 days", "days 1-3 days"),
])
def test_dash_variants_compare_as_equal(answer_token, source):
    assert _token_present(answer_token, source)


@pytest.mark.parametrize("answer_token, source", [
    ("18–75 years", "aged 18-57 years"),     # different digits stay different
    ("1–3 days", "13 days"),                 # a range is not the number it spells
    ("−5 mg", "5 mg"),                       # a minus sign is not dropped
])
def test_dash_folding_does_not_make_different_values_equal(answer_token, source):
    assert not _token_present(answer_token, source)


def test_fold_dashes_changes_only_dash_characters():
    assert fold_dashes("a–b—c−d-e") == "a-b-c-d-e"
    assert fold_dashes("plain text 12") == "plain text 12"


# ------------------------------------------------- residual patterns (added after labelling)
def test_unclosed_and_nested_dangling_references_are_removed():
    assert remove_dangling_cross_references("severity [see,),]. Next").startswith("severity")
    assert "[see" not in remove_dangling_cross_references("treatment with Busulfan Injection [see,\n\n**5.5 Cardiac**")
    assert "seeand" not in remove_dangling_cross_references("as necessary [seeand\nPediatric use")


def test_a_real_see_reference_with_a_target_is_never_touched():
    kept = "dosing (see Table 2 for details) and [see Warnings and Precautions]"
    assert remove_dangling_cross_references(kept) == kept


def test_dangling_see_is_also_removed_from_research_articles():
    head = "# T\n\n> Open-access research article, full text from Europe PMC / PMC OA.\n\n"
    assert "(see)" not in repair_markdown(head + "## Results\n\nThe effect was clear (see) in cohort B.\n")


def test_typed_unit_with_a_space_in_the_raw_is_repaired_and_a_real_number_is_not():
    head = "# T\n\n> FDA Structured Product Labeling (SPL) from DailyMed.\n\n"
    out = repair_markdown(head + "## A\n\ndose on a mg/m 2 basis; counts of 50 x 10 9/L; 2 doses on day 3\n")
    assert "mg/m2 basis" in out and "10^9/L" in out and "2 doses on day 3" in out


def test_exponent_repair_does_not_touch_other_numbers():
    head = "# T\n\n> FDA Structured Product Labeling (SPL) from DailyMed.\n\n"
    text = head + "## A\n\ngiven 110 9/L is not an exponent; 10 mg and 3 weeks stay\n"
    out = repair_markdown(text)
    assert "110 9/L" in out and "10 mg" in out


def test_long_learn_more_paragraph_is_removed_but_one_naming_a_stage_is_kept():
    boiler = ("Learn more about choosing a doctor and getting a second opinion at Finding Cancer Care. "
              "You can contact NCI\u2019s Cancer Information Service via chat, email, or phone (both in English and "
              "Spanish) for help finding care.")
    out = repair_markdown(PDQ_HEADER + "## A\n\n" + boiler + "\n\nSurgery is an option.\n")
    assert "Cancer Information Service" not in out and "Surgery is an option." in out
    keep = "Learn more about Metastatic Breast Cancer, also called stage IV breast cancer."
    assert keep in repair_markdown(PDQ_HEADER + "## A\n\n" + keep + "\n\nText.\n")


def test_purpose_of_summary_is_content_not_boilerplate():
    text = PDQ_HEADER + "## Purpose of Summary\n\nThe purpose of this summary is to review the evidence.\n"
    assert "The purpose of this summary is to review the evidence." in repair_markdown(text)


def test_spaced_dash_template_keeps_words_apart():
    from src.wikipedia_cleaner import clean_wikitext

    out = clean_wikitext("monitored after treatment for prostate cancer{{snd}}more frequently in high-risk disease")
    assert "cancermore" not in out and "cancer \u2013 more frequently" in out


def test_preservation_reads_adjacent_wiki_links_as_the_joined_word():
    from src.corpus_raw import raw_word_set

    assert "nonepithelial" in raw_word_set("they are [[epithelium|non]][[epithelium|epithelial]] tumours")
