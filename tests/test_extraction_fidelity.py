"""
Regression tests for the extraction defects found in the data-fidelity audit.

Every test here is built from a REAL example out of the corpus, quoted in the
test, because a synthetic fixture would have passed before the fix: each of
these bugs survived a full test suite precisely by looking like ordinary text.

The audit's own measurement tooling is tested too. A fidelity checker that
over-reports is not a harmless nuisance - its first version excused the very
defect it was written to find, and its second manufactured 2,446 cell
mismatches in tables that were correct.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src import artifacts, dailymed_cleaner, fidelity, medlineplus_cleaner, pmc_cleaner
from src.pdq_cleaner import _TreeBuilder  # noqa: F401  (import guard)


# --------------------------------------------------------------------------
# DEFECT A: ext-link dropped subtree-and-all, deleting inline identifiers
# --------------------------------------------------------------------------
# Verbatim from PMC13513849, the article that started the audit.
JATS_WITH_ACCESSION = """<article><body><sec><title>Results</title>
<p>To better investigate the relationship between PAR2 and tumor
aggressiveness, we analyzed the <ext-link
xmlns:xlink="http://www.w3.org/1999/xlink"
xlink:href="https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE113512"
ext-link-type="uri">GSE113512</ext-link> dataset [<xref rid="B28"
ref-type="bibr">28</xref>], which focuses on intratumoral heterogeneity.</p>
</sec></body></article>"""


def _jats_body(xml: str) -> str:
    article = pmc_cleaner.parse_fulltext_xml(xml.encode("utf-8"), "PMCTEST")
    return article.abstract + "\n" + "\n".join(body for _, body in article.sections)


def test_an_accession_inside_a_link_survives_cleaning():
    """The sentence must still name the dataset.

    Dropping `ext-link` deleted the accession and left "we analyzed the
    dataset" - fluent, grammatical, and about nothing. One article lost four
    GEO accessions this way, and no retrieval metric could see it.
    """
    body = _jats_body(JATS_WITH_ACCESSION)
    assert "GSE113512" in body
    assert "analyzed the GSE113512 dataset" in body


def test_the_citation_marker_is_still_removed():
    """Fixing the link must not bring the citation numbers back."""
    body = _jats_body(JATS_WITH_ACCESSION)
    assert "[28]" not in body
    assert not re.search(r"\[\s*\d+\s*\]", body)


def test_a_bare_url_printed_as_its_own_label_is_still_dropped():
    """Keeping link text must not start indexing addresses as prose."""
    xml = JATS_WITH_ACCESSION.replace(
        ">GSE113512</ext-link>", ">http://ssbio.cau.ac.kr/software/logbb_pred/</ext-link>"
    )
    body = _jats_body(xml)
    assert "ssbio" not in body
    assert "cau.ac.kr" not in body


# --------------------------------------------------------------------------
# DEFECT B: brackets emptied by marker removal were cleaned once, not to
# fixed point
# --------------------------------------------------------------------------
def test_brackets_emptied_by_removal_do_not_survive():
    """"Murat (;)" reached the index. Removing "[28]" from "(GSE7696; [28])"
    leaves "(GSE7696; [])", and only after "[]" goes is "( ; )" visible."""
    text = "using the Gravendeel (GSE16011; []), Rembrandt (GSE68848; []) datasets"
    cleaned = pmc_cleaner._clean_prose(text)
    assert "(;)" not in cleaned
    assert "[]" not in cleaned
    assert "( ;" not in cleaned
    # The accessions themselves must be untouched.
    assert "(GSE16011)" in cleaned
    assert "(GSE68848)" in cleaned


# --------------------------------------------------------------------------
# DEFECT C: words fused across a line break in an SPL
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw, joined, separated",
    [
        ("laboratory abnormalities<br/>Grading is based on",
         "abnormalitiesGrading", "abnormalities Grading"),
        ("Meitheal Pharmaceuticals<br/>Chicago, IL 60631",
         "PharmaceuticalsChicago", "Pharmaceuticals Chicago"),
        ("Jazz Pharmaceuticals Ireland Limited<br/>Dublin, Ireland",
         "LimitedDublin", "Limited Dublin"),
    ],
)
def test_a_line_break_does_not_fuse_two_words(raw, joined, separated):
    """A fused token matches nothing AND removes both its parts from the
    posting list: "abnormalitiesGrading" costs the chunk "abnormalities"."""
    from xml.etree import ElementTree as ET

    element = ET.fromstring(f"<paragraph>{raw}</paragraph>")
    text = dailymed_cleaner._clean(dailymed_cleaner._flatten(element))
    assert joined not in text
    assert separated in text


def test_a_trademark_superscript_still_separates_rather_than_vanishes():
    """The existing rule this fix was modelled on must keep working."""
    from xml.etree import ElementTree as ET

    element = ET.fromstring("<paragraph>HERCESSI<sup>TM</sup>treatment</paragraph>")
    text = dailymed_cleaner._clean(dailymed_cleaner._flatten(element))
    assert "HERCESSItreatment" not in text
    assert "HERCESSI treatment" in text


# --------------------------------------------------------------------------
# DEFECT E: the space before a leading decimal point, in four cleaners
# --------------------------------------------------------------------------
P_VALUE_CASES = [
    "relative risk [RR], 1.18 ; 95% CI , 1.01-1.36 ; P = .03 ) and mucositis",
    "HR, 0.91 ; 95% CI , 0.82-1.00 ; P = .06 ) .",
    "the difference was significant ( P < .001 ) .",
]


@pytest.mark.parametrize("text", P_VALUE_CASES)
@pytest.mark.parametrize(
    "clean",
    [pmc_cleaner._clean_prose, dailymed_cleaner._clean],
    ids=["pmc", "dailymed"],
)
def test_a_p_value_keeps_the_space_before_its_decimal_point(text, clean):
    """1,166 statistics across 149 documents read "P =.03".

    Beyond looking wrong, "=.03" is one token where there were two, so the
    value stops being findable as ".03" and the operator as "=". The Part 4
    verifier also has to match numbers in an answer against a cited chunk, and
    a chunk that writes "P =.03" fails that match for no reason.
    """
    cleaned = clean(text)
    assert "=." not in cleaned
    assert "<." not in cleaned
    assert re.search(r"P [<=] \.\d", cleaned)


def test_ordinary_stray_space_before_punctuation_is_still_removed():
    """The lookahead must not disable the rule it is narrowing."""
    assert pmc_cleaner._clean_prose("the end of a sentence .") == "the end of a sentence."
    assert pmc_cleaner._clean_prose("a list , and more ;") == "a list, and more;"


def test_the_medlineplus_pattern_has_the_same_lookahead():
    """All four cleaners carried the same bug; all four must carry the fix."""
    assert medlineplus_cleaner._SPACE_BEFORE_PUNCT_RE.sub(r"\1", "P = .03") == "P = .03"
    assert medlineplus_cleaner._SPACE_BEFORE_PUNCT_RE.sub(r"\1", "done .") == "done."


# --------------------------------------------------------------------------
# DEFECT F: punctuation left behind by a removed cross-reference
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw, must_not_contain, must_contain",
    [
        ("Hormones Relugolix reduced LH, FSH (), and testosterone concentrations.",
         "()", "FSH, and testosterone"),
        ("will increase adagrasib concentrations,, which may increase risk.",
         ",,", "concentrations, which"),
    ],
)
def test_a_removed_cross_reference_leaves_no_punctuation_behind(
    raw, must_not_contain, must_contain
):
    cleaned = dailymed_cleaner._clean(raw)
    assert must_not_contain not in cleaned
    assert must_contain in cleaned


# --------------------------------------------------------------------------
# Invariant 2: the only normalisation this project applies is lossless
# --------------------------------------------------------------------------
def test_only_hyphen_variants_are_folded():
    """U+2010 and U+2011 are visually identical to ASCII and mean the same;
    U+00AD renders as nothing. Nothing else may be folded."""
    assert fidelity.fold_hyphens("follow‐up") == "follow-up"
    assert fidelity.fold_hyphens("long‑term") == "long-term"
    assert fidelity.fold_hyphens("sur­vival") == "survival"


@pytest.mark.parametrize(
    "text",
    ["50 mg/m²", "≥ 18 years", "≤ 3 times ULN", "5 µg/mL",
     "TGF-β signalling", "−40% change", "a ± 2 range"],
)
def test_the_fold_does_not_touch_a_character_that_carries_meaning(text):
    """Invariant 2 forbids NFKC and any fold that rewrites a unit or an
    operator. "m²" must not become "m2" and "≥" must not become ">=";
    the audit asserts such characters SURVIVE, never rewrites them."""
    assert fidelity.fold_hyphens(text) == text


def test_nfkc_would_not_be_lossless_which_is_why_it_is_not_used():
    """The proof obligation invariant 2 attaches to normalisation.

    This is the evidence for the choice rather than an assertion of it: NFKC
    rewrites exactly the characters an oncology corpus cannot afford to lose.
    """
    import unicodedata

    for text, changed in [
        ("50 mg/m²", "50 mg/m2"),
        ("5 µg", "5 μg"),
        ("the ﬁrst", "the first"),
    ]:
        assert unicodedata.normalize("NFKC", text) == changed
        assert fidelity.fold_hyphens(text) == text


# --------------------------------------------------------------------------
# The artifact scanner: one positive and one negative per detector
# --------------------------------------------------------------------------
def test_a_suspended_hyphen_is_not_reported_as_a_broken_word():
    """"pre- or post-treatment" is correct English and was the majority of
    the hyphen-break findings before the conjunction lookahead."""
    for correct in ["pre- or post-treatment hydration",
                    "up- and down-regulated phosphopeptides",
                    "fore- and hind-limbs"]:
        assert not artifacts._HYPHEN_BREAK_RE.search(correct)


def test_a_real_hyphenated_line_break_is_still_reported():
    assert artifacts._HYPHEN_BREAK_RE.search("treat- ment was given")
    assert artifacts._HYPHEN_BREAK_RE.search("che- motherapy regimen")


def test_mojibake_is_detected_and_ordinary_accents_are_not():
    assert artifacts._MOJIBAKE_RE.search("the patientâ€™s dose")
    assert not artifacts._MOJIBAKE_RE.search("Sjögren syndrome")
    assert not artifacts._MOJIBAKE_RE.search("café-au-lait macules")


def test_fused_words_are_split_only_where_both_halves_are_source_words():
    vocabulary = {"abnormalities", "grading", "breast", "cancer"}
    kind, note = artifacts.classify_unknown("abnormalitiesGrading", vocabulary)
    assert kind == "fused_words"
    assert note == "abnormalities + grading"
    # A word that merely happens to split into two words is not a fusion if it
    # is in the source; the caller checks membership first.
    kind, _ = artifacts.classify_unknown("zzzqqq", vocabulary)
    assert kind == "unclassified"


def test_a_split_word_needs_both_halves_to_be_unknown():
    """"lung cancer" must never be reported because "lungcancer" exists
    somewhere; both halves being real words is what rules it out."""
    vocabulary = {"rearrangements", "lung", "cancer", "lungcancer"}
    assert artifacts.split_word_candidates("re arrangements of ALK", vocabulary) == [
        ("re arrangements", "rearrangements")
    ]
    assert artifacts.split_word_candidates("lung cancer staging", vocabulary) == []


# --------------------------------------------------------------------------
# The measurement tooling itself
# --------------------------------------------------------------------------
def test_coverage_needs_a_majority_of_runs_not_a_single_one():
    """A research abstract restates sentences from its own introduction. One
    shared run marked the whole abstract carried through, and every word
    unique to it was then reported lost from a document that never had it."""
    raw = ["alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu",
           "completely different words about an unrelated clinical topic here now"]
    cleaned = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu"
    assert fidelity.covered_paragraphs(cleaned, raw) == [0]


def test_drift_accepts_any_verbatim_run():
    """The reverse direction must not reject a paragraph the cleaner merged
    from several source lines: eight words in a row do not coincide."""
    raw_text = ("alpha beta gamma delta epsilon zeta eta theta "
                "and some other text entirely")
    merged = ["alpha beta gamma delta epsilon zeta eta theta plus a lot of "
              "additional wording the cleaner joined on from elsewhere"]
    assert fidelity.covered_paragraphs(
        raw_text, merged, floor=fidelity.ANY_RUN
    ) == [0]
    assert fidelity.covered_paragraphs(raw_text, merged) == []


def test_a_placeholder_cache_path_matches_the_fetcher_layout():
    """The audit reads the fetchers' cache. If the sharding changes, this must
    fail rather than silently find nothing and report zero defects."""
    path = fidelity.cache_path("europepmc", "ft__PMC13513849")
    assert path.parent.name == "24"
    assert path.name.startswith("ft__PMC13513849.")
    assert path.suffix == ".gz"

def test_a_single_sentence_paragraph_is_not_a_duplicate_of_itself():
    """Counting paragraphs and sentences together made every one-sentence
    paragraph score 2 - once at each level - and report as repeated. That was
    20,988 findings across 3,140 of 4,172 documents, and the documents each
    contained exactly one copy."""
    doc = fidelity.CleanedDocument(
        path=Path("x.md"), tier="t", title="T", provenance=[], headings=[],
        paragraphs=[
            "The safety and effectiveness of this drug has not been "
            "established in pediatric patients.",
            "A second and quite different sentence about something else here.",
        ],
        source_url="",
    )
    assert artifacts.duplicate_blocks(doc) == []


def test_a_genuinely_repeated_paragraph_is_still_reported():
    repeated = ("The recommended dosage modifications for adverse reactions "
                "are provided in the table above.")
    doc = fidelity.CleanedDocument(
        path=Path("x.md"), tier="t", title="T", provenance=[], headings=[],
        paragraphs=[repeated, "Something entirely different in between here.",
                    repeated],
        source_url="",
    )
    found = artifacts.duplicate_blocks(doc)
    assert [count for count, _ in found] == [2]


# --------------------------------------------------------------------------
# DEFECT G: separators left adjacent by citation removal
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw, expected",
    [
        # Real: two citation markers removed from between a period and a comma.
        ("metabolic rewiring.,, Restoration of miR-126 expression",
         "metabolic rewiring. Restoration of miR-126 expression"),
        ("inter- and intratumoral heterogeneity,,, which contributes",
         "inter- and intratumoral heterogeneity, which contributes"),
        ("the forest plot is shown in,, respectively. Next.",
         "the forest plot is shown in, respectively. Next."),
    ],
)
def test_separator_runs_collapse_to_the_first_mark(raw, expected):
    """830 doubled commas and 2,102 ".," runs reached the index.

    The first mark is the author's; the rest were holding citation markers
    apart. Nothing is upgraded - a comma does not become a period because the
    run happened to contain one.
    """
    assert pmc_cleaner._clean_prose(raw) == expected


@pytest.mark.parametrize(
    "text", ["an ellipsis ... is left alone", "a quote truncated . . . here"]
)
def test_an_ellipsis_is_not_collapsed(text):
    """It is the source's own punctuation. Collapsing it would rewrite text
    the source wrote, which the first invariant forbids outright."""
    assert "..." in pmc_cleaner._clean_prose(text)


@pytest.mark.parametrize("text", ["a decimal 0.29 survives", "and 1,234 patients"])
def test_numbers_are_not_touched_by_the_separator_rule(text):
    assert pmc_cleaner._clean_prose(text) == text


def test_a_hyphenation_variant_is_a_genuine_source_form_not_damage():
    """57 of 61 sampled "unclassified" findings were this: the source writes
    "CYP1A2-," or "ACSL4-mediated" with its own hyphenation and the document's
    token has the same characters in the same order. Invariant 1 says a
    source's own spelling is left alone, so it must not be reported as a
    defect - and leaving 1,349 of these in the same bucket as 94 real fusions
    made both useless."""
    source_tokens = {"cyp1a2", "cyp2c19", "cyp2c9", "mediated", "metabolism"}
    kind, note = artifacts.classify_unknown("CYP2C19", set(), source_tokens)
    assert kind == "hyphenation_variant"
    assert note == "same characters as a source token"


def test_a_real_fusion_is_not_mistaken_for_a_hyphenation_variant():
    """"-20 degC" + "Store thawed aliquots" fused into "CStore". Its
    characters are NOT contiguous in the source, which is what separates it
    from a hyphenation difference."""
    # The source has "C" and "Store" as two tokens; it does not have
    # "CStore". A substring test over the squashed source would have found
    # "cstore" inside "...20 degC Store thawed..." and excused the fusion -
    # which is how `fused_words` silently fell from 11 to 0.
    source_tokens = {"store", "thawed", "aliquots"}
    kind, _ = artifacts.classify_unknown("CStore", {"store"}, source_tokens)
    # Not a variant, which is the whole point. It lands in `unclassified`
    # rather than `fused_words` because its left half is the one-character
    # unit symbol from "-20 degC", below the fusion splitter's three-character
    # minimum. Reported as unexplained is correct; relabelled as a genuine
    # source form - which the substring test did - is not.
    assert kind != "hyphenation_variant"
    assert kind == "unclassified"

    # A fusion with two full words is still identified as one.
    kind, note = artifacts.classify_unknown(
        "cellsCAR", {"cells", "car"}, {"cells", "car"}
    )
    assert kind == "fused_words"
