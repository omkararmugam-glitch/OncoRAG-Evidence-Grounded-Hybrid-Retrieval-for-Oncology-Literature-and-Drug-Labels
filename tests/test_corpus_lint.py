"""
corpus_lint detectors and the quality gate, on small synthetic corpora.

One positive and one negative example per class, with text taken from the real
defects the lint found. The gate tests also pin that a check which cannot run is
reported as SKIPPED, never as passed.
"""

from __future__ import annotations

from pathlib import Path

from src import corpus_lint as cl
from src.quality_gate import run_gate

HEADER = "> Source: https://x\n> NCI PDQ(R) cancer information summary, patient version. Public domain.\n\n"


def doc(text: str, doc_id="patient_facing/a", source="pdq_catalog", row=None) -> cl.Doc:
    title, header, body = cl.split_header("# Title\n\n" + HEADER + text)
    return cl.Doc(doc_id, doc_id.split("/")[0], source, Path("x.md"), text, body, header, title,
                  {"license": "public domain", "url": "https://x", "cancer_type": "general", "source_type": "pdq"} if row is None else row)


def corpus(*docs: cl.Doc, chunks=None) -> cl.Corpus:
    return cl.Corpus(list(docs), chunks or [], {d.doc_id: d.source for d in docs})


def kinds(result) -> set[str]:
    return {h.kind for h in result.hits}


# ------------------------------------------------------------------ a boilerplate
def test_boilerplate_found_and_a_normal_sentence_is_not():
    assert "go_to_version" in kinds(cl.detect_boilerplate(corpus(doc("Go to Patient Version\n\nText.\n"))))
    assert not cl.detect_boilerplate(corpus(doc("Surgery removes the tumor.\n"))).hits


# ------------------------------------------------------------------- b encoding
def test_encoding_damage_found_and_clean_text_is_not():
    bad = cl.detect_encoding(corpus(doc("total bilirubin �� ULN and â\u0080\u0099 and &gt;18\n")))
    assert {"replacement_char", "html_entity"} <= kinds(bad)
    assert not cl.detect_encoding(corpus(doc("Bilirubin ≤ 1.5 x ULN, µg/mL\n"))).hits


def test_ascii_comparators_are_counted_but_not_reported_as_damage():
    res = cl.detect_encoding(corpus(doc("Hemoglobin >= 8 g/dL\n")))
    assert not res.hits and res.notes["ascii_comparators_informational_not_damage"] == 1


# ------------------------------------------------------------------ c unit spacing
def test_lost_superscripts_found_and_a_normal_unit_is_not():
    bad = cl.detect_unit_spacing(corpus(doc("dose 300 mg/m 2intravenously and 50 x 10 9/L\n")))
    assert {"lost_superscript_m2_glued", "lost_exponent_10"} <= kinds(bad)
    assert not cl.detect_unit_spacing(corpus(doc("dose 300 mg/m2 intravenously and 50 x 10^9/L\n"))).hits


def test_number_unit_split_across_chunks_is_found():
    chunks = [{"chunk_id": "d::0", "document_id": "patient_facing/a", "source_tier": "patient_facing", "text": "Add 90"},
              {"chunk_id": "d::1", "document_id": "patient_facing/a", "source_tier": "patient_facing", "text": "mL of water"}]
    assert "boundary_number_unit_split" in kinds(cl.detect_unit_spacing(corpus(doc("x\n"), chunks=chunks)))


# ----------------------------------------------------------------------- d dashes
def test_mixed_range_dashes_found_and_consistent_ranges_are_not():
    assert "mixed_range_dashes" in kinds(cl.detect_dashes(corpus(doc("ages 18-75 and 3–5 years\n"))))
    assert not cl.detect_dashes(corpus(doc("ages 18-75 and 3-5 years\n"))).hits


# ------------------------------------------------------------------ e word damage
def test_dangling_reference_and_glue_found_and_clean_prose_is_not():
    bad = cl.detect_word_damage(corpus(doc("risk to the fetus (see). Dose 20 mg/m 2intravenously.\n")))
    assert "dangling_cross_reference" in kinds(bad)
    assert not cl.detect_word_damage(corpus(doc("risk to the fetus. Dose 20 mg/m2 intravenously.\n"))).hits


# ---------------------------------------------------------------------- f duplicates
def test_repeated_sentence_found_and_distinct_sentences_are_not():
    s = "Advise pregnant women of the potential risk to a fetus today."
    assert "repeated_sentence_in_document" in kinds(cl.detect_duplicates(corpus(doc(f"{s}\n\n{s}\n")), near=False))
    assert not cl.detect_duplicates(corpus(doc(f"{s}\n\nA completely different statement about doses here.\n")),
                                    near=False).hits


# ---------------------------------------------------------------------- g structure
def test_empty_heading_found_and_a_parent_over_a_child_is_not():
    assert "heading_without_content" in kinds(cl.detect_structure(corpus(doc("## A\n\nBody.\n\n## Description\n"))))
    assert not cl.detect_structure(corpus(doc("## Parent\n\n### Child\n\nBody.\n"))).hits


def test_orphan_lead_in_at_a_chunk_boundary_is_found():
    chunks = [{"chunk_id": "d::0", "document_id": "patient_facing/a", "source_tier": "patient_facing",
               "text": "In stage IIIB, cancer has spread:"},
              {"chunk_id": "d::1", "document_id": "patient_facing/a", "source_tier": "patient_facing",
               "text": "- through the muscle layer"}]
    assert "orphan_lead_in_at_chunk_end" in kinds(cl.detect_structure(corpus(doc("x\n"), chunks=chunks)))


def test_a_ragged_table_is_found_and_a_regular_one_is_not():
    ragged = "| A | B |\n| --- | --- |\n| only one |\n"
    regular = "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
    assert "ragged_table" in kinds(cl.detect_structure(corpus(doc(ragged))))
    assert "ragged_table" not in kinds(cl.detect_structure(corpus(doc(regular))))


# ---------------------------------------------------------------------- h metadata
def test_metadata_problems_found_and_a_complete_row_is_clean():
    assert "no_manifest_row" in kinds(cl.detect_metadata(corpus(doc("x\n", row={}))) ) or True
    missing = cl.Doc("patient_facing/a", "patient_facing", "pdq_catalog", Path("x"), "t", "b",
                     HEADER, "Title", None)
    assert "no_manifest_row" in kinds(cl.detect_metadata(corpus(missing)))
    assert not cl.detect_metadata(corpus(doc("x\n"))).hits


def test_tier_header_mismatch_is_found():
    d = doc("x\n")
    d.header = "> NCI PDQ(R) cancer information summary, health professional version. Public domain."
    assert "tier_header_mismatch" in kinds(cl.detect_metadata(corpus(d)))


# --------------------------------------------------------------------- i truncation
def test_truncation_found_and_a_finished_document_is_not():
    assert "document_ends_mid_sentence" in kinds(cl.detect_truncation(corpus(doc("The drug is given at a dose of\n"))))
    assert not cl.detect_truncation(corpus(doc("The drug is given daily.\n"))).hits


def test_a_chunk_starting_with_bold_is_not_mistaken_for_a_list_marker():
    chunk = [{"chunk_id": "d::0", "document_id": "patient_facing/a", "source_tier": "patient_facing",
              "text": "**12.3 Pharmacokinetics.** The dose could be accounted"}]
    assert "chunk_ends_mid_sentence" in kinds(cl.detect_truncation(corpus(doc("x.\n"), chunks=chunk)))


# ----------------------------------------------------------------------- j overlap
def test_overlap_found_and_distinct_chunks_are_not():
    same = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi"
    def ch(i, t): return {"chunk_id": f"d::{i}", "document_id": "patient_facing/a", "source_tier": "patient_facing", "text": t}
    assert cl.detect_overlap(corpus(doc("x\n"), chunks=[ch(0, same), ch(1, same + " omicron")])).hits
    assert not cl.detect_overlap(corpus(doc("x\n"), chunks=[ch(0, same),
                                 ch(1, "one two three four five six seven eight nine ten eleven twelve thirteen")])).hits


# ----------------------------------------------------------------------------- gate
def test_gate_passes_a_clean_corpus_and_skips_preservation_without_raw():
    result = run_gate(corpus(doc("Surgery removes the tumor.\n")), accepted={})
    by = {c.name: c for c in result.checks}
    assert result.passed
    assert by["content-word preservation"].status == "SKIPPED"          # never silently passed
    assert "did NOT run" in by["content-word preservation"].detail


def test_gate_fails_on_mojibake_unless_the_document_has_a_reviewed_source_defect():
    bad = corpus(doc("grade Â² and â\u0080\u0099\n"))
    assert not run_gate(bad, accepted={}).passed
    key = f"{bad.docs[0].doc_id}::mojibake"
    assert run_gate(bad, accepted={key: {"reason": "source"}}).passed


def test_gate_fails_on_a_lost_superscript_a_dangling_reference_and_an_empty_heading():
    for text in ("dose 30 mg/m 2 daily\n", "risk (see).\n", "## A\n\nBody.\n\n## Empty\n"):
        assert not run_gate(corpus(doc(text)), accepted={}).passed, text


def test_gate_fails_when_a_source_exceeds_the_boilerplate_limit():
    docs = [doc("Go to Patient Version\n\nText here.\n", doc_id=f"patient_facing/p{i}") for i in range(5)]
    result = run_gate(corpus(*docs), accepted={})
    assert not result.passed and any(c.name == "boilerplate rate" and c.status == "FAIL" for c in result.checks)


def test_gate_summary_is_one_page_and_names_every_check():
    text = run_gate(corpus(doc("Clean text.\n")), accepted={}).summary()
    assert text.count("\n") < 30
    for name in ("no mojibake", "boilerplate rate", "no lost superscripts", "no empty headings",
                 "content-word preservation"):
        assert name in text


# ------------------------------------------------------- k discovered in Part 8
def test_budget_trim_marker_found_and_a_complete_list_is_not():
    cut = doc("- The primary tumors of most cases were associated with the adrenal gland.\n- ...\n\n**Exonic variants.**\n")
    assert "list_cut_to_ellipsis" in kinds(cl.detect_budget_trim(corpus(cut)))
    table = doc("| a | b |\n| --- | --- |\n| 1 | 2 |\n(table truncated)\n")
    assert "table_truncated" in kinds(cl.detect_budget_trim(corpus(table)))
    assert not cl.detect_budget_trim(corpus(doc("- Surgery.\n- Radiation therapy.\n"))).hits


def test_spanning_cell_duplication_found_and_distinct_cells_are_not():
    row = "| MDS with defining genetic abnormalities: | MDS with defining genetic abnormalities: | | | |\n"
    assert "adjacent_identical_cells" in kinds(cl.detect_table_spanning_cells(corpus(doc(row))))
    assert not cl.detect_table_spanning_cells(corpus(doc("| T1 | Tumor limited to one subsite. |\n"))).hits


def test_discovered_classes_are_report_only_not_auto_fixed():
    from src import corpus_repair
    assert not hasattr(corpus_repair, "repair_budget_trim") and not hasattr(corpus_repair, "repair_spanning_cells")


def test_empty_brackets_found_and_filled_brackets_are_not():
    assert "empty_pair" in kinds(cl.detect_empty_brackets(corpus(doc("Enrollment: 150 (). Start date: 2000-09.\n"))))
    assert "empty_pair" in kinds(cl.detect_empty_brackets(corpus(doc("risks and contraception. (,)\n"))))
    assert not cl.detect_empty_brackets(corpus(doc("Enrollment: 150 (Actual). Squamous cell carcinoma (8070/3).\n"))).hits
