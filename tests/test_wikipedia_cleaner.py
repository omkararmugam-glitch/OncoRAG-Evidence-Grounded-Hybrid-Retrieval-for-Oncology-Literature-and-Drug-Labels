"""Tests for the wikitext cleaner.

The nesting cases matter most: templates and links nest, and a regex-based
cleaner passes the simple cases while silently leaving fragments behind on the
nested ones. Those fragments end up embedded and indexed as if they were prose.
"""

from __future__ import annotations

from src.wikipedia_cleaner import (
    clean_wikitext,
    collapse_whitespace,
    convert_headings,
    convert_links,
    drop_trailing_sections,
    normalise_lists,
    strip_formatting,
    strip_refs,
    strip_tables,
    strip_templates,
    to_markdown_document,
    truncate_to_words,
)


class TestTemplates:
    def test_removes_a_simple_template(self):
        assert strip_templates("A {{short description|x}} B").strip() == "A  B".strip()

    def test_removes_nested_templates(self):
        """The case a non-greedy regex gets wrong."""
        text = "Start {{Infobox | a = {{nowrap|inner}} | b = c }} End"
        result = strip_templates(text)
        assert "Infobox" not in result
        assert "nowrap" not in result
        assert "}}" not in result and "{{" not in result
        assert "Start" in result and "End" in result

    def test_removes_deeply_nested_templates(self):
        text = "X {{a|{{b|{{c|deep}}}}}} Y"
        result = strip_templates(text)
        assert result.replace(" ", "") == "XY"

    def test_unterminated_template_does_not_leak_markup(self):
        result = strip_templates("Good text {{broken | never closed")
        assert "{{" not in result
        assert "Good text" in result

    def test_multiline_infobox(self):
        text = "{{Infobox medical\n| name = Vaccine\n| image = x.jpg\n}}\nProse here."
        assert strip_templates(text).strip() == "Prose here."


class TestLinks:
    def test_piped_link_keeps_display_text(self):
        assert convert_links("See [[Smallpox vaccine|the vaccine]] now") == (
            "See the vaccine now"
        )

    def test_plain_link_keeps_title(self):
        assert convert_links("See [[Vaccine]] now") == "See Vaccine now"

    def test_file_links_are_removed_entirely(self):
        text = "Before [[File:Smallpox.jpg|thumb|A caption with [[nested|link]]]] After"
        result = convert_links(text)
        assert "File:" not in result and "thumb" not in result
        assert "Before" in result and "After" in result
        assert "]]" not in result

    def test_category_links_removed(self):
        assert "Category:" not in convert_links("Text [[Category:Medicine]]")

    def test_external_link_keeps_label(self):
        assert convert_links("See [https://who.int the WHO] here") == (
            "See the WHO here"
        )

    def test_bare_external_link_removed(self):
        assert "http" not in convert_links("Text [https://who.int] more")


class TestRefsAndTables:
    def test_removes_paired_ref(self):
        assert strip_refs("Claim.<ref>Author 2020</ref> Next.") == "Claim. Next."

    def test_removes_self_closing_ref(self):
        assert strip_refs('Claim.<ref name="x" /> Next.') == "Claim. Next."

    def test_removes_multiline_ref(self):
        assert "cite" not in strip_refs("A<ref>\n{{cite journal|x}}\n</ref>B")

    def test_removes_table(self):
        text = "Before\n{| class=wikitable\n|-\n! H\n| cell\n|}\nAfter"
        result = strip_tables(text)
        assert "wikitable" not in result and "cell" not in result
        assert "Before" in result and "After" in result

    def test_removes_nested_table(self):
        text = "A\n{| \n| {| \n| inner \n|} \n|}\nB"
        result = strip_tables(text)
        assert "inner" not in result
        assert "A" in result and "B" in result


class TestFormatting:
    def test_strips_bold_and_italic(self):
        assert strip_formatting("A '''bold''' and ''italic'' word") == (
            "A bold and italic word"
        )

    def test_strips_bold_italic_combined(self):
        assert strip_formatting("'''''both'''''") == "both"

    def test_removes_html_comments(self):
        assert strip_formatting("A<!-- hidden -->B") == "AB"

    def test_removes_html_tags_but_keeps_text(self):
        assert strip_formatting("A <small>kept</small> B") == "A kept B"

    def test_removes_gallery_content_entirely(self):
        assert "x.jpg" not in strip_formatting("A<gallery>x.jpg|cap</gallery>B")

    def test_unescapes_entities(self):
        assert strip_formatting("a&nbsp;b &amp; c") == "a b & c"


class TestHeadingsAndSections:
    def test_converts_heading_levels(self):
        result = convert_headings("== Top ==\n=== Sub ===")
        assert "## Top" in result
        assert "### Sub" in result

    def test_drops_references_section_and_everything_after(self):
        text = "## Body\n\nProse.\n\n## References\n\n1. Ref\n\n## External links\n\nx"
        result = drop_trailing_sections(text)
        assert "Prose." in result
        assert "References" not in result and "External links" not in result

    def test_section_drop_is_case_insensitive(self):
        assert "citation" not in drop_trailing_sections(
            "## Body\n\nKeep.\n\n## FURTHER READING\n\ncitation"
        ).lower()

    def test_lists_are_converted_before_headings_can_be_damaged(self):
        """Regression guard for a real bug.

        Wiki numbered lists and markdown headings both start a line with '#'.
        Running list conversion AFTER heading conversion rewrites '## Heading'
        as '1. Heading', destroying every heading. Section dropping and
        section-boundary truncation then fail silently, producing a full-length
        article with its References section still attached and no error.
        """
        wikitext = "== Effectiveness ==\n# first item\n# second item\n"
        cleaned = clean_wikitext(wikitext)
        assert "## Effectiveness" in cleaned
        assert "1. first item" in cleaned

    def test_wiki_bullets_become_markdown_bullets(self):
        assert "- item" in normalise_lists("* item")


class TestTruncation:
    def test_short_text_is_untouched(self):
        text = "one two three"
        assert truncate_to_words(text, 100) == (text, False)

    def test_long_text_is_truncated_and_flagged(self):
        text = "# T\n\n" + "word " * 50 + "\n\n## A\n\n" + "word " * 50
        result, truncated = truncate_to_words(text, 60)
        assert truncated is True
        assert len(result.split()) < len(text.split())

    def test_truncation_cuts_at_a_section_boundary(self):
        text = "lead words here\n\n## Keep\n\n" + "a " * 20 + "\n\n## Drop\n\n" + "b " * 400
        result, _ = truncate_to_words(text, 60)
        assert "## Keep" in result
        assert "## Drop" not in result

    def test_first_section_is_always_kept_even_if_oversized(self):
        text = "## Only\n\n" + "word " * 500
        result, truncated = truncate_to_words(text, 10)
        assert result.strip()
        assert truncated is True


class TestFullPipeline:
    RAW = """{{Short description|A preparation}}
{{Infobox medical
| name = Vaccine
| image = [[File:Smallpox.jpg|thumb|A [[vial]]]]
}}

A '''vaccine''' is a [[biology|biological]] preparation.<ref name="who">WHO 2023</ref>

== Effectiveness ==

There is [[scientific consensus]] that vaccines work.<ref>{{cite journal|title=X}}</ref>

* first point
* second point

{| class="wikitable"
! Header
| Cell
|}

== References ==

{{reflist}}

== External links ==

* [https://who.int WHO]
"""

    def test_produces_clean_prose(self):
        result = clean_wikitext(self.RAW)
        for artefact in ("{{", "}}", "[[", "]]", "<ref", "File:", "wikitable",
                         "'''", "Infobox", "reflist"):
            assert artefact not in result, f"{artefact!r} survived cleaning"

    def test_keeps_the_actual_content(self):
        result = clean_wikitext(self.RAW)
        assert "vaccine is a biological preparation" in result
        assert "scientific consensus" in result
        assert "## Effectiveness" in result

    def test_drops_reference_and_external_sections(self):
        result = clean_wikitext(self.RAW)
        assert "References" not in result
        assert "External links" not in result
        assert "who.int" not in result

    def test_converts_bullets(self):
        assert "- first point" in clean_wikitext(self.RAW)

    def test_document_header_carries_provenance(self):
        document = to_markdown_document(
            title="Vaccine",
            url="https://en.wikipedia.org/wiki/Vaccine",
            wikitext=self.RAW,
            max_words=1000,
            revision_id=12345,
        )
        assert document.startswith("# Vaccine")
        assert "> Source: https://en.wikipedia.org/wiki/Vaccine" in document
        assert "CC BY-SA" in document
        assert "revision id: 12345" in document

    def test_empty_input_does_not_crash(self):
        assert clean_wikitext("") == ""
        assert collapse_whitespace("") == ""


class TestOffTopicSentences:
    """Topic scoping below the document level (oncology corpus)."""

    def test_matching_sentences_are_removed_and_reported(self):
        from src.wikipedia_cleaner import drop_sentences
        text = ("Radiation therapy treats cancers of the breast and prostate. "
                "Radiation therapy has several applications in non-malignant conditions, such as keloids. "
                "Brachytherapy places a source near the tumor.")
        out, removed = drop_sentences(text, (r"non-?malignant conditions?",))
        assert "keloids" not in out
        assert "breast and prostate" in out and "Brachytherapy" in out
        assert removed == ["Radiation therapy has several applications in non-malignant conditions, such as keloids."]

    def test_headings_and_list_items_are_never_touched(self):
        from src.wikipedia_cleaner import drop_sentences
        text = "## Autoimmune uses\n\n- autoimmune item\n\nPlain autoimmune sentence."
        out, removed = drop_sentences(text, (r"autoimmun",))
        assert "## Autoimmune uses" in out and "- autoimmune item" in out
        assert removed == ["Plain autoimmune sentence."]

    def test_no_patterns_changes_nothing(self):
        from src.wikipedia_cleaner import drop_sentences
        assert drop_sentences("Any text. More.", ()) == ("Any text. More.", [])
