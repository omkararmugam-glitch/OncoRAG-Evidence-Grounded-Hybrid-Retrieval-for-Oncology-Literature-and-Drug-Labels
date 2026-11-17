"""
Depth control (Explain more): selection, scope, verbatim passages, summary
verification, caching, budget, and copy.

THE PROPERTIES THAT MATTER, in the order the brief states them:

  * a passage is shown exactly as stored (so every number, unit, drug name,
    gene symbol and stage in it is preserved by construction);
  * a section about one value of a factor never gets a different value as
    support;
  * a topic with nothing above the gate says so and generates no prose;
  * an LLM failure or a 429 falls back to the passages alone;
  * a summary that fails the verifier twice is not shown, and is never edited;
  * the cache key moves with every input that can change an expansion.

The real-index checks (30 expansions, number/entity preservation) are marked
`integration` and are run by scripts/explain_report.py as well.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import explain as core  # noqa: E402
from src.answer_verifier import TIER_FOLDER_NAMES, drugs_in, quantities, stages_in, symbols  # noqa: E402
from src.llm_provider import LLMResponse  # noqa: E402


# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------
@dataclass
class Chunk:
    chunk_id: str
    text: str
    source_tier: str = "clinical_reference"
    title: str = "A Document"
    section: str = "A Section"
    document_id: str = "clinical_reference/a_document"
    source_url: str = "https://example.org/doc"

    def for_indexing(self) -> str:
        return f"{self.title}. {self.section}. {self.text}"


@dataclass
class Item:
    chunk: Chunk
    rerank_score: float | None = 5.0


def body(label: str, n: int = 16) -> str:
    """A passage with enough content words to survive the 12-word filter, unique to `label`."""
    return f"{label} " + " ".join(f"{label}term{j}" for j in range(n)) + "."


def item(chunk_id: str, text: str | None = None, tier: str = "clinical_reference", score: float | None = 5.0,
         title: str = "A Document", section: str = "A Section") -> Item:
    return Item(Chunk(chunk_id, text if text is not None else body(chunk_id), source_tier=tier,
                      document_id=f"{tier}/{chunk_id}", title=title, section=section), score)


def lookup(_document_id: str) -> dict:
    return {"url": "https://example.org/doc", "license": "Public domain"}


def select(items, *, depth="medium", question="", section="Treatment is described [1].", exclude=(), **extra):
    return core.select_passages(
        items, depth=depth, question=question, section_text=section,
        exclude_chunk_ids=set(exclude), lookup=lookup, pool_floor=-3.0, **extra,
    )


HEADER = (
    "> Source: https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=abc\n"
    "> FDA Structured Product Labeling (SPL) from DailyMed. Public domain.\n"
    "> Active moiety: TRASTUZUMAB\n> Labeler: Biocon Biologics Inc.\n"
    "> Label effective date: 2026-06-26 (SPL version 15)\n"
    "> Curated excerpt: clinical label sections only.\n"
    "> This is what a drug label states. It is not a recommendation and not medical advice.\n"
    "> Trimmed to ~4000 words."
)


class Provider:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def generate(self, system_prompt, user_prompt):
        self.calls += 1
        reply = self.replies.pop(0) if self.replies else self.replies_last
        if isinstance(reply, Exception):
            raise reply
        return reply

    replies_last = LLMResponse(text="", provider="fake", model="fake", ok=False, error="none")


def ok(text: str) -> LLMResponse:
    return LLMResponse(text=text, provider="fake", model="fake", ok=True)


def failed(error: str = "429 quota exceeded") -> LLMResponse:
    return LLMResponse(text="", provider="fake", model="fake", ok=False, error=error)


PASSAGE = (
    "Palbociclib is given at 125 mg orally once daily for 21 consecutive days "
    "followed by 7 days off treatment in patients with HER2-positive stage II "
    "breast cancer, according to the label."
)
GOOD_SUMMARY = (
    "Palbociclib is given at 125 mg orally once daily for 21 consecutive days "
    "followed by 7 days off treatment in patients with HER2-positive stage II "
    "breast cancer [M1]."
)


# --------------------------------------------------------------------------
# Verbatim passages, number and entity preservation
# --------------------------------------------------------------------------
def test_passages_are_verbatim_and_flagged_when_not():
    items = [item("c1", PASSAGE), item("c2", "Stage III disease treated with 45 mg/m2 of cisplatin in patients whose tumours carry BRAF V600E variants, reported across several cohorts.")]
    outcome = select(items)
    by_id = {i.chunk.chunk_id: i.chunk.text for i in items}
    assert core.assert_passages_verbatim(outcome.passages, by_id) == []
    # The check is a real check: an edited passage is reported.
    outcome.passages[0].text = outcome.passages[0].text.replace("125", "12")
    assert core.assert_passages_verbatim(outcome.passages, by_id) == ["c1"]


def test_numbers_units_drugs_symbols_stages_survive_selection():
    text = (
        "Trastuzumab 8 mg/kg then 6 mg/kg every 3 weeks; HER2 3+ by IHC; "
        "BRCA1 and TP53 variants; stage IIB disease; grade 3 neutropenia in 12.5% (95% CI 8-17)."
    )
    outcome = select([item("c1", text)])
    shown = outcome.passages[0].text
    assert quantities(shown) == quantities(text)
    assert drugs_in(shown) == drugs_in(text)
    assert symbols(shown) == symbols(text)
    assert stages_in(shown) == stages_in(text)
    assert shown == text


# --------------------------------------------------------------------------
# Scope rule
# --------------------------------------------------------------------------
def test_her2_positive_section_never_gets_her2_negative_support():
    question = "Stage II HER2-positive breast cancer: what does the documentation say about treatment?"
    section = "Trastuzumab-based regimens are described for HER2-positive disease [1]."
    items = [
        item("pos", "In HER2-positive breast cancer, trastuzumab is added to chemotherapy for patients with operable disease across several large randomised trials."),
        item("neg", "HER2-negative breast cancer is treated with endocrine therapy or chemotherapy alone, depending on hormone receptor status and risk."),
        item("neutral", "Breast cancer treatment depends on stage and receptor status, with surgery, radiation and systemic therapy discussed for most patients."),
    ]
    outcome = select(items, question=question, section=section)
    shown = {p.chunk_id for p in outcome.passages}
    assert "pos" in shown and "neutral" in shown
    assert "neg" not in shown
    withheld = {w.chunk_id: w.reason for w in outcome.withheld}
    assert "neg" in withheld
    assert "HER2" in withheld["neg"]


def test_withheld_note_is_plainly_worded():
    from service.services import explain as svc

    for banned in ("scope rule", "factor", "verifier", "tier", "chunk"):
        assert banned not in svc.WITHHELD_NOTE.lower()


# --------------------------------------------------------------------------
# No-content topics, exclusion, tier preference
# --------------------------------------------------------------------------
def test_topic_below_the_gate_says_there_is_no_more_detail_and_generates_nothing():
    items = [item(f"c{i}", score=-9.0 - i) for i in range(5)]
    outcome = select(items)
    assert outcome.no_more_detail is True
    assert outcome.message == core.NO_MORE_DETAIL
    assert outcome.passages == []                   # nothing is presented as content
    assert 0 < len(outcome.dropped) <= 3            # the closest are listed, with the reason
    assert all(d.reason_code == "below_gate" and d.text for d in outcome.dropped)
    provider = Provider(ok(GOOD_SUMMARY))
    core.summarise(outcome, provider=provider, topic="x")
    assert provider.calls == 0 and outcome.summary is None


def test_nothing_left_after_exclusion_is_also_no_more_detail():
    items = [item("c1", PASSAGE), item("c2")]
    outcome = select(items, exclude={"c1", "c2"})
    assert outcome.no_more_detail and outcome.message == core.NO_MORE_DETAIL


def test_original_chunks_are_not_repeated():
    outcome = select([item("c1"), item("c2")], exclude={"c1"})
    assert [p.chunk_id for p in outcome.passages] == ["c2"]


def test_medium_prefers_plain_tiers_and_large_prefers_clinical_tiers():
    items = [
        item("clin", tier="clinical_reference"),
        item("trial", tier="clinical_trials"),
        item("pat", tier="patient_facing"),
        item("wiki", tier="wikipedia_general"),
        item("res", tier="research_literature"),
    ]
    medium = [p.chunk_id for p in select(items, depth="medium").passages]
    large = [p.chunk_id for p in select(items, depth="large").passages]
    assert set(medium[:2]) == {"pat", "wiki"}
    assert set(large[:3]) == {"clin", "trial", "res"}
    assert set(large) == {"clin", "trial", "pat", "wiki", "res"}


def test_medium_uses_other_tiers_only_to_reach_three_content_passages():
    plain = [item("pat", tier="patient_facing"), item("wiki", tier="wikipedia_general")]
    other = [item(f"o{i}", tier="clinical_reference") for i in range(4)]
    shown = [p.chunk_id for p in select(plain + other, depth="medium").passages]
    assert shown[:2] == ["pat", "wiki"] and len(shown) == core.MEDIUM_MIN_CONTENT_PASSAGES
    enough = [item(f"p{i}", tier="patient_facing") for i in range(3)]
    assert all(p.tier_key == "patient_facing" for p in select(enough + other, depth="medium").passages)


def test_large_has_a_larger_budget_than_medium():
    items = [item(f"c{i}", " ".join(f"w{i}x{j}" for j in range(200))) for i in range(14)]
    medium, large = select(items, depth="medium").passages, select(items, depth="large").passages
    assert len(medium) < len(large) <= 8        # Large shows up to eight passages


def test_tier_labels_shown_to_readers_never_use_folder_names():
    for tier in TIER_FOLDER_NAMES:
        assert tier not in core.display_tier(tier)
    outcome = select([item("c1", tier="patient_facing")])
    assert outcome.passages[0].tier == "patient-facing summary"


# --------------------------------------------------------------------------
# Summary: verifier, regeneration, failure fallbacks
# --------------------------------------------------------------------------
def outcome_with_passage():
    return select([item("c1", PASSAGE, tier="patient_facing")], question="palbociclib dosing")


def test_a_summary_that_passes_is_shown_unchanged():
    outcome = outcome_with_passage()
    provider = Provider(ok(GOOD_SUMMARY))
    core.summarise(outcome, provider=provider, topic="palbociclib", question="palbociclib dosing")
    assert outcome.summary == GOOD_SUMMARY            # byte for byte
    assert outcome.verifier_outcome == "passed" and outcome.llm_calls == 1


def test_changed_number_fails_then_regenerates_once_then_passes():
    outcome = outcome_with_passage()
    bad = GOOD_SUMMARY.replace("125 mg", "150 mg")
    provider = Provider(ok(bad), ok(GOOD_SUMMARY))
    core.summarise(outcome, provider=provider, topic="palbociclib", question="palbociclib dosing")
    assert provider.calls == 2
    assert outcome.verifier_outcome == "regenerated" and outcome.summary == GOOD_SUMMARY


def test_two_bad_drafts_show_passages_alone_and_never_edit_a_sentence():
    outcome = outcome_with_passage()
    bad = GOOD_SUMMARY.replace("125 mg", "150 mg")
    provider = Provider(ok(bad), ok(bad))
    core.summarise(outcome, provider=provider, topic="palbociclib", question="palbociclib dosing")
    assert provider.calls == 2                       # once, then once more, never a third
    assert outcome.summary is None
    assert outcome.summary_status == "failed" and outcome.verifier_outcome == "failed"
    assert "numeric" in outcome.failed_checks
    assert outcome.passages and outcome.passages[0].text == PASSAGE


def test_a_dropped_drug_or_wrong_stage_is_caught():
    for mutated in (GOOD_SUMMARY.replace("Palbociclib", "Ribociclib"),
                    GOOD_SUMMARY.replace("stage II", "stage III")):
        outcome = outcome_with_passage()
        core.summarise(outcome, provider=Provider(ok(mutated), ok(mutated)), topic="x",
                       question="palbociclib dosing")
        assert outcome.summary is None, mutated


def test_a_summary_naming_a_tier_folder_is_rejected():
    outcome = outcome_with_passage()
    leaky = GOOD_SUMMARY + " This comes from patient_facing sources [M1]."
    core.summarise(outcome, provider=Provider(ok(leaky), ok(leaky)), topic="x",
                   question="palbociclib dosing")
    assert outcome.summary is None


@pytest.mark.parametrize("reply", [failed("429 quota exceeded"), failed("timeout"), RuntimeError("boom")])
def test_llm_failure_or_429_falls_back_to_passages_only(reply):
    outcome = outcome_with_passage()
    core.summarise(outcome, provider=Provider(reply), topic="x", question="q")
    assert outcome.summary is None
    assert outcome.summary_status == "unavailable"
    assert len(outcome.passages) == 1 and outcome.passages[0].text == PASSAGE


def test_the_model_replying_with_its_refusal_is_not_a_summary():
    outcome = outcome_with_passage()
    core.summarise(outcome, provider=Provider(ok(core.NO_MORE_DETAIL)), topic="x", question="q")
    assert outcome.summary is None and outcome.summary_status == "failed"


# --------------------------------------------------------------------------
# Cache key and budget
# --------------------------------------------------------------------------
BASE = dict(section_text="s", term="", depth="medium", summary=False, model="m",
            prompt_version="p", index_version="i")


def test_cache_key_is_stable_and_moves_with_every_component():
    key = core.explain_cache_key(**BASE)
    assert key == core.explain_cache_key(**BASE)
    for field, other in (("section_text", "s2"), ("term", "t"), ("depth", "large"), ("summary", True),
                         ("model", "m2"), ("prompt_version", "p2"), ("index_version", "i2")):
        assert core.explain_cache_key(**{**BASE, field: other}) != key, field


def test_cache_key_cannot_collide_across_field_boundaries():
    a = core.explain_cache_key(**{**BASE, "section_text": "ab", "term": "c"})
    b = core.explain_cache_key(**{**BASE, "section_text": "a", "term": "bc"})
    assert a != b


def test_lru_cache_evicts_oldest():
    cache = core.LRUCache(2)
    cache.set("a", 1); cache.set("b", 2); cache.get("a"); cache.set("c", 3)
    assert cache.get("b") is None and cache.get("a") == 1 and cache.get("c") == 3


def test_session_budget_limits_and_expires():
    now = [0.0]
    budget = core.SessionBudget(2, window_seconds=100, clock=lambda: now[0])
    assert budget.try_spend("s") and budget.try_spend("s")
    assert not budget.try_spend("s") and budget.remaining("s") == 0
    assert budget.try_spend("other")                 # sessions are independent
    now[0] = 101.0
    assert budget.remaining("s") == 2 and budget.try_spend("s")


def test_zero_budget_never_allows_a_summary():
    assert not core.SessionBudget(0).try_spend("s")


# --------------------------------------------------------------------------
# Topic query and reading time
# --------------------------------------------------------------------------
def test_topic_query_is_built_from_evidence_and_never_reuses_the_users_words():
    cited = [{"title": "Hercessi (Trastuzumab-Strf) Injection", "section": "Indications and Usage", "document_id": "d1"},
             {"title": "Hercessi (Trastuzumab-Strf) Injection", "section": "Dosage and Administration", "document_id": "d1"}]
    parts = core.topic_query(
        question="What does the label state for trastuzumab in HER2-positive metastatic breast cancer?",
        section_text="## Clinical Reference\nThe label states a thing here [1]. Another sentence follows [2].", cited=cited)
    assert "Hercessi (Trastuzumab-Strf) Injection" in parts.query
    assert "Indications and Usage" in parts.query and "trastuzumab" in parts.drugs
    assert "HER2-positive" in parts.query and "breast cancer" in parts.query
    for raw in ("What does the label state", "The label states a thing", "Another sentence", "[1]"):
        assert raw not in parts.query
    assert parts.titles == ["Hercessi (Trastuzumab-Strf) Injection"]      # one title, not one per chunk
    assert core.topic_query(term="PD-1").query.startswith("What is PD-1?")


def test_topic_query_skips_tier_headings_and_generic_sections():
    cited = [{"title": "T", "section": "Introduction", "document_id": "d"},
             {"title": "T", "section": "Clinical Reference (PDQ Health Professional Version)", "document_id": "d"}]
    assert core.topic_query(question="q", section_text="", cited=cited).headings == []


def test_reading_time_label_never_invents_a_value():
    assert core.reading_time_seconds("") == 0
    assert core.reading_time_label(0) == "not available"
    assert core.reading_time_label(core.reading_time_seconds("word " * 400)) == "about 2 min"


# --------------------------------------------------------------------------
# Task 44: the quality filter, labels, full sections, coverage, titles, support
# --------------------------------------------------------------------------
def test_header_only_passages_are_dropped_and_kept_whole_with_the_reason():
    header = item("hdr", HEADER, title="Ogivri (Trastuzumab-Dkst) Kit")
    outcome = select([header, item("real", tier="clinical_reference")])
    assert [p.chunk_id for p in outcome.passages] == ["real"]
    dropped = {d.chunk_id: d for d in outcome.dropped}
    assert dropped["hdr"].reason_code == "header_only"
    assert dropped["hdr"].text == HEADER                     # the full original chunk, unedited
    assert "content words" in dropped["hdr"].reason


def test_provenance_phrases_and_quoted_lines_do_not_count_as_content():
    assert core.content_word_count(HEADER) == 0
    mixed = HEADER + "\n\nCardiomyopathy: trastuzumab products can cause left ventricular cardiac dysfunction."
    assert core.content_word_count(mixed) == 9
    text = "Labeler: Acme Pharma\nA real sentence about dosing and monitoring of the patient every week."
    assert core.content_word_count(text) == 12


def test_a_chunk_under_twelve_content_words_is_dropped_and_twelve_is_kept():
    eleven = " ".join(f"alpha{i}" for i in range(11))
    twelve = " ".join(f"beta{i}" for i in range(12))
    outcome = select([item("short", eleven), item("ok", twelve)])
    assert [p.chunk_id for p in outcome.passages] == ["ok"]
    assert [d.chunk_id for d in outcome.dropped] == ["short"]


def test_every_chunk_header_only_gives_the_no_content_message_and_lists_them():
    outcome = select([item("h1", HEADER), item("h2", HEADER + "\n> Extra line.")])
    assert outcome.no_more_detail and outcome.message == core.NO_MORE_DETAIL
    assert outcome.passages == [] and {d.chunk_id for d in outcome.dropped} == {"h1", "h2"}


def test_near_duplicates_are_dropped_against_shown_passages_and_the_answers_chunks():
    base = ("trastuzumab cardiomyopathy left ventricular dysfunction monitoring echocardiogram baseline every three months "
            "during treatment and after completion with discontinuation considered whenever ejection fraction falls below "
            "institutional limits of normal in symptomatic patients")
    near = " ".join(base.split()[:14])      # contained in `base`: low Jaccard, full overlap of the smaller set
    other = body("distinct")
    outcome = select([item("a", base), item("b", near), item("c", other)])
    assert [p.chunk_id for p in outcome.passages] == ["a", "c"]
    assert [(d.chunk_id, d.reason_code) for d in outcome.dropped] == [("b", "duplicate_of_shown")]
    again = select([item("b", near), item("c", other)], answer_chunk_texts={"cited1": base})
    assert [(d.chunk_id, d.reason_code) for d in again.dropped] == [("b", "duplicate_of_answer")]
    assert [p.chunk_id for p in again.passages] == ["c"]


def test_reading_time_counts_content_words_only():
    assert core.reading_time_seconds(HEADER) == 0
    plain = " ".join(f"word{i}" for i in range(200))
    assert core.reading_time_seconds(HEADER + "\n\n" + plain) == core.reading_time_seconds(plain) == 60


def test_source_label_comes_from_metadata_and_never_says_pdq_for_dailymed():
    def meta(kind):
        return lambda _d: {"url": None, "license": None, "source_type": kind}

    def run(kind):
        return core.select_passages([item("x1", tier="clinical_reference")], depth="large", question="", section_text="x",
                                    exclude_chunk_ids=set(), lookup=meta(kind), pool_floor=-3.0)

    fda = run("fda_label")
    assert fda.passages[0].source_label == "FDA drug label" and "PDQ" not in fda.passages[0].source_label
    for kind, label in (("pdq", "NCI PDQ"), ("nci_non_pdq", "NCI non-PDQ page"), ("research_article", "Europe PMC article"),
                        ("clinical_trial_record", "ClinicalTrials.gov record")):
        assert run(kind).passages[0].source_label == label
    # no recorded type: the stated fallback reads the id, and a label_ document is an FDA label
    fallback = core.select_passages([Item(Chunk("c", body("fb"), document_id="clinical_reference/label_foo_abc",
                                                source_tier="clinical_reference"))],
                                    depth="large", question="", section_text="x", exclude_chunk_ids=set(),
                                    lookup=lambda _d: {}, pool_floor=-3.0)
    assert fallback.passages[0].source_label == "FDA drug label"


def test_every_passage_says_why_it_is_shown_from_metadata_not_a_model():
    parts = core.QueryParts(query="q", titles=["Hercessi"], factors=["HER2-positive"], drugs=["trastuzumab"])
    text = "trastuzumab given every three weeks to patients with HER2-positive disease according to the label and the pivotal trials"
    out = select([item("c1", text, section="Dosage")], query_parts=parts)
    assert out.passages[0].why == "Matches trastuzumab, HER2-positive; section: Dosage"
    plain = select([item("c2", section="Warnings")], query_parts=parts)
    assert plain.passages[0].why.startswith("Retrieved for the topic of Hercessi") and "Warnings" in plain.passages[0].why


def test_labels_are_namespaced_and_cannot_collide_with_the_answers_numbers():
    medium = select([item("a"), item("b")], depth="medium").passages
    large = select([item("a"), item("b")], depth="large").passages
    assert [p.label for p in medium] == ["M1", "M2"] and [p.label for p in large] == ["L1", "L2"]
    assert not any(re.fullmatch(r"\d+", p.label) for p in medium + large)


def test_large_shows_the_whole_section_when_it_is_under_600_words_and_the_chunk_otherwise():
    first = Chunk("d::1", " ".join(f"alphaterm{j}" for j in range(100)), document_id="d", section="Dosage",
                  source_tier="clinical_reference")
    second = Chunk("d::2", "alphaterm98 alphaterm99 " + body("beta", 100), document_id="d", section="Dosage",
                   source_tier="clinical_reference")
    hit = Item(first, 5.0)

    def run(depth, chunks, hit_):
        return core.select_passages([hit_], depth=depth, question="", section_text="x", exclude_chunk_ids=set(),
                                    lookup=lookup, pool_floor=-3.0, section_chunks=lambda d, s: chunks)

    passage = run("large", [first, second], hit).passages[0]
    assert passage.whole_section and passage.chunk_ids == ["d::1", "d::2"]
    assert passage.text.count("alphaterm99") == 1                      # the overlapped words are written once
    assert core.assert_passages_verbatim([passage], {"d::1": first.text, "d::2": second.text}) == []
    big = Chunk("d::3", body("gamma", 400), document_id="d", section="Long", source_tier="clinical_reference")
    big2 = Chunk("d::4", body("delta", 400), document_id="d", section="Long", source_tier="clinical_reference")
    long = run("large", [big, big2], Item(big, 5.0)).passages[0]
    assert not long.whole_section and long.text == big.text
    assert not run("medium", [first, second], hit).passages[0].whole_section   # whole sections are Large only


def test_large_prefers_indication_dosage_and_result_sections():
    items = [item("gen", section="Introduction"), item("ind", section="Indications and Usage"),
             item("dose", section="Dosage and Administration")]
    order = [p.chunk_id for p in select(items, depth="large").passages]
    assert set(order[:2]) == {"ind", "dose"}


def test_drug_coverage_marks_shown_in_answer_and_dropped_documents():
    outcome = select([item("shown", tier="clinical_reference"), item("hdr", HEADER)], depth="large")
    docs = [
        {"document_id": "clinical_reference/shown", "title": "Shown label", "source_label": "FDA drug label"},
        {"document_id": "clinical_reference/hdr", "title": "Header label", "source_label": "FDA drug label"},
        {"document_id": "clinical_reference/answered", "title": "Answered label", "source_label": "FDA drug label"},
        {"document_id": "clinical_reference/never", "title": "Never retrieved", "source_label": "FDA drug label"},
    ]
    coverage = core.drug_coverage(["trastuzumab"], documents_for_drug=lambda _d: docs, outcome=outcome,
                                  answer_document_ids={"clinical_reference/answered"})[0]
    by_id = {d.document_id.split("/")[1]: d for d in coverage.documents}
    assert coverage.total == 4
    assert by_id["shown"].shown and not by_id["shown"].dropped_reason
    assert not by_id["hdr"].shown and by_id["hdr"].dropped_reason.startswith("header_only")
    assert by_id["answered"].in_answer and not by_id["answered"].shown
    assert not by_id["never"].shown and not by_id["never"].in_answer and by_id["never"].dropped_reason is None


def test_titles_are_flagged_not_changed():
    assert core.title_issues("Hercessi (Trastuzumab-Strf) Injection, Powder") == []
    assert core.title_issues("Quantity Does Not Matter: Number, Ratio, or Grouping (HRS") == ["unclosed_bracket"]
    assert core.title_issues("Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection") == ["repeats_its_own_name"]
    outcome = select([item("c1", title="Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection")])
    assert outcome.passages[0].title == "Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection"
    assert outcome.passages[0].title_issues == ["repeats_its_own_name"]


def test_support_check_needs_a_span_that_contains_the_claim():
    passage = select([item("c1", PASSAGE, tier="patient_facing")]).passages[0]
    ok_sentence = ("Palbociclib is given at 125 mg orally once daily for 21 consecutive days followed by "
                   "7 days off treatment [M1].")
    assert core.support_for_sentence(ok_sentence, [passage]).supported
    check = core.support_for_sentence(ok_sentence.replace("125 mg", "150 mg"), [passage])
    assert not check.supported and "150" in check.why
    assert not core.support_for_sentence("Palbociclib is given once daily.", [passage]).supported      # cites nothing
    assert not core.support_for_sentence("Palbociclib works in every cancer [M1].", [passage]).supported


def test_a_summary_with_an_unsupported_sentence_is_regenerated_once_then_not_shown():
    outcome = outcome_with_passage()
    padded = GOOD_SUMMARY + " It is a widely used treatment worldwide [M1]."
    provider = Provider(ok(padded), ok(padded))
    core.summarise(outcome, provider=provider, topic="palbociclib", question="palbociclib dosing")
    assert provider.calls == 2 and outcome.summary is None
    assert "unsupported_sentence" in outcome.failed_checks
    again = outcome_with_passage()
    provider = Provider(ok(padded), ok(GOOD_SUMMARY))
    core.summarise(again, provider=provider, topic="palbociclib", question="palbociclib dosing")
    assert again.summary == GOOD_SUMMARY and again.verifier_outcome == "regenerated"
    assert all(c.supported for c in again.support)


def test_summaries_cite_labels_only_and_a_bare_number_is_normalised():
    outcome = outcome_with_passage()
    core.summarise(outcome, provider=Provider(ok(GOOD_SUMMARY.replace("[M1]", "[1]"))), topic="x",
                   question="palbociclib dosing")
    assert outcome.summary == GOOD_SUMMARY and "[1]" not in outcome.summary
    prompt = core.build_summary_prompt("t", outcome.passages)
    assert "[M1]" in prompt and "[1] " not in prompt


# --------------------------------------------------------------------------
# Banned phrasing and tier-name lint over every new backend string
# --------------------------------------------------------------------------
def _build_module():
    name = "build_reference"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "build_reference.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _backend_copy() -> list[str]:
    from service.services import explain as svc

    return [
        core.NO_MORE_DETAIL, core.SUMMARY_UNVERIFIED, svc.WITHHELD_NOTE,
        svc.SUMMARY_BUDGET_MESSAGE, svc.SUMMARY_UNAVAILABLE_MESSAGE,
        core.SUMMARY_SYSTEM_PROMPT,
    ]


def test_backend_copy_has_no_banned_phrasing():
    build = _build_module()
    problems: list[str] = []
    for text in _backend_copy():
        build.check_banned_phrasing(text, "explain", problems)
    assert not problems, "\n".join(problems)


def test_backend_copy_never_names_a_tier_folder():
    for text in _backend_copy()[:-1]:               # the prompt names them only to forbid them
        for folder in TIER_FOLDER_NAMES:
            assert not re.search(rf"\b{folder}\b", text)


def test_glossary_definitions_are_verbatim_in_their_chunks():
    """Every defined term's wording must be a substring of its chunk. Needs the
    index metadata; skipped when the index is not on this machine."""
    import json

    from src.config import CONFIG

    path = CONFIG.metadata_path
    if not Path(path).exists():
        pytest.skip("no index metadata")
    glossary = json.loads((ROOT / "docs" / "reference" / "glossary_clinical.json").read_text(encoding="utf-8"))
    wanted = {t["chunk_id"] for t in glossary["terms"] if t["status"] == "defined"}
    chunks = {c["chunk_id"]: c["text"] for c in json.loads(Path(path).read_text(encoding="utf-8"))["chunks"]
              if c["chunk_id"] in wanted}
    squash = lambda s: re.sub(r"\s+", " ", s)  # noqa: E731
    for term in glossary["terms"]:
        if term["status"] == "defined":
            assert squash(term["definition"]) in squash(chunks[term["chunk_id"]]), term["term"]
        else:
            assert term["definition"] is None and term["chunk_id"] is None


def test_glossary_has_no_definition_without_a_chunk():
    import json

    glossary = json.loads((ROOT / "docs" / "reference" / "glossary_clinical.json").read_text(encoding="utf-8"))
    for term in glossary["terms"]:
        if term["status"] == "defined":
            assert term["chunk_id"] and term["definition"]
        else:
            assert term["status"] == "no_definition_available" and not term["definition"]
    stages = [t for t in glossary["terms"] if t["kind"] == "stage"]
    assert stages and all(t["status"] != "defined" for t in stages)


def test_merging_a_section_keeps_every_line_break_so_provenance_lines_stay_provenance():
    """Regression: merging used to collapse newlines, fusing the `> Source:` lines into one
    long line that the filter then read as provenance, so a whole section counted as empty."""
    body_text = "Intro sentence with enough words to read. " + " ".join(f"word{i}" for i in range(20)) + "\n- item a\n- item b"
    merged = core.merge_section([HEADER, body_text, "item b and more text"])
    assert merged.startswith(HEADER)
    assert "\n- item a\n- item b\n\n" in merged and merged.count("item b") == 2 or "- item b\n\nand more text" in merged
    assert core.content_word_count(merged) >= 25            # the body counts; the header does not
    assert core.content_word_count(HEADER) == 0


def test_a_passage_from_a_different_cancer_type_is_withheld_and_listed():
    """Withheld only when NONE of the document's titles, headings or indications names a cancer
    type the section is about. A document naming no type, or naming the section's type among
    others (a multi-indication label), is kept."""
    named = {"clinical_reference/lk": {"leukemia"}, "clinical_reference/br": {"breast"},
             "clinical_reference/multi": {"ovarian", "breast", "lung"}, "clinical_reference/none": set()}
    items = [item("lk"), item("br"), item("multi"), item("none")]
    out = select(items, section_cancers={"breast"}, document_cancers=lambda d: named.get(d, set()))
    assert {p.chunk_id for p in out.passages} == {"br", "multi", "none"}
    withheld = {w.chunk_id: w.reason for w in out.withheld}
    assert "leukemia" in withheld["lk"] and "breast" in withheld["lk"]
    assert len(select(items, depth="large", section_cancers=set(), document_cancers=lambda d: named.get(d, set())).passages) == 4


def test_a_passage_naming_the_sections_cancer_type_is_never_withheld_for_it():
    text = body("alpha", 14) + " Hodgkin lymphoma is discussed here."
    out = select([item("trial", text)], section_cancers={"lymphoma"}, document_cancers=lambda d: {"leukemia"})
    assert [p.chunk_id for p in out.passages] == ["trial"]


def test_a_whole_section_leaves_out_a_chunk_that_is_only_provenance():
    header = Chunk("d::0", HEADER, document_id="d", section="Introduction", source_tier="clinical_reference")
    intro = Chunk("d::1", body("alpha", 60), document_id="d", section="Introduction", source_tier="clinical_reference")
    more = Chunk("d::2", body("beta", 60), document_id="d", section="Introduction", source_tier="clinical_reference")
    out = core.select_passages([Item(intro, 5.0)], depth="large", question="", section_text="x", exclude_chunk_ids=set(),
                               lookup=lookup, pool_floor=-3.0, section_chunks=lambda d, s: [header, intro, more])
    passage = out.passages[0]
    assert passage.whole_section and passage.chunk_ids == ["d::1", "d::2"]
    assert "> Source" not in passage.text and "Labeler" not in passage.text


# --------------------------------------------------------------------------
# Task 46 (stage A, item 2): short real sections under a clinical heading
# --------------------------------------------------------------------------
def test_kanjinti_contraindications_none_is_shown_not_dropped():
    none = item("kanjinti", "None.", title="Kanjinti (Trastuzumab-Anns) Injection", section="Contraindications")
    outcome = select([none, item("real")], depth="large")
    assert "kanjinti" in {p.chunk_id for p in outcome.passages}
    assert next(p for p in outcome.passages if p.chunk_id == "kanjinti").text == "None."


@pytest.mark.parametrize("heading", ["Warnings and Precautions", "Drug Interactions", "Boxed Warning", "Contraindications"])
def test_short_text_is_exempt_under_each_clinical_heading(heading):
    outcome = select([item("s", "Not applicable.", section=heading), item("real")], depth="large")
    assert "s" in {p.chunk_id for p in outcome.passages}


def test_short_text_under_an_ordinary_heading_is_still_dropped():
    outcome = select([item("s", "Not applicable.", section="Dosage Forms"), item("real")], depth="large")
    assert "s" not in {p.chunk_id for p in outcome.passages}


def test_header_only_chunk_under_a_clinical_heading_stays_dropped():
    outcome = select([item("h", HEADER, section="Contraindications"), item("real")], depth="large")
    assert {d.chunk_id: d.reason_code for d in outcome.dropped}["h"] == "header_only"
