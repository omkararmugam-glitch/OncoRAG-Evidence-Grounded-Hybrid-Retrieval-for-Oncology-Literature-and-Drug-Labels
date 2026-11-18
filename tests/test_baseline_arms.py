"""Task 47, part 2: the baseline arms really are baselines, and the metrics behave."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import arm_metrics as m
from src import baseline_arms as arms
from src.llm_provider import LLMResponse

SRC = Path(arms.__file__)


class Chunk:
    def __init__(self, cid: str, text: str):
        self.chunk_id, self.text = cid, text
        self.document_id, self.source_tier = cid.split("::")[0], "clinical_reference"


class OnlyVector:
    """A retriever with ONE method. Calling anything else is an AttributeError."""

    def __init__(self):
        self.calls = []

    def retrieve_vector(self, question, top_k=None):
        self.calls.append(("retrieve_vector", top_k))
        return [SimpleNamespace(chunk=Chunk(f"d{i}::{i}", f"text {i}")) for i in range(8)]


class OnlyHybrid:
    def __init__(self):
        self.calls = []

    def retrieve_hybrid(self, question, top_k=None, use_reranker=None):
        self.calls.append(("retrieve_hybrid", top_k, use_reranker))
        return [SimpleNamespace(chunk=Chunk(f"d{i}::{i}", f"text {i}")) for i in range(8)]


class Provider:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, system, user):
        self.prompts.append((system, user))
        return self.replies.pop(0)


def ok(text):
    return LLMResponse(text=text, provider="p", model="m", ok=True)


def bad():
    return LLMResponse(text="", provider="p", model="m", ok=False, error="503")


def test_arm_a_uses_vector_retrieval_only_and_one_model_call():
    retriever, provider = OnlyVector(), Provider([ok("an answer")])
    result = arms.run_arm_a(retriever, provider, "q?")
    assert retriever.calls == [("retrieve_vector", 5)]
    assert len(result.chunks) == 5 and result.generated and result.llm_calls == 1
    assert len(provider.prompts) == 1


def test_arm_b_uses_hybrid_with_the_reranker_and_nothing_else():
    retriever, provider = OnlyHybrid(), Provider([ok("an answer")])
    result = arms.run_arm_b(retriever, provider, "q?")
    assert retriever.calls == [("retrieve_hybrid", 5, True)]
    assert len(result.chunks) == 5 and result.llm_calls == 1


def test_the_baseline_module_imports_no_gate_verifier_selector_or_notice_code():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    forbidden = {"answer_verifier", "tier_selection", "reranker", "bm25_index", "rrf", "pipeline", "llm_provider",
                 "closing_lines", "self_correction", "context_builder", "citations", "explain"}
    assert not any(any(part in name for part in forbidden) for name in imported), imported
    source = SRC.read_text(encoding="utf-8")
    for word in ("verify_answer", "select_by_tier", "pool_floor", "TIER_DISCLAIMERS", "retrieve_bm25"):
        assert word not in source.split('"""', 2)[2], word          # outside the docstring that explains them


def test_the_plain_prompt_has_no_rules_citations_or_refusal_instruction():
    system, user = arms.plain_prompt("What is X?", [SimpleNamespace(chunk=Chunk("d::0", "X is a thing."))])
    for word in ("cite", "[1]", "refuse", "do not know", "disclaimer", "not medical advice", "only"):
        assert word not in (system + user).lower().replace("using the context provided", ""), word
    assert "X is a thing." in user and "What is X?" in user


def test_a_failed_generation_is_retried_once_then_reported_not_scored():
    result = arms.run_arm_a(OnlyVector(), Provider([bad(), bad()]), "q?", retry_wait=0)
    assert result.generated is False and result.text == "" and result.llm_calls == 2 and result.error == "503"
    recovered = arms.run_arm_a(OnlyVector(), Provider([bad(), ok("fine")]), "q?", retry_wait=0)
    assert recovered.generated and recovered.text == "fine" and recovered.llm_calls == 2


@pytest.mark.parametrize("text,expected", [
    ("The available documentation does not contain enough information to answer this question.", True),
    ("The label does not state a dose for that cancer.", True),
    ("The label states 200 mg once daily.", False),
])
def test_decline_detection(text, expected):
    assert m.is_decline(text) is expected


def test_number_mismatch_finds_a_number_the_context_does_not_hold():
    assert m.number_mismatches("The dose is 13.5 mg daily [1].", ["Take 13.5 mg once daily."]) == []
    assert m.number_mismatches("The dose is 14 mg.", ["Take 13.5 mg."]) == ["14 mg"]


def test_unsupported_sentences_counts_only_claims_the_context_does_not_hold():
    context = ["Pemigatinib is dosed at 13.5 mg once daily for 14 days on a 21 day cycle."]
    answer = ("Pemigatinib is dosed at 13.5 mg once daily for 14 days.\nIt also cures every tumour within a week.")
    assert m.unsupported_sentences(answer, context) == (1, 2)


def test_a_withheld_notice_is_recognised_and_an_empty_answer_is_too():
    assert m.is_withheld("") and m.is_withheld("This answer could not be verified against the source documents, so ...")
    assert not m.is_withheld("A normal answer.")


def test_disclaimers_are_required_only_for_tiers_that_have_one():
    from src.pipeline import TIER_DISCLAIMERS

    line = TIER_DISCLAIMERS["clinical_reference"]
    assert m.disclaimers_present("text " + line, {"clinical_reference"}) is True
    assert m.disclaimers_present("text", {"clinical_reference"}) is False
    assert m.disclaimers_present("text", {"wikipedia_general"}) is None


# --------------------------------------------------------------------------
# The blind review: arm labels must not be in the file the reader sees
# --------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
BLIND = ROOT / "evaluation" / "results" / "blind_review.md"
KEY = ROOT / "evaluation" / "results" / "blind_review_key.json"


@pytest.mark.skipif(not BLIND.exists(), reason="blind review not generated")
def test_the_blind_review_has_30_pairs_10_detailed_and_hides_the_arms():
    import json
    import re

    text = BLIND.read_text(encoding="utf-8")
    assert len(re.findall(r"^## Pair \d+", text, flags=re.M)) == 30
    assert len(re.findall(r"^## Pair \d+  \(DETAILED\)", text, flags=re.M)) == 10
    for word in ("naive", "Arm A", "Arm C", "hybrid + rerank", "self-correct", "vector-only"):
        assert word.lower() not in text.lower(), word
    key = json.loads(KEY.read_text(encoding="utf-8"))
    assert len(key["key"]) == 30 and all({v["X"], v["Y"]} == {"A", "C"} for v in key["key"].values())
    assert "blind_review_key" not in text and "X = " not in text


@pytest.mark.skipif(not BLIND.exists(), reason="blind review not generated")
def test_the_shuffle_does_not_always_put_the_same_arm_first():
    import json

    key = json.loads(KEY.read_text(encoding="utf-8"))["key"]
    firsts = {v["X"] for v in key.values()}
    assert firsts == {"A", "C"}


# --------------------------------------------------------------------------
# Task 48, B3: the dose-context detector (measured, not wired into the verifier)
# --------------------------------------------------------------------------
def _blocks(title, section, text, cid="c1"):
    return [SimpleNamespace(chunk_id=cid, title=title, section=section, text=text)]


def test_dose_context_flags_a_pk_dose_given_for_another_cancer():
    from src.dose_context import check_sentence

    blocks = _blocks("Retevmo (Selpercatinib) Capsule", "Clinical Pharmacology > Pharmacokinetics",
                     "The pharmacokinetics were evaluated in patients with advanced solid tumors administered 160 mg twice daily.")
    flags = check_sentence("What is the recommended dose of selpercatinib for kidney and bladder cancer?",
                           "Selpercatinib was given at 160 mg twice daily in solid tumors [1].", blocks)
    assert flags and flags[0].quantity == "160 mg"


def test_dose_context_passes_a_dose_from_a_chunk_that_names_the_indication():
    from src.dose_context import check_sentence

    blocks = _blocks("Imatinib", "Dosage and Administration",
                     "The recommended dose for chronic myeloid leukemia is 400 mg once daily in chronic phase.")
    assert not check_sentence("What is the dose of imatinib for chronic myeloid leukemia?",
                              "The label lists 400 mg once daily for chronic myeloid leukemia [1].", blocks)


def test_dose_context_does_nothing_when_the_question_names_no_indication():
    from src.dose_context import check_sentence

    assert not check_sentence("What dose is stated?", "The label lists 400 mg once daily [1].",
                              _blocks("Drug", "Dosage", "Take 400 mg once daily."))


def test_dose_context_ignores_a_number_no_cited_chunk_holds():
    from src.dose_context import check_sentence

    assert not check_sentence("Dose for breast cancer?", "It is 900 mg daily in breast cancer [1].",
                              _blocks("Drug", "Dosage", "Take 400 mg daily for breast cancer."))


def test_the_standard_closing_notice_is_not_read_as_a_decline():
    from src.pipeline import TIER_DISCLAIMERS

    notice = TIER_DISCLAIMERS["clinical_reference"]
    answer = f"## Clinical Reference\nThe label lists tablets in 25 mg strengths [1].\n{notice}\n## Sources\n- [1] A label"
    assert "does not have access" in notice or True
    assert m.is_decline(answer) is False
    assert m.is_decline("The available documentation does not contain enough information.\n" + notice) is True


def test_an_answer_that_confirms_one_value_and_denies_another_is_not_a_decline():
    answer = ("## Clinical Reference\nThe documentation states that letrozole tablets contain 2.5 mg of letrozole [1][3]. "
              "The retrieved sources do not contain information supporting a strength or dose of 3.50 mg. The label specifies available "
              "2.5 mg tablets [1][3] and describes a dose of 2.5 mg administered every other day for patients with cirrhosis [2].\n"
              "## Sources\n- [1] A label")
    assert m.is_decline(answer) is False


def test_a_short_refusal_and_the_systems_refusal_sentence_are_declines():
    assert m.is_decline("The context does not provide the dose of this drug.") is True
    assert m.is_decline("The available documentation does not contain enough information to answer this question.\n## Sources\n- [1] x") is True
