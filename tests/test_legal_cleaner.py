"""Tests for turning a raw judicial opinion into sectioned markdown.

The fixture below is a miniature of the real thing: byline split across two
lines, one paragraph per line, roman-numeral part markers, a curtain-raiser
paragraph carrying both the issue and the holding, a disposition, and footnote
apparatus after it. Every one of those shapes caused a real bug during the
build, so each has a test.
"""

from __future__ import annotations

from src.legal_cleaner import (
    ROLE_HEADINGS,
    _allocate,
    build_sections,
    normalize_text,
    to_markdown_document,
    trim_to_budget,
)

OPINION = "\n".join([
    "Justice Breyer",
    "delivered the opinion of the Court.",
    "This case concerns an arbitration clause. We must decide whether a court or "
    "an arbitrator applies the rule. We conclude that the matter is for the arbitrator.",
    "I",
    "Petitioner filed suit in Federal District Court after respondent refused to "
    "arbitrate. The District Court dismissed the action. The Court of Appeals reversed.",
    "The parties agree that the clause is broad.",
    "II",
    "This Court has long held that arbitration is a matter of contract. A gateway "
    "question of arbitrability is presumptively for a court.",
    "Applying that precedent, the time limit rule is for the arbitrator.",
    "III",
    "For these reasons, the judgment of the Tenth Circuit is reversed.",
    "It is so ordered.",
    "This footnote discusses a statute that is not part of the opinion.",
    "Justice Thomas, concurring in the judgment, would reach the same result.",
])


def sections_by_role(text: str) -> dict[str, str]:
    return {s.role: s.text for s in build_sections(text)}


class TestNormalizeText:
    def test_straightens_quotes_so_bm25_tokenizes_them_the_same(self):
        out = normalize_text("the “goods” and the ‘sale’")
        assert '"goods"' in out
        assert "'sale'" in out

    def test_expands_the_section_sign(self):
        assert "Section 10304" in normalize_text("§ 10304")

    def test_removes_star_pagination(self):
        assert "*136" not in normalize_text("as held at *136 of the report")

    def test_collapses_reporter_ellipses(self):
        assert "..." in normalize_text("all controversies . . . arising from")


class TestBuildSections:
    def test_produces_the_five_canonical_roles_in_order(self):
        roles = [s.role for s in build_sections(OPINION)]
        assert roles == ["issue", "holding", "facts", "analysis", "disposition"]

    def test_headings_come_from_the_canonical_vocabulary(self):
        for section in build_sections(OPINION):
            assert section.heading.split(" (")[0] == ROLE_HEADINGS[section.role]

    def test_splits_the_curtain_raiser_between_issue_and_holding(self):
        found = sections_by_role(OPINION)
        assert "We must decide whether" in found["issue"]
        assert "We conclude that" in found["holding"]
        # The split is a cut, not a copy.
        assert "We conclude that" not in found["issue"]

    def test_the_byline_is_dropped(self):
        assert "delivered the opinion of the Court" not in "".join(
            s.text for s in build_sections(OPINION)
        )

    def test_wrapped_lines_are_rejoined(self):
        """A line not ending at a sentence boundary continues the one before it."""
        text = "The judgment is\nReversed.\nIt is so ordered."
        found = sections_by_role(text)
        assert "The judgment is Reversed." in found["disposition"]

    def test_footnotes_after_the_end_marker_are_discarded(self):
        """Everything after "It is so ordered." is apparatus, not opinion."""
        joined = "".join(s.text for s in build_sections(OPINION))
        assert "This footnote discusses" not in joined
        assert "concurring in the judgment" not in joined

    def test_disposition_is_not_confused_with_what_the_court_below_did(self):
        """"The Court of Appeals reversed" in the facts is not a disposition."""
        found = sections_by_role(OPINION)
        assert "The Court of Appeals reversed" in found["facts"]
        assert "Tenth Circuit" in found["disposition"]

    def test_no_paragraph_is_lost_or_duplicated(self):
        joined = " ".join(s.text for s in build_sections(OPINION))
        assert joined.count("arbitration is a matter of contract") == 1
        assert "The parties agree that the clause is broad." in joined

    def test_an_opinion_with_no_part_markers_still_sections(self):
        text = (
            "The question presented is whether the statute applies.\n"
            "Petitioner filed suit in the District Court seeking damages.\n"
            "The statute is best read to apply here.\n"
            "We affirm the judgment below."
        )
        roles = [s.role for s in build_sections(text)]
        assert roles[0] == "issue"
        assert "disposition" in roles

    def test_empty_input_produces_no_sections(self):
        assert build_sections("") == []
        assert build_sections("   \n\n  ") == []


class TestAllocate:
    def test_gives_everyone_what_they_want_when_the_budget_allows(self):
        assert _allocate([10, 20, 30], 100) == [10, 20, 30]

    def test_returns_surplus_from_short_sections_to_long_ones(self):
        """The property the naive first-come rule lacked."""
        allocation = _allocate([10, 500], 200)
        assert allocation[0] == 10
        assert allocation[1] == 190

    def test_never_allocates_more_than_the_budget(self):
        assert sum(_allocate([100, 100, 100], 90)) <= 90

    def test_handles_a_budget_smaller_than_the_number_of_claimants(self):
        assert sum(_allocate([5, 5, 5, 5], 2)) == 2


class TestTrimToBudget:
    def test_every_section_survives_the_cut(self):
        """The regression that produced 20 documents with 2 Analysis sections."""
        sections = build_sections(OPINION)
        trimmed, _ = trim_to_budget(sections, max_words=40)
        assert [s.role for s in trimmed] == [s.role for s in sections]

    def test_the_disposition_is_kept_whole(self):
        sections = build_sections(OPINION)
        original = next(s for s in sections if s.role == "disposition").text
        trimmed, _ = trim_to_budget(sections, max_words=10)
        assert next(s for s in trimmed if s.role == "disposition").text == original

    def test_a_generous_budget_changes_nothing(self):
        sections = build_sections(OPINION)
        trimmed, truncated = trim_to_budget(sections, max_words=100_000)
        assert not truncated
        assert [s.text for s in trimmed] == [s.text for s in sections]

    def test_reports_that_it_truncated(self):
        _, truncated = trim_to_budget(build_sections(OPINION), max_words=30)
        assert truncated


class TestToMarkdownDocument:
    def build(self, **overrides):
        kwargs = dict(
            title="Howsam v. Dean Witter Reynolds, Inc.",
            court="Supreme Court of the United States",
            decision_date="2002-12-10",
            citation="537 U.S. 79",
            docket_number="No. 01-800",
            opinion_text=OPINION,
            source_url="https://www.courtlistener.com/opinion/1/howsam/",
            text_provenance="Text from the Caselaw Access Project.",
            selected_by="CourtListener search API",
            topic="contract formation and arbitration",
            max_words=1300,
        )
        kwargs.update(overrides)
        return to_markdown_document(**kwargs)

    def test_has_an_h1_and_a_source_line_ingestion_can_read(self):
        document = self.build()
        assert document.startswith("# Howsam v. Dean Witter Reynolds, Inc.")
        assert "> Source: https://www.courtlistener.com/opinion/1/howsam/" in document

    def test_carries_the_legal_disclaimer(self):
        assert "not legal advice" in self.build().lower()

    def test_emits_markdown_headings_the_chunker_can_split_on(self):
        headings = [
            line for line in self.build().splitlines() if line.startswith("## ")
        ]
        assert headings == [
            "## Issue Presented",
            "## Holding",
            "## Facts and Procedural History",
            "## Analysis",
            "## Disposition",
        ]

    def test_records_the_text_provenance(self):
        assert "Caselaw Access Project" in self.build()
        assert "CourtListener search API" in self.build()
