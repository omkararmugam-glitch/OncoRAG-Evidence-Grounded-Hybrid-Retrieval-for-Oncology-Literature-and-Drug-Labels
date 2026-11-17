"""Tests for the NCI PDQ cleaner.

Every fixture reproduces a structure found on a real PDQ page (breast health
professional / non-small cell lung patient, fetched September 2026). None of
these would be caught by treating PDQ HTML as markup that only needs its tags
stripped.
"""

from __future__ import annotations

import re

from src.pdq_cleaner import (
    PDQDocument,
    PDQSection,
    clean_inline,
    parse_pdq_page,
    table_text,
    parse_html,
    to_markdown_document,
    trim_document,
)

HP_URL = "https://www.cancer.gov/types/breast/hp/breast-treatment-pdq"
PATIENT_URL = "https://www.cancer.gov/types/lung/patient/non-small-cell-lung-treatment-pdq"


def page(body: str, title: str = "Breast Cancer Treatment (PDQ&#174;)&#8211;Health Professional Version") -> str:
    return (
        f"<html><body><h1>{title}</h1><div class='accordion'>{body}</div>"
        "<div class='document-dates'><strong>Updated:</strong>"
        "<time datetime='2025-04-25T12:00:00Z'>April 25, 2025</time></div>"
        "<p>Reviewed by the PDQ Adult Treatment Editorial Board.</p></body></html>"
    )


def section(heading: str, inner: str, level: int = 2, sid: str = "_1") -> str:
    return f"<section id='{sid}'><h{level}>{heading}</h{level}><div class='pdq-sections'>{inner}</div></section>"


def render(body: str, url: str = HP_URL, budget: int = 10_000) -> str:
    return to_markdown_document(parse_pdq_page(page(body), url), budget)


# ----------------------------------------------------------------- citations
class TestCitations:
    def test_single_citation_is_removed(self):
        out = render(section("Incidence", "<p>New cases in 2025:[<a href='#cit/section_1.1'>1</a>]</p>"))
        assert "New cases in 2025:" in out
        assert "[1]" not in out and "[" not in out.split("\n## ", 1)[1]

    def test_citation_ranges_and_lists_are_removed(self):
        out = render(section("S", "<p>Shown in trials.[<a href='#cit/a'>2</a>-<a href='#cit/b'>4</a>] "
                                  "And again.[<a href='#cit/c'>5</a>,<a href='#cit/d'>6</a>]</p>"))
        assert "Shown in trials. And again." in out

    def test_no_bracketed_number_can_survive(self):
        """This project cites as [n]; a PDQ reference number would pass as one."""
        out = render(section("S", "<p>A.[<a href='#cit/x'>12</a>] B.[<a href='#cit/y'>3</a>, <a href='#cit/z'>7</a>]</p>"))
        assert not re.search(r"\[\s*\d", out)

    def test_level_of_evidence_is_kept_but_not_bracketed(self):
        """Detected by text: the popup call is in onclick, not href."""
        html = ("<p>Survival improved.[<a href='/Common/PopUps/popDefinition.aspx?id=1' "
                "onclick=\"javascript:popWindow('defbyid','X'); return(false);\">"
                "Level of evidence B1</a>]</p>")
        out = render(section("S", html))
        assert "Survival improved. (Level of evidence B1)" in out or "(Level of evidence B1)" in out
        assert "[Level of evidence" not in out


# ------------------------------------------------------------ dropped content
class TestDropped:
    def test_reference_list_after_h6_is_dropped(self):
        out = render(section("S", "<p>Body text.</p><h6>References</h6><ol><li>Smith J. A trial.</li></ol>"))
        assert "Body text." in out and "Smith J." not in out

    def test_key_points_box_is_dropped(self):
        out = render(section("S", "<div class='key-points'><h3>Key Points</h3><ul><li>Restated heading.</li></ul></div>"
                                  "<p>Real content.</p>"), url=PATIENT_URL)
        assert "Real content." in out and "Restated heading" not in out

    def test_figures_and_navigation_are_dropped(self):
        out = render(section("S", "<nav class='in-this-section'><ul><li>Jump link</li></ul></nav>"
                                  "<figure><img alt='Anatomy drawing'/><figcaption>Caption</figcaption></figure>"
                                  "<p>Kept.</p>"))
        assert "Kept." in out and "Jump link" not in out and "Anatomy" not in out and "Caption" not in out

    def test_boilerplate_sections_are_dropped(self):
        body = (section("Treatment of Stage II", "<p>Real treatment text.</p>", sid="_1")
                + section("Current Clinical Trials", "<p>Search for trials.</p>", sid="_2")
                + section("About This PDQ Summary", "<p>Purpose of this summary.</p>", sid="_3"))
        out = render(body)
        assert "Real treatment text." in out
        assert "Search for trials" not in out and "Purpose of this summary" not in out

    def test_footnote_superscripts_do_not_fuse_into_words(self):
        """PDQ marks table footnotes as <span class='sup'>a</span>."""
        out = render(section("S", "<p>Definition of Stage Groups<span class='sup'>a</span> and Tis<sup>b</sup>.</p>"))
        assert "Groupsa" not in out and "Tisb" not in out
        assert "Definition of Stage Groups and Tis." in out


# ---------------------------------------------------------------------- tables
class TestTables:
    def test_rowspan_is_filled_down(self):
        table = parse_html(
            "<table><caption>Table 1. Subtypes</caption><thead><tr><th>Location</th><th>Subtype</th></tr></thead>"
            "<tfoot><tr><td colspan='2'>NOS = not otherwise specified.</td></tr></tfoot>"
            "<tbody><tr><td rowspan='2'>Ductal</td><td>In situ</td></tr><tr><td>Invasive</td></tr></tbody></table>"
        ).find_all("table")[0]
        text = table_text(table)
        assert "| Ductal | In situ |" in text
        assert "| Ductal | Invasive |" in text          # the spanned cell is repeated
        assert text.startswith("**Table 1. Subtypes**")
        assert "Table notes: NOS = not otherwise specified." in text

    def test_colspan_spanning_the_row_collapses_to_one_cell(self):
        table = parse_html("<table><tbody><tr><td>A</td><td>B</td></tr>"
                           "<tr><td colspan='2'>Whole row</td></tr></tbody></table>").find_all("table")[0]
        assert "| Whole row |" in table_text(table)


# ---------------------------------------------------------------- structure
class TestStructure:
    def test_metadata_is_extracted(self):
        doc = parse_pdq_page(page(section("S", "<p>x y z.</p>")), HP_URL)
        assert doc.version == "health professional"
        assert doc.updated == "April 25, 2025"
        assert doc.board == "PDQ Adult Treatment Editorial Board"
        assert doc.title.endswith("–Health Professional Version")      # the page's own dash, not rewritten

    def test_source_url_line_is_emitted_for_ingestion(self):
        out = render(section("S", "<p>x.</p>"))
        assert f"> Source: {HP_URL}" in out

    def test_nested_sections_keep_their_levels(self):
        inner = "<p>Intro.</p>" + section("HER2-Positive", "<p>Trastuzumab text.</p>", level=3, sid="_2")
        out = render(section("Systemic Therapy", inner))
        assert "## Systemic Therapy" in out and "### HER2-Positive" in out
        assert out.index("Intro.") < out.index("### HER2-Positive")

    def test_unclosed_paragraphs_do_not_swallow_siblings(self):
        out = render(section("S", "<p>First<p>Second"))
        assert "First" in out and "Second" in out


# ------------------------------------------------------------------- budget
def _doc(sections: list[PDQSection]) -> PDQDocument:
    return PDQDocument(title="T", url=HP_URL, version="health professional",
                       updated="", board="", sections=sections)


def _words(n: int, tag: str) -> str:
    return " ".join(f"{tag}{i}" for i in range(n)) + "."


class TestBudget:
    def test_small_document_is_kept_whole(self):
        doc = _doc([PDQSection(2, "A", [_words(50, "a")])])
        sections, truncated = trim_document(doc, 1000)
        assert not truncated and sections[0].items == doc.sections[0].items

    def test_every_top_level_section_survives_water_filling(self):
        doc = _doc([PDQSection(2, f"S{i}", [_words(800, f"s{i}w")]) for i in range(5)])
        sections, truncated = trim_document(doc, 1000)
        assert truncated and len(sections) == 5

    def test_deep_hierarchy_does_not_starve_to_empty_headings(self):
        """The HER2-positive subsection was once dropped whole by starvation."""
        deep = PDQSection(2, "Systemic Therapy", [
            PDQSection(3, f"Subtype {i}", [PDQSection(4, f"Part {j}", [_words(600, f"x{i}{j}")])
                                           for j in range(5)])
            for i in range(6)
        ])
        doc = _doc([deep] + [PDQSection(2, f"Other {k}", [_words(900, f"o{k}")]) for k in range(8)])
        md = to_markdown_document(doc, 1500)
        lines = md.splitlines()
        heads = [(i, len(m.group(1))) for i, l in enumerate(lines) if (m := re.match(r"^(#+) ", l))]
        for (i, level), (j, nxt) in zip(heads, heads[1:] + [(len(lines), 0)]):
            has_text = "\n".join(lines[i + 1:j]).strip()
            assert has_text or nxt > level, f"empty leaf heading: {lines[i]}"

    def test_budget_is_spent_but_never_exceeded(self):
        doc = _doc([PDQSection(2, f"S{i}", [_words(120, f"p{i}{k}") for k in range(10)]) for i in range(6)])
        md = to_markdown_document(doc, 2000)
        body = md.split("\n## ", 1)[1]    # everything after the header block
        assert 1800 <= len(body.split()) <= 2000

    def test_tables_are_cut_between_rows(self):
        rows = "\n".join(f"| r{i} | value {i} with several words here |" for i in range(200))
        table = f"**Table 9. Stages**\n| Col A | Col B |\n| --- | --- |\n{rows}"
        doc = _doc([PDQSection(2, "Stages", [table])])
        md = to_markdown_document(doc, 300)
        assert "**Table 9. Stages**" in md and "| Col A | Col B |" in md
        assert "(table truncated)" in md
        assert all(l.startswith("|") or l in ("**Table 9. Stages**", "(table truncated)")
                   for l in md.split("## Stages", 1)[1].strip().splitlines())


def test_clean_inline_normalises_whitespace_and_punctuation():
    assert clean_inline("A  word ,\n next .") == "A word, next."


def test_headings_below_h3_become_bold_lead_ins_not_chunk_boundaries():
    """h4/h5 slivers as headings made 32% of chunks under 60 tokens."""
    inner = section("Adjuvant therapy", "<p>Trastuzumab for one year.</p>", level=4, sid="_3")
    body = section("Systemic Therapy", section("HER2-Positive", inner, level=3, sid="_2"))
    out = render(body)
    assert "### HER2-Positive" in out
    assert "#### Adjuvant therapy" not in out
    assert "**Adjuvant therapy.**" in out


# ------------------------------------------- the NSCLC misattribution chain
class TestMisattributionChain:
    """Three defects that together put second-line drugs under first-line."""

    def test_lists_nested_inside_a_div_stay_nested(self):
        """PDQ wraps sub-lists in <div class='pdq-content-list'>; they once fused."""
        html = ("<p>Options include:</p><div class='pdq-content-list'><ol>"
                "<li>Chemotherapy.<div class='pdq-content-list'><ul>"
                "<li>Docetaxel.</li><li>Pemetrexed.</li></ul></div></li></ol></div>")
        out = render(section("S", html))
        assert "- Chemotherapy." in out
        assert "  - Docetaxel." in out and "  - Pemetrexed." in out
        assert "Docetaxel.Pemetrexed" not in out and "Chemotherapy. Docetaxel" not in out

    def test_a_lead_in_is_dropped_when_its_list_is_cut(self):
        from src.pdq_cleaner import _trim_blocks
        long_list = "\n".join(f"- option {i} " + "word " * 40 for i in range(10))
        text, truncated = _trim_blocks(
            ["Intro paragraph with several words in it.", "Options for first-line include:", long_list],
            budget=20,
        )
        assert truncated
        assert not text.rstrip().endswith(":")
        assert "first-line include" not in text


def test_starvation_fallback_keeps_a_lead_in_with_its_list():
    """The fallback once took only the first BLOCK, keeping "...include:" alone."""
    from src.pdq_cleaner import trim_section
    lead_in = "Treatment options for newly diagnosed disease include:"
    options = "\n".join(f"- Option {i} with a short description." for i in range(8))
    subs = [PDQSection(4, f"Sub {i}", ["words " * 500]) for i in range(15)]
    section = PDQSection(3, "First-Line Therapy", [lead_in, options] + subs)
    trimmed = trim_section(section, 60)
    text = "\n".join(i for i in trimmed.items if isinstance(i, str))
    assert lead_in in text
    assert "- Option 0" in text          # the list came with it


def test_patient_trial_search_boilerplate_is_dropped():
    out = render(section("Treatment of Untreated AML",
                         "<p>Real treatment text.</p><p>Use our clinical trial search to find trials.</p>"
                         "<p>Learn more about these treatments in the Treatment Option Overview.</p>"),
                 url=PATIENT_URL)
    assert "Real treatment text." in out
    assert "clinical trial search" not in out and "Learn more about these" not in out


# ------------------------------------------ NCI cancer.gov pages (not PDQ)
def nci_page(title: str, body: str, date: str = "December 2, 2025") -> str:
    return (f"<html><body><main><article><h1>{title}</h1>{body}"
            f"<div class='cgdp-document-dates'><time datetime='x'>{date}</time></div>"
            "</article></main></body></html>")


class TestNciPages:
    def test_multi_section_page_uses_section_tags(self):
        from src.pdq_cleaner import parse_nci_article
        page = nci_page("Signs and Symptoms", (
            "<div class='cgdp-field-intro-text'><p>Intro text.</p></div>"
            "<nav class='cgdp-on-this-page'><ul><li>Jump</li></ul></nav>"
            "<section class='cgdp-article-body__section'><h2>What are the symptoms?</h2>"
            "<ul><li>a lump</li></ul></section>"))
        title, updated, items = parse_nci_article(page)
        assert title == "Signs and Symptoms" and updated == "December 2, 2025"
        assert items[0] == "Intro text."
        assert items[1].heading == "What are the symptoms?"
        assert all("Jump" not in str(i) for i in items)

    def test_single_section_page_uses_a_div_and_is_not_dropped(self):
        """'What Is Breast Cancer?' uses <div> where others use <section>."""
        from src.pdq_cleaner import parse_nci_article
        page = nci_page("What Is Breast Cancer?",
                        "<div class='cgdp-article-body__section'><p>Breast cancer starts in the breast.</p></div>")
        _t, _u, items = parse_nci_article(page)
        assert items == ["Breast cancer starts in the breast."]

    def test_combined_document_is_labelled_not_pdq(self):
        from src.pdq_cleaner import combine_nci_pages
        pages = [("https://www.cancer.gov/types/breast/symptoms",
                  nci_page("Signs and Symptoms", "<section class='cgdp-article-body__section'>"
                           "<h2>Symptoms</h2><p>A lump in the breast.</p></section>"))]
        doc = combine_nci_pages(pages, "Breast Cancer - Patient Information (NCI, not PDQ)",
                                "https://www.cancer.gov/types/breast")
        out = to_markdown_document(doc, 1000)
        assert "NOT a PDQ summary" in out
        assert "PDQ(R) cancer information summary" not in out
        assert "> Source: https://www.cancer.gov/types/breast" in out
        assert "## Signs and Symptoms" in out and "### Symptoms" in out
