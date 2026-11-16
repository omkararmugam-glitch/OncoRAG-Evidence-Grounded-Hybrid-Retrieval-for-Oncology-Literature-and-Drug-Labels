"""
Display restructuring: closing notices placed where they are needed, headings
labelled from the cited documents, and NOTHING ELSE changed.
"""

from __future__ import annotations

import re

from src.answer_display import restructure
from src.corpus_raw import words
from src.llm_provider import ONCOLOGY_DISCLAIMER, RESEARCH_DISCLAIMER, TRIALS_DISCLAIMER

CLIN = "Clinical Reference (PDQ Health Professional Version)"
PAT = "Patient Information (NCI Patient Version)"
TRIAL = "Registered Clinical Trials"
RES = "What the Research Literature Reports"


def answer(*sections: tuple[str, str], notices: tuple[str, ...] = (), sources: bool = True) -> str:
    out = ""
    for heading, body in sections:
        out += f"## {heading}\n\n{body}\n\n"
    if sources:
        out += "## Sources\n\n- [1] A document\n\n"
    return out + "\n".join(notices) + "\n"


def block(tier, doc="d1", section="Overview"):
    return {"source_tier": tier, "document_id": doc, "section": section}


def test_trials_notice_attaches_to_the_trials_section_before_sources():
    text = answer((CLIN, "A label states a dose [1]."), (TRIAL, "A study lists criteria [2]."),
                  notices=(ONCOLOGY_DISCLAIMER, TRIALS_DISCLAIMER))
    d = restructure(text, [block("clinical_reference", "l1", "Dosage and Administration"),
                           block("clinical_trials", "t1")], ["clinical_reference", "clinical_trials"],
                    {"l1": "fda_label", "t1": "clinical_trial_record"})
    kinds = {n.kind: n for n in d.notices}
    assert kinds["trial_records"].attached_to == TRIAL and kinds["treatment"].attached_to.startswith("Clinical Reference")
    md = d.markdown
    assert md.index(TRIALS_DISCLAIMER) < md.index("## Sources")
    assert md.index(ONCOLOGY_DISCLAIMER) < md.index("## Registered Clinical Trials")
    assert md.rstrip().endswith("- [1] A document")                       # nothing is stacked after Sources


def test_treatment_notice_is_not_shown_for_non_treatment_patient_content():
    text = answer((PAT, "Financial toxicity is the burden of costs [1]."), notices=(ONCOLOGY_DISCLAIMER,))
    d = restructure(text, [block("patient_facing", "p1", "General Information About Financial Toxicity")],
                    ["patient_facing"], {"p1": "pdq"})
    assert d.notices[0].placement == "omitted" and "no cited content" in d.notices[0].reason
    assert ONCOLOGY_DISCLAIMER not in d.markdown


def test_treatment_notice_is_kept_for_patient_content_about_treatment():
    text = answer((PAT, "Surgery is one option [1]."), notices=(ONCOLOGY_DISCLAIMER,))
    d = restructure(text, [block("patient_facing", "p1", "Treatment Option Overview")], ["patient_facing"],
                    {"p1": "pdq"})
    assert d.notices[0].placement == "end_of_section"
    assert ONCOLOGY_DISCLAIMER in d.markdown


def test_headings_are_labelled_from_the_documents_not_a_fixed_string():
    text = answer((CLIN, "A label states a dose [1]."), notices=())
    d = restructure(text, [block("clinical_reference", "l1")], ["clinical_reference"], {"l1": "fda_label"})
    assert "## Clinical Reference (FDA drug label)" in d.markdown
    assert "PDQ Health Professional" not in d.markdown
    assert d.heading_labels == {CLIN: "Clinical Reference (FDA drug label)"}
    mixed = restructure(text, [block("clinical_reference", "l1"), block("clinical_reference", "l2")],
                        ["clinical_reference"], {"l1": "fda_label", "l2": "pdq"})
    assert "FDA drug label and NCI PDQ" in mixed.markdown


def test_nothing_else_changes_and_no_word_is_added():
    text = answer((CLIN, "A label states a dose of 5 mg/m2 [1]."), (RES, "A study reports 40% [2]."),
                  notices=(ONCOLOGY_DISCLAIMER, RESEARCH_DISCLAIMER))
    d = restructure(text, [block("clinical_reference", "l1", "Dosage"), block("research_literature", "r1")],
                    ["clinical_reference", "research_literature"], {"l1": "fda_label", "r1": "research_article"})
    assert set(words(d.markdown)) - set(words(text)) <= {"fda", "drug", "label", "open", "access", "research", "article"}
    body_lines = [l for l in text.split("\n") if l.strip() and not l.startswith("## ")
                  and l.strip() not in (ONCOLOGY_DISCLAIMER, RESEARCH_DISCLAIMER)]
    for line in body_lines:
        assert line in d.markdown
    for line in (ONCOLOGY_DISCLAIMER, RESEARCH_DISCLAIMER):       # a notice is moved, never edited, never doubled
        assert d.markdown.count(line) == 1


def test_a_notice_with_no_section_of_its_own_goes_before_sources():
    text = "Intro.\n\n## Sources\n\n- [1] x\n\n" + TRIALS_DISCLAIMER + "\n"
    d = restructure(text, [block("clinical_trials", "t1")], ["clinical_trials"], {"t1": "clinical_trial_record"})
    assert d.notices[0].placement == "before_sources"
    assert d.markdown.index(TRIALS_DISCLAIMER) < d.markdown.index("## Sources")


def test_empty_or_refusal_text_is_returned_unchanged():
    assert restructure("", [], [], {}).markdown == ""


def test_the_verbatim_field_is_untouched_by_the_api():
    """answer_markdown stays the model's text; only answer_display_markdown differs."""
    import service.services.answer as svc

    src = open(svc.__file__, encoding="utf-8").read()
    assert "answer_markdown=answer.answer or \"\"" in src


def test_two_unplaced_notices_without_a_sources_list_do_not_crash():
    """Regression: appending the first notice used to desynchronise the heading list."""
    from src.llm_provider import LEGAL_DISCLAIMER

    text = "Some answer text with no headings.\n\n" + TRIALS_DISCLAIMER + "\n" + RESEARCH_DISCLAIMER + "\n"
    d = restructure(text, [block("clinical_trials", "t1"), block("research_literature", "r1")],
                    ["clinical_trials", "research_literature"], {})
    assert {n.kind for n in d.notices} == {"trial_records", "research"}
    assert d.markdown.count(TRIALS_DISCLAIMER) == 1 and d.markdown.count(RESEARCH_DISCLAIMER) == 1


def test_sources_groups_are_labelled_from_metadata_and_never_say_pdq_for_dailymed():
    text = ("## " + CLIN + "\n\nA label states a dose [1]. A summary states a stage [2].\n\n## Sources\n\n"
            "**NCI PDQ health professional summary**\n- [1] Carmustine (Carmustine) Kit - Dosage\n\n"
            "**Open-access research article (Europe PMC / PMC OA)**\n- [2] A study - Results\n")
    blocks = [{"number": 1, "source_tier": "clinical_reference", "document_id": "clinical_reference/label_carmustine_x", "section": "Dosage"},
              {"number": 2, "source_tier": "research_literature", "document_id": "research_literature/a_study_pmc1", "section": "Results"}]
    d = restructure(text, blocks, ["clinical_reference", "research_literature"],
                    {"clinical_reference/label_carmustine_x": "fda_label", "research_literature/a_study_pmc1": "research_article"})
    sources = d.markdown.split("## Sources", 1)[1]
    assert "**FDA drug label**" in sources and "**Europe PMC article**" in sources
    assert "PDQ" not in sources
    assert "- [1] Carmustine (Carmustine) Kit - Dosage" in sources            # the list items are untouched


def test_sources_group_falls_back_to_the_document_id_when_no_type_was_recorded():
    text = "## " + CLIN + "\n\nA label states a dose [1].\n\n## Sources\n\n**NCI PDQ health professional summary**\n- [1] X - Dosage\n"
    d = restructure(text, [{"number": 1, "source_tier": "clinical_reference",
                            "document_id": "clinical_reference/label_x_abc", "section": "Dosage"}],
                    ["clinical_reference"], {})
    assert "**FDA drug label**" in d.markdown and "**NCI PDQ health professional summary**" not in d.markdown
