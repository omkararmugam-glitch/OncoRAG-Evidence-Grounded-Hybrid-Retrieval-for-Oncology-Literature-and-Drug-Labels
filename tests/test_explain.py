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


def item(chunk_id: str, text: str, tier: str = "clinical_reference", score: float | None = 5.0) -> Item:
    return Item(Chunk(chunk_id, text, source_tier=tier, document_id=f"{tier}/{chunk_id}"), score)


def lookup(_document_id: str) -> dict:
    return {"url": "https://example.org/doc", "license": "Public domain"}


def select(items, *, depth="medium", question="", section="Treatment is described [1].", exclude=()):
    return core.select_passages(
        items, depth=depth, question=question, section_text=section,
        exclude_chunk_ids=set(exclude), lookup=lookup, pool_floor=-3.0,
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
    "breast cancer [1]."
)


# --------------------------------------------------------------------------
# Verbatim passages, number and entity preservation
# --------------------------------------------------------------------------
def test_passages_are_verbatim_and_flagged_when_not():
    items = [item("c1", PASSAGE), item("c2", "Stage III disease: 45 mg/m2 of cisplatin [BRAF V600E].")]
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
        item("pos", "In HER2-positive breast cancer, trastuzumab is added to chemotherapy."),
        item("neg", "HER2-negative breast cancer is treated with endocrine therapy or chemotherapy alone."),
        item("neutral", "Breast cancer treatment depends on stage and receptor status."),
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
    items = [item(f"c{i}", f"Unrelated text {i}.", score=-9.0 - i) for i in range(5)]
    outcome = select(items)
    assert outcome.no_more_detail is True
    assert outcome.message == core.NO_MORE_DETAIL
    assert 0 < len(outcome.passages) <= 3          # the closest, not nothing
    provider = Provider(ok(GOOD_SUMMARY))
    core.summarise(outcome, provider=provider, topic="x")
    assert provider.calls == 0 and outcome.summary is None


def test_nothing_left_after_exclusion_is_also_no_more_detail():
    items = [item("c1", PASSAGE), item("c2", "More palbociclib text.")]
    outcome = select(items, exclude={"c1", "c2"})
    assert outcome.no_more_detail and outcome.message == core.NO_MORE_DETAIL


def test_original_chunks_are_not_repeated():
    outcome = select([item("c1", "one"), item("c2", "two")], exclude={"c1"})
    assert [p.chunk_id for p in outcome.passages] == ["c2"]


def test_medium_prefers_plain_tiers_and_large_prefers_clinical_tiers():
    items = [
        item("clin", "clinical", tier="clinical_reference"),
        item("trial", "trial", tier="clinical_trials"),
        item("pat", "patient", tier="patient_facing"),
        item("wiki", "wiki", tier="wikipedia_general"),
        item("res", "research", tier="research_literature"),
    ]
    medium = [p.chunk_id for p in select(items, depth="medium").passages]
    large = [p.chunk_id for p in select(items, depth="large").passages]
    assert set(medium[:2]) == {"pat", "wiki"}
    assert set(large[:3]) == {"clin", "trial", "res"}
    # Preference reorders; only the budget drops anything (Medium shows four).
    everything = {"clin", "trial", "pat", "wiki", "res"}
    assert set(medium) <= everything and len(medium) == core.BUDGETS["medium"]["max_passages"]
    assert set(large) == everything


def test_large_has_a_larger_budget_than_medium():
    items = [item(f"c{i}", " ".join(f"w{i}x{j}" for j in range(200))) for i in range(14)]
    assert len(select(items, depth="medium").passages) < len(select(items, depth="large").passages)


def test_tier_labels_shown_to_readers_never_use_folder_names():
    for tier in TIER_FOLDER_NAMES:
        assert tier not in core.display_tier(tier)
    outcome = select([item("c1", "x", tier="patient_facing")])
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
    leaky = GOOD_SUMMARY + " This comes from patient_facing sources [1]."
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
def test_topic_query_drops_citations_and_uses_the_question():
    q = core.topic_query(question="How is it treated?",
                         section_text="## Clinical reference\nTreatment uses drug A [1][2]. Dose is 5 mg [3]. Third sentence.")
    assert "[1]" not in q and "How is it treated?" in q and "drug A" in q
    assert "Third sentence" not in q
    assert core.topic_query(term="PD-1").startswith("What is PD-1?")


def test_reading_time_label_never_invents_a_value():
    assert core.reading_time_seconds("") == 0
    assert core.reading_time_label(0) == "not available"
    assert core.reading_time_label(core.reading_time_seconds("word " * 400)) == "about 2 min"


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
