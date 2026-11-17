"""
Parser tests for the four cleaners added at the 4,000-document scale-up:
Europe PMC JATS XML, ClinicalTrials.gov JSON, DailyMed SPL XML and MedlinePlus
health topics.

Each test fixture is a cut-down version of the real markup, including the
specific quirks that were found by running the cleaners against live data and
reading the output. Those quirks are each called out, because they are the
reason the cleaner is more than a tag-stripper:

  JATS      - <xref> citation markers become "survival improved 1213" if their
              text is kept; the Methods section is dropped on purpose.
  CTG JSON  - free text is markdown-escaped, so "50 mg/m\\^2" and "Age \\>=18"
              arrive with backslashes; inclusion/exclusion headings are
              load-bearing and must survive.
  SPL XML   - the document <title> is the FDA "HIGHLIGHTS" boilerplate, not the
              drug name; sub-sections are coded "SPL UNCLASSIFIED" and only
              their position says what they belong to; "<sup>TM</sup>" glues
              itself to the next word.
  MedlinePlus - section headings are the text BETWEEN paragraphs, lists nest,
              and the API wraps query matches in highlight spans.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.dailymed_cleaner import SPLParseError, parse_spl_xml
from src.dailymed_cleaner import to_markdown_document as spl_markdown
from src.medlineplus_cleaner import (
    MedlinePlusParseError,
    parse_summary,
    parse_topic,
    strip_markup,
)
from src.medlineplus_cleaner import to_markdown_document as topic_markdown
from src.pmc_cleaner import PMCParseError, parse_fulltext_xml
from src.pmc_cleaner import to_markdown_document as pmc_markdown
from src.trials_cleaner import TrialParseError, parse_study
from src.trials_cleaner import to_markdown_document as trial_markdown


# ==========================================================================
# Europe PMC / JATS
# ==========================================================================
JATS = """<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink">
  <front>
    <journal-meta><journal-title-group>
      <journal-title>Journal of Test Oncology</journal-title>
    </journal-title-group></journal-meta>
    <article-meta>
      <article-id pub-id-type="doi">10.1234/test.2024.1</article-id>
      <title-group><article-title>Trastuzumab in HER2-positive disease</article-title></title-group>
      <contrib-group><contrib><name><surname>Smith</surname></name></contrib></contrib-group>
      <aff>Department of Imaginary Medicine</aff>
      <pub-date><year>2024</year></pub-date>
      <permissions>
        <license xlink:href="https://creativecommons.org/licenses/by/4.0/">
          <license-p>This is an open access article under the CC BY licence.</license-p>
        </license>
      </permissions>
      <abstract>
        <sec><title>Background</title><p>HER2-positive breast cancer accounts for a
          share of all diagnoses and has historically carried a poorer prognosis.</p></sec>
        <sec><title>Methods</title><p>We reviewed a registry cohort of patients who
          received adjuvant therapy between two stated calendar years.</p></sec>
      </abstract>
    </article-meta>
  </front>
  <body>
    <sec><title>1. Introduction</title>
      <p>Survival has improved with HER2-directed therapy<xref ref-type="bibr" rid="b1">12</xref><xref ref-type="bibr" rid="b2">13</xref> over the last two decades in most reported series.</p>
    </sec>
    <sec><title>2. Materials and Methods</title>
      <p>Patients were identified from a registry and followed for a median of sixty months after diagnosis of their disease.</p>
    </sec>
    <sec><title>3. Results</title>
      <sec><title>3.1 Overall survival</title>
        <p>Median overall survival was longer in the treated group than in the untreated comparison group across every stratum examined.</p>
      </sec>
      <table-wrap><label>Table 1</label><table><tr><td>99</td><td>42</td></tr></table></table-wrap>
      <p>Figures are shown for the whole cohort and for each prespecified subgroup of interest.</p>
    </sec>
    <sec><title>4. Discussion</title>
      <p>These findings are consistent with earlier reports and should be interpreted with the usual caveats of registry data.</p>
    </sec>
    <sec><title>5. Conclusions</title>
      <p>HER2-directed therapy was associated with longer survival in this registry cohort of patients.</p>
    </sec>
    <sec><title>Acknowledgements</title><p>We thank the registry staff for their assistance with this project.</p></sec>
  </body>
  <back>
    <ack><p>Funded by nobody in particular, with no competing interests declared.</p></ack>
    <ref-list><ref id="b1"><mixed-citation>Someone et al. A prior paper. 2011.</mixed-citation></ref></ref-list>
  </back>
</article>
"""


@pytest.fixture(scope="module")
def article():
    return parse_fulltext_xml(JATS.encode("utf-8"), "PMC999999")


def test_jats_metadata(article):
    assert article.title == "Trastuzumab in HER2-positive disease"
    assert article.journal == "Journal of Test Oncology"
    assert article.year == "2024"
    assert article.doi == "10.1234/test.2024.1"
    assert "creativecommons.org/licenses/by/4.0" in article.license_url


def test_jats_keeps_the_indexed_sections(article):
    headings = [heading for heading, _ in article.sections]
    assert headings == ["Introduction", "Results", "Discussion", "Conclusions"]


def test_jats_drops_methods_references_and_acknowledgements(article):
    headings = [heading for heading, _ in article.sections]
    assert "Methods" not in headings
    body = "\n".join(body for _, body in article.sections)
    assert "registry staff" not in body          # acknowledgements
    assert "A prior paper" not in body           # reference list
    assert "median of sixty months" not in body  # methods
    assert any("Materials and Methods" in d for d in article.dropped_sections)


def test_jats_drops_tables_but_keeps_the_prose_around_them(article):
    results = next(body for heading, body in article.sections if heading == "Results")
    assert "99" not in results and "Table 1" not in results
    assert "prespecified subgroup" in results


def test_jats_removes_citation_markers_without_mangling_the_sentence(article):
    """<xref>12</xref><xref>13</xref> must not survive as "1213"."""
    introduction = next(
        body for heading, body in article.sections if heading == "Introduction"
    )
    assert "1213" not in introduction
    assert "HER2-directed therapy over the last two decades" in introduction


def test_jats_keeps_structured_abstract_subheadings(article):
    assert "**Background.**" in article.abstract
    assert "**Methods.**" in article.abstract   # abstract methods ARE kept


def test_jats_nested_subsection_becomes_a_run_in_not_a_new_section(article):
    results = next(body for heading, body in article.sections if heading == "Results")
    assert "**3.1 Overall survival.**" in results


def test_jats_markdown_has_the_right_header_and_sections(article):
    markdown = pmc_markdown(article, "cc by")
    assert markdown.startswith("# Trastuzumab in HER2-positive disease\n")
    assert "> Source: https://europepmc.org/article/PMC/PMC999999" in markdown
    assert "> License: cc by" in markdown
    assert "Research findings, not clinical guidance" in markdown
    assert "## Abstract" in markdown
    assert "## Conclusions" in markdown
    assert "## Methods" not in markdown


def test_jats_word_budget_is_applied():
    article_short = parse_fulltext_xml(JATS.encode("utf-8"), "PMC999999")
    markdown = pmc_markdown(article_short, "cc by", max_words=40)
    assert "Trimmed to ~40 words" in markdown


@pytest.mark.parametrize("payload", [
    b"not xml at all",
    b"<html><body>error</body></html>",
    b"<article><front/></article>",
])
def test_jats_unusable_input_raises_for_the_caller_to_skip(payload):
    with pytest.raises(PMCParseError):
        parse_fulltext_xml(payload, "PMC1")


# ==========================================================================
# ClinicalTrials.gov
# ==========================================================================
STUDY = {
    "protocolSection": {
        "identificationModule": {
            "nctId": "NCT01234567",
            "briefTitle": "A Study of Drug X in Advanced Breast Cancer",
            "officialTitle": "A Randomized Phase 2 Study of Drug X",
        },
        "statusModule": {
            "overallStatus": "ACTIVE_NOT_RECRUITING",
            "startDateStruct": {"date": "2020-02"},
            "completionDateStruct": {"date": "2024-06"},
        },
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Test Sponsor"}},
        "descriptionModule": {
            "briefSummary": "To determine the activity of Drug X in participants "
                            "with advanced breast cancer.",
            "detailedDescription": "Participants receive Drug X until progression.",
        },
        "conditionsModule": {
            "conditions": ["Breast Neoplasms", "Metastatic Breast Cancer"],
            "keywords": ["HER2", "antibody"],
        },
        "designModule": {
            "studyType": "INTERVENTIONAL",
            "phases": ["PHASE2"],
            "designInfo": {
                "allocation": "RANDOMIZED",
                "primaryPurpose": "TREATMENT",
                "maskingInfo": {"masking": "DOUBLE"},
            },
            "enrollmentInfo": {"count": 120, "type": "ACTUAL"},
        },
        "armsInterventionsModule": {
            "interventions": [
                {"type": "DRUG", "name": "Drug X",
                 "description": "Drug X 50 mg/m\\^2 IV on Day 1 of each cycle."},
            ],
            "armGroups": [{"label": "Drug X", "type": "EXPERIMENTAL",
                           "description": "Receives Drug X."}],
        },
        "outcomesModule": {
            "primaryOutcomes": [{"measure": "Progression-free survival",
                                 "timeFrame": "Up to 24 months"}],
            "secondaryOutcomes": [{"measure": "Overall survival"}],
        },
        "eligibilityModule": {
            "eligibilityCriteria": "Inclusion Criteria:\n\n* Age \\>=18 years\n"
                                   "* Histologically confirmed breast cancer\n\n"
                                   "Exclusion Criteria:\n\n* Prior Drug X\n",
            "sex": "ALL",
            "minimumAge": "18 Years",
            "healthyVolunteers": False,
        },
    }
}


@pytest.fixture(scope="module")
def record():
    return parse_study(STUDY)


def test_trial_fields(record):
    assert record.nct_id == "NCT01234567"
    assert record.status == "Active not recruiting"
    assert record.phases == ("Phase2",)
    assert record.study_type == "Interventional"
    assert record.enrollment == "120 (Actual)"
    assert record.sponsor == "Test Sponsor"
    assert record.masking == "Double"


def test_trial_unescapes_markdown_escapes(record):
    """"50 mg/m\\^2" and "Age \\>=18" must not keep their backslashes."""
    assert "mg/m^2" in record.interventions[0]
    assert "\\" not in record.interventions[0]
    assert "Age >=18 years" in record.eligibility
    assert "\\" not in record.eligibility


def test_trial_markdown_sections(record):
    markdown = trial_markdown(record)
    for heading in ("## Study Status and Design", "## Conditions",
                    "## Study Summary", "## Interventions",
                    "## Eligibility Criteria", "## Outcome Measures"):
        assert heading in markdown


def test_trial_markdown_keeps_inclusion_exclusion_structure(record):
    markdown = trial_markdown(record)
    assert "**Inclusion Criteria:**" in markdown
    assert "**Exclusion Criteria:**" in markdown
    # The order matters: an exclusion read as an inclusion inverts the meaning.
    assert markdown.index("**Inclusion Criteria:**") < markdown.index(
        "**Exclusion Criteria:**"
    )


def test_trial_markdown_frames_eligibility_as_the_records_own_list(record):
    markdown = trial_markdown(record)
    assert "the record lists the following eligibility criteria" in markdown.lower()
    assert "NOT clinical guidance" in markdown
    assert "not an assessment of any reader" in markdown


def test_trial_markdown_states_status_in_the_body_not_only_the_header(record):
    """A terminated trial quoted as ongoing is a factual error, so status has
    to be where a retrieval can find it."""
    markdown = trial_markdown(record)
    body = markdown.split("## Study Status and Design", 1)[1]
    assert "Active not recruiting" in body


def test_trial_markdown_does_not_report_outcomes_as_results(record):
    markdown = trial_markdown(record)
    assert "Primary outcome measures the record lists" in markdown


def test_trial_title_carries_the_registry_id(record):
    assert "NCT01234567" in trial_markdown(record).splitlines()[0]


@pytest.mark.parametrize("payload", [
    {}, {"protocolSection": {}},
    {"protocolSection": {"identificationModule": {}}},
    {"protocolSection": {"identificationModule": {"nctId": "NCT1"}}},
])
def test_trial_unusable_record_raises(payload):
    with pytest.raises(TrialParseError):
        parse_study(payload)


# ==========================================================================
# DailyMed SPL
# ==========================================================================
SPL = """<?xml version="1.0"?>
<document xmlns="urn:hl7-org:v3">
  <title>These highlights do not include all the information needed to use
    DRUGX safely and effectively. See full prescribing information for DRUGX.</title>
  <effectiveTime value="20240115"/>
  <versionNumber value="7"/>
  <author><assignedEntity><representedOrganization>
    <name>Test Pharma Inc.</name>
  </representedOrganization></assignedEntity></author>
  <component><structuredBody>
    <component><section>
      <code code="34066-1" displayName="BOXED WARNING SECTION"/>
      <title>WARNING: SEVERE TOXICITY</title>
      <text><paragraph>Severe toxicity has occurred with DRUGX<sup>TM</sup>treatment in
        patients receiving concurrent therapy.</paragraph></text>
    </section></component>
    <component><section>
      <code code="34067-9" displayName="INDICATIONS &amp; USAGE SECTION"/>
      <title>1 INDICATIONS AND USAGE</title>
      <component><section>
        <code code="42229-5" displayName="SPL UNCLASSIFIED SECTION"/>
        <title>1.1 Metastatic Breast Cancer</title>
        <text><paragraph>DRUGX is indicated for the treatment of metastatic breast
          cancer in adults who have received prior chemotherapy.</paragraph></text>
      </section></component>
    </section></component>
    <component><section>
      <code code="34068-7" displayName="DOSAGE &amp; ADMINISTRATION SECTION"/>
      <title>2 DOSAGE AND ADMINISTRATION</title>
      <text>
        <paragraph>The recommended dosage is 100 mg orally once daily [see Warnings and Precautions (5.1)].</paragraph>
        <table><tr><td>Grade 2</td><td>Reduce dose</td></tr></table>
      </text>
    </section></component>
    <component><section>
      <code code="34069-5" displayName="HOW SUPPLIED SECTION"/>
      <title>16 HOW SUPPLIED</title>
      <text><paragraph>NDC 00000-000-00, bottles of 30 tablets.</paragraph></text>
    </section></component>
    <component><section>
      <code code="51945-4" displayName="PACKAGE LABEL.PRINCIPAL DISPLAY PANEL"/>
      <title>PRINCIPAL DISPLAY PANEL</title>
      <text><paragraph>DRUGX 100 mg carton artwork text.</paragraph></text>
    </section></component>
  </structuredBody></component>
</document>
"""

LISTING_TITLE = "DRUGX (DRUG X) TABLET, FILM COATED [TEST PHARMA INC.]"


@pytest.fixture(scope="module")
def label():
    return parse_spl_xml(SPL.encode("utf-8"), "set-id-1", LISTING_TITLE)


def test_spl_prefers_the_listing_title_over_the_highlights_preamble(label):
    """The document <title> is FDA boilerplate; using it would prefix 20 words
    of identical text onto every chunk of every label."""
    assert "highlights" not in label.title.lower()
    assert label.title.lower().startswith("drugx")


def test_spl_guards_the_highlights_title_even_without_a_listing_title():
    fallback = parse_spl_xml(SPL.encode("utf-8"), "set-id-1")
    assert "highlights" not in fallback.title.lower()


def test_spl_metadata(label):
    assert label.labeler == "Test Pharma Inc."
    assert label.effective_date == "20240115"
    assert label.version == "7"


def test_spl_keeps_clinical_sections_in_canonical_order(label):
    headings = [heading for heading, _ in label.sections]
    assert headings == ["Boxed Warning", "Indications and Usage",
                        "Dosage and Administration"]


def test_spl_drops_packaging_and_how_supplied(label):
    body = "\n".join(body for _, body in label.sections)
    assert "NDC 00000" not in body
    assert "carton artwork" not in body


def test_spl_uncoded_subsection_is_filed_under_its_coded_ancestor(label):
    indications = next(
        body for heading, body in label.sections if heading == "Indications and Usage"
    )
    assert "**1.1 Metastatic Breast Cancer.**" in indications
    assert "metastatic breast" in indications.lower()


def test_spl_drops_tables_and_cross_references(label):
    dosage = next(
        body for heading, body in label.sections
        if heading == "Dosage and Administration"
    )
    assert "100 mg orally once daily" in dosage
    assert "see Warnings and Precautions" not in dosage
    assert "Reduce dose" not in dosage


def test_spl_trademark_superscript_does_not_glue_to_the_next_word(label):
    """The source writes "DRUGX<sup>TM</sup>treatment"."""
    boxed = next(body for heading, body in label.sections if heading == "Boxed Warning")
    assert "TMtreatment" not in boxed
    assert "DRUGX treatment" in boxed


def test_spl_collapses_source_newlines_inside_a_paragraph(label):
    """SPL wraps text mid-sentence; those newlines must not become breaks."""
    indications = next(
        body for heading, body in label.sections if heading == "Indications and Usage"
    )
    assert "metastatic breast\ncancer" not in indications


def test_spl_markdown_header_and_framing(label):
    markdown = spl_markdown(label)
    assert markdown.startswith("# ")
    assert "> Source: https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=set-id-1" in markdown
    assert "Public domain (U.S. Government work)" in markdown
    assert "not a recommendation and not" in markdown
    assert "Label effective date: 2024-01-15" in markdown


@pytest.mark.parametrize("payload", [
    b"not xml", b"<document xmlns='urn:hl7-org:v3'><title>x</title></document>",
])
def test_spl_unusable_input_raises(payload):
    with pytest.raises(SPLParseError):
        parse_spl_xml(payload, "set-id")


# ==========================================================================
# MedlinePlus
# ==========================================================================
SUMMARY_HTML = (
    'What is <span class="qt0">breast</span> cancer?'
    "<p>Breast cancer is a cancer that starts in breast tissue. It happens when "
    "cells grow out of control and form a mass called a tumor.</p>"
    "What are the types of breast cancer?"
    "<p>The types include:</p>"
    "<ul><li>Ductal carcinoma, which begins in the ducts.</li>"
    "<li>Lobular carcinoma, which begins in the lobules.</li></ul>"
    "What are the treatments?"
    "<p>Treatments include:</p>"
    "<ul><li>Surgery such as <ul><li>A mastectomy</li><li>A lumpectomy</li></ul></li>"
    "<li>Radiation therapy</li></ul>"
    "Can breast cancer be prevented?"
    "<p>There is no sure way to prevent breast cancer, but you can lower your risk.</p>"
)


def test_strip_markup_removes_highlight_spans_and_fixes_spacing():
    assert strip_markup('<span class="qt0">breast</span> cancer?') == "breast cancer?"
    assert strip_markup("tumor<span>.</span>") == "tumor."


def test_summary_sections_are_rebuilt_from_between_paragraph_text():
    sections = parse_summary(SUMMARY_HTML)
    headings = [heading for heading, _ in sections]
    assert headings == [
        "What is breast cancer?",
        "What are the types of breast cancer?",
        "What are the treatments?",
        "Can breast cancer be prevented?",
    ]


def test_summary_lists_become_bullets_not_headings():
    sections = dict(parse_summary(SUMMARY_HTML))
    types_body = sections["What are the types of breast cancer?"]
    assert "- Ductal carcinoma, which begins in the ducts." in types_body
    assert "- Lobular carcinoma, which begins in the lobules." in types_body


def test_a_nested_list_does_not_swallow_the_next_heading():
    """The bug this fixture exists for: a non-greedy </ul> match ended at the
    INNER list close, so the following question became the last bullet and two
    sections silently merged."""
    sections = dict(parse_summary(SUMMARY_HTML))
    assert "Can breast cancer be prevented?" in sections
    treatments = sections["What are the treatments?"]
    assert "Can breast cancer be prevented" not in treatments
    assert "A mastectomy" in treatments


def test_topic_requires_a_title_and_a_summary():
    with pytest.raises(MedlinePlusParseError):
        parse_topic("https://example.org", "", SUMMARY_HTML)
    with pytest.raises(MedlinePlusParseError):
        parse_topic("https://example.org", "Breast Cancer", "")


def test_topic_markdown_header_and_sections():
    topic = parse_topic(
        "https://medlineplus.gov/breastcancer.html", "Breast Cancer", SUMMARY_HTML,
        alt_titles=("Paget's Disease of Breast",),
        mesh_terms=("Breast Neoplasms",),
    )
    markdown = topic_markdown(topic)
    assert markdown.startswith("# Breast Cancer\n")
    assert "> Source: https://medlineplus.gov/breastcancer.html" in markdown
    assert "Public domain (U.S. Government work)" in markdown
    assert "## What is breast cancer?" in markdown
    assert "MeSH terms: Breast Neoplasms" in markdown
    assert topic.word_count() > 40


def test_navigation_sections_are_dropped():
    html = 'Learn More<p>Links to other sites about breast cancer and screening.</p>'
    assert parse_summary(html) == []


def test_dailymed_title_is_stored_as_the_source_states_it():
    from src.dailymed_cleaner import _pretty_title
    raw = "OGIVRI (TRASTUZUMAB-DKST) KIT  OGIVRI (TRASTUZUMAB-DKST) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION [BIOCON BIOLOGICS INC.]"
    assert _pretty_title(raw) == " ".join(raw.split())          # only whitespace is collapsed
    long = "A (B) " * 40 + "[LABELER]"
    assert _pretty_title(long) == long.strip() and len(_pretty_title(long)) > 160
