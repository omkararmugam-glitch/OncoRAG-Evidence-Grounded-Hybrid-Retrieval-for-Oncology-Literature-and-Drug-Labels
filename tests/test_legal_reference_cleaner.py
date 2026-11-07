"""Tests for the statutory-HTML and contract-text cleaners.

Both fixtures are cut down from real pages. The LII fragment keeps the two page
shapes that matter - the U.S. Code template, where each subdivision opens its
own div and the enumerator sits in a sibling span, and the UCC template, where
the text is pretty-printed <p> and <li> elements with newlines mid-sentence. The
contract fixture keeps fixed-width wrapping and a page break inside a sentence.
"""

from __future__ import annotations

from src.legal_reference_cleaner import (
    Clause,
    Statute,
    clauses_to_markdown,
    clean_contract_text,
    extract_clauses,
    parse_lii_page,
    statutes_to_markdown,
)

USCODE_PAGE = """
<html><head><title>x</title></head><body>
<h1>15 U.S. Code &sect; 1692e - False or misleading representations</h1>
<div class="tab-pane active" id="tab_default_1">
<text><div class="text">
<div class="section">
<span class="chapeau indent0">A <a href="/x">debt</a> collector may not use any false
representation. The following conduct is a violation:</span>
<div class="paragraph indent1"><a name="1"></a><span class="num" value="1">(1)</span>
<div class="content"> The false representation that the collector is vouched for by
the United States.</div>
</div>
<div class="paragraph indent1"><a name="2"></a><span class="num" value="2">(2)</span>
<div class="content"> The false representation of the character of any debt.</div>
</div>
<div class="sourceCredit">(<a href="/y">Pub. L. 90-321</a>, Sept. 20, 1977.)</div>
</div>
</div></text>
</div>
<div class="tab-pane" id="notes">Editorial notes that are not the law.</div>
</body></html>
"""

UCC_PAGE = """
<html><body>
<h1 class="title" id="page-title">
   &sect; 2-314. Implied Warranty: Merchantability; Usage of Trade.
  </h1>
<article data-history-node-id="1">
<div><div><div>
<p>
         (1) Unless excluded or modified, a warranty that the
         <a href="/ucc/2/2-105">
          goods
         </a>
         shall be merchantable is implied in a contract for their sale.
        </p>
<ul>
<li>
          (a) pass without objection in the trade; and
         </li>
<li>
          (b) are of fair average quality.
         </li>
</ul>
</div></div></div>
</article>
</body></html>
"""

CONTRACT = "\n".join([
    "                          DISTRIBUTOR AGREEMENT",
    "",
    "         1.  DEFINITIONS.  As used in this Agreement, the following terms",
    "shall have the meanings set forth below, and the parties agree that these",
    "definitions govern throughout.",
    "",
    "         2.  The parties agree as follows, without limitation.",
    "",
    "                                    Page -3-",
    "",
    "         4.  TERMINATION.  Either party may terminate this Agreement upon",
    "",
    "",
    "sixty (60) days written notice to the other party.",
    "",
    "         12. GOVERNING LAW",
    "",
    "         This Agreement shall be governed by the laws of the State of",
    "Delaware without regard to its conflict of laws principles.",
])


class TestParseLiiPage:
    def test_extracts_the_statute_from_the_us_code_template(self):
        statute = parse_lii_page(USCODE_PAGE, "https://example/1692e")
        assert statute is not None
        assert "debt collector may not use any false representation" in statute.body

    def test_splits_the_citation_from_the_title(self):
        statute = parse_lii_page(USCODE_PAGE, "https://example/1692e")
        assert statute.citation == "15 U.S. Code Section 1692e"
        assert statute.title == "False or misleading representations"

    def test_rejoins_an_enumerator_with_the_rule_it_numbers(self):
        """<span class="num">(1)</span> and its content are siblings, not nested."""
        statute = parse_lii_page(USCODE_PAGE, "https://example/1692e")
        assert "(1) The false representation that the collector is vouched for" in (
            statute.body
        )
        assert "\n\n(1)\n\n" not in statute.body

    def test_drops_the_enactment_credit(self):
        statute = parse_lii_page(USCODE_PAGE, "https://example/1692e")
        assert "Pub. L. 90-321" not in statute.body

    def test_drops_the_later_tabs_which_are_notes_not_law(self):
        statute = parse_lii_page(USCODE_PAGE, "https://example/1692e")
        assert "Editorial notes" not in statute.body

    def test_handles_the_ucc_template_too(self):
        statute = parse_lii_page(UCC_PAGE, "https://example/2-314")
        assert statute is not None
        assert "Implied Warranty" in statute.heading
        # The pretty-printed newlines inside the <a> must not survive as breaks.
        assert "shall be merchantable is implied in a contract" in statute.body
        assert "(a) pass without objection in the trade" in statute.body

    def test_does_not_split_a_section_number_on_its_own_hyphen(self):
        statute = parse_lii_page(UCC_PAGE, "https://example/2-314")
        assert "Section 2-314" in statute.heading
        assert "Section 2 - 314" not in statute.heading

    def test_returns_none_when_there_is_no_statute_body(self):
        assert parse_lii_page("<html><body>nothing</body></html>", "u") is None


class TestStatutesToMarkdown:
    def statutes(self):
        return [
            Statute("9 U.S. Code Section 2", "Validity", "Short. " * 20, "u1"),
            Statute("15 U.S. Code Section 45", "Unfair methods", "Long. " * 900, "u2"),
        ]

    def test_emits_one_h2_per_provision(self):
        document = statutes_to_markdown(
            document_title="Selected Provisions", statutes=self.statutes(),
            collection_url="https://example", note="n", max_words=400,
        )
        headings = [l for l in document.splitlines() if l.startswith("## ")]
        assert len(headings) == 2
        assert headings[0].startswith("## 9 U.S. Code Section 2")

    def test_one_enormous_provision_cannot_eat_the_whole_budget(self):
        """The budget is shared, so the short provision is not crowded out."""
        document = statutes_to_markdown(
            document_title="Selected Provisions", statutes=self.statutes(),
            collection_url="https://example", note="n", max_words=400,
        )
        assert "Short." in document
        assert len(document.split()) < 700

    def test_marks_a_trimmed_provision_as_an_excerpt(self):
        document = statutes_to_markdown(
            document_title="Selected Provisions", statutes=self.statutes(),
            collection_url="https://example", note="n", max_words=400,
        )
        assert "Excerpt:" in document

    def test_carries_the_legal_disclaimer_and_a_source_line(self):
        document = statutes_to_markdown(
            document_title="Selected Provisions", statutes=self.statutes(),
            collection_url="https://example", note="n",
        )
        assert "> Source: https://example" in document
        assert "not legal advice" in document.lower()


class TestCleanContractText:
    def test_rejoins_a_sentence_broken_by_a_page_break(self):
        """Blank lines are not paragraph breaks in a print-formatted filing."""
        paragraphs = clean_contract_text(CONTRACT)
        joined = " ".join(paragraphs)
        assert "terminate this Agreement upon sixty (60) days written notice" in joined

    def test_drops_page_furniture(self):
        assert not any("Page -3-" in p for p in clean_contract_text(CONTRACT))

    def test_a_clause_label_always_starts_a_new_paragraph(self):
        paragraphs = clean_contract_text(CONTRACT)
        assert any(p.startswith("1.  DEFINITIONS.") or p.startswith("1. DEFINITIONS.")
                   for p in paragraphs)


class TestExtractClauses:
    def test_finds_numbered_and_all_caps_clauses(self):
        names = [c.name for c in extract_clauses(clean_contract_text(CONTRACT))]
        assert "Definitions" in names
        assert "Termination" in names
        assert "Governing Law" in names

    def test_clause_bodies_do_not_bleed_into_each_other(self):
        """The whole point of section awareness, on contract text."""
        clauses = {c.name: c.body for c in extract_clauses(clean_contract_text(CONTRACT))}
        assert "Delaware" not in clauses["Termination"]
        assert "sixty (60) days" not in clauses["Governing Law"]

    def test_text_before_the_first_clause_is_dropped(self):
        bodies = " ".join(c.body for c in extract_clauses(clean_contract_text(CONTRACT)))
        assert "DISTRIBUTOR AGREEMENT" not in bodies

    def test_unlabelled_numbered_prose_is_not_a_clause(self):
        names = [c.name for c in extract_clauses(clean_contract_text(CONTRACT))]
        assert not any(n.startswith("The Parties") for n in names)


class TestClausesToMarkdown:
    def test_emits_headings_the_chunker_can_split_on(self):
        clauses = [
            Clause("4", "Termination", "Either party may terminate. " * 5),
            Clause("12", "Governing Law", "Delaware law governs. " * 5),
        ]
        document = clauses_to_markdown(
            document_title="Distributor Agreement (Sample Clauses)",
            source_name="ACME-EX-10-DISTRIBUTOR AGREEMENT",
            clauses=clauses, source_url="https://example",
        )
        headings = [l for l in document.splitlines() if l.startswith("## ")]
        assert headings == ["## 4. Termination", "## 12. Governing Law"]
        assert "not legal advice" in document.lower()

    def test_one_mis_parsed_giant_clause_cannot_eat_the_budget(self):
        clauses = [
            Clause("1", "Definitions", "Term. " * 10),
            Clause("2", "Obligations", "Duty. " * 5000),
        ]
        document = clauses_to_markdown(
            document_title="T", source_name="S", clauses=clauses,
            source_url="u", max_words=400,
        )
        assert "## 1. Definitions" in document
        assert len(document.split()) < 700
