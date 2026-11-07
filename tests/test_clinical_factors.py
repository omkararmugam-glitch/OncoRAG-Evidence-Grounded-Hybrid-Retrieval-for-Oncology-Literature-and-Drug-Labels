"""Tests for clinical-factor decomposition (oncology multi-factor questions).

Recognition is deterministic, so most tests pin exact factors and queries. The
design boundary - factors are reported, never combined - is tested where it is
enforced in code: which blocks may support a connection, and whether an answer
kept to them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import pytest

from src.chunking import Chunk
from src.clinical_factors import (
    NO_COMBINATION_SENTENCE,
    blocks_mentioning_several,
    check_connections,
    check_factor_citations,
    extract_factors,
    factor_queries,
    is_multi_factor,
    keep_anchor_documents,
    section_factors,
)
from src.config import CONFIG
from src.context_builder import build_context
from src.decomposition import decompose
from src.hybrid_retrieval import RetrievedChunk
from src.llm_provider import LLMResponse

HER2_Q = ("Stage II HER2-positive breast cancer with no prior chemotherapy — what does "
          "the documentation say about treatment approaches?")


def labels(question: str) -> list[str]:
    return [f.label for f in extract_factors(question)]


# ------------------------------------------------------------- recognition
class TestRecognition:
    def test_the_her2_example_yields_all_four_factors(self):
        assert labels(HER2_Q) == [
            "Breast Cancer", "Stage II", "HER2-Positive Disease", "No Prior Chemotherapy",
        ]

    @pytest.mark.parametrize("question, expected", [
        ("stage 3 colon cancer", "Stage III"),
        ("Stage IIA breast cancer", "Stage IIA"),
        ("stage IV melanoma", "Stage IV"),
        ("ductal carcinoma in situ", "Carcinoma In Situ"),
        ("metastatic pancreatic cancer", "Metastatic Disease"),
    ])
    def test_stage_forms(self, question, expected):
        assert expected in labels(question)

    @pytest.mark.parametrize("question, expected", [
        ("EGFR-mutated lung cancer", "EGFR Mutation"),
        ("an EGFR mutation", "EGFR Mutation"),
        ("BRAF V600E mutation", "BRAF Mutation"),
        ("ALK rearrangement", "ALK Rearrangement"),
        ("HER2-low breast cancer", "HER2-Low Disease"),
        ("triple-negative breast cancer", "Triple-Negative Disease"),
        ("ER-positive breast cancer", "Estrogen Receptor-Positive Disease"),
        ("MSI-H colon cancer", "MSI-H Disease"),
    ])
    def test_biomarker_forms(self, question, expected):
        assert expected in labels(question)

    @pytest.mark.parametrize("question, expected", [
        ("with no prior chemotherapy", "No Prior Chemotherapy"),
        ("that progressed after chemotherapy", "Prior Chemotherapy"),
        ("previously treated with immunotherapy", "Prior Immunotherapy"),
        ("relapsed or refractory AML", "Relapsed or Refractory Disease"),
        ("previously untreated Hodgkin lymphoma", "Previously Untreated Disease"),
    ])
    def test_treatment_history_forms(self, question, expected):
        assert expected in labels(question)

    def test_short_receptor_tokens_need_a_status_word(self):
        """'PR' alone is too common to be a progesterone receptor."""
        assert labels("Is the PR team available?") == []
        assert labels("What does ER mean in a hospital?") == []

    def test_non_hodgkin_does_not_also_yield_hodgkin(self):
        assert labels("non-Hodgkin lymphoma") == ["Non-Hodgkin Lymphoma"]

    @pytest.mark.parametrize("question", [
        "What are the side effects of chemotherapy?",
        "What is cancer staging?",
        "How does radiation therapy work?",
    ])
    def test_concept_questions_name_no_factor_section(self, question):
        assert not is_multi_factor(extract_factors(question))

    def test_is_deterministic(self):
        assert labels(HER2_Q) == labels(HER2_Q)


# ------------------------------------------------------------ routing rules
class TestSectionFactors:
    def test_a_single_cancer_type_is_the_anchor_not_a_section(self):
        factors = extract_factors(HER2_Q)
        assert [f.label for f in section_factors(factors)] == [
            "Stage II", "HER2-Positive Disease", "No Prior Chemotherapy",
        ]

    def test_two_cancer_types_are_the_comparison(self):
        factors = extract_factors("How does staging differ between melanoma and pancreatic cancer?")
        assert {f.label for f in section_factors(factors)} == {"Melanoma", "Pancreatic Cancer"}
        assert is_multi_factor(factors)

    def test_one_factor_is_a_precise_single_question(self):
        assert not is_multi_factor(extract_factors("What is the treatment for stage II breast cancer?"))


class TestQueries:
    def test_each_query_is_one_factor_anchored_to_the_cancer(self):
        queries = dict((f.label, q) for f, q in factor_queries(HER2_Q, extract_factors(HER2_Q)))
        assert queries["Stage II"] == "stage II breast cancer treatment approaches"
        assert queries["HER2-Positive Disease"] == "HER2-positive breast cancer treatment approaches"
        # No query carries another factor's words.
        assert "HER2" not in queries["Stage II"]
        assert "stage" not in queries["HER2-Positive Disease"].lower()

    def test_no_fragment_of_the_cancer_name_leaks_into_the_intent(self):
        q = "What does PDQ list for stage IV non-small cell lung cancer with an EGFR mutation?"
        for _factor, query in factor_queries(q, extract_factors(q)):
            assert query.count("lung") == 1


# ----------------------------------------------------------- evidence rules
def chunk(doc: str, tier: str, title: str, section: str = "S", text: str = "body") -> RetrievedChunk:
    return RetrievedChunk(
        chunk=Chunk(chunk_id=f"{tier}/{doc}::0", document_id=f"{tier}/{doc}", source_tier=tier,
                    title=title, section=section, text=text, doc_path="x.md", token_count=5),
        score=1.0, method="hybrid+rerank", rerank_score=1.0,
    )


@dataclass
class Block:
    number: int
    section: str
    text: str


class TestOffCancerFilter:
    def test_another_cancers_pdq_text_is_dropped(self):
        """Measured: an AML chunk once reached a breast cancer answer."""
        factors = extract_factors(HER2_Q)
        items = [
            chunk("breast_cancer", "clinical_reference", "Breast Cancer Treatment (PDQ®)"),
            chunk("aml", "clinical_reference", "Acute Myeloid Leukemia Treatment (PDQ®)"),
            chunk("chemotherapy", "wikipedia_general", "Chemotherapy"),
        ]
        kept, dropped = keep_anchor_documents(items, factors)
        assert [i.chunk.document_id for i in kept] == [
            "clinical_reference/breast_cancer", "wikipedia_general/chemotherapy",
        ]
        assert [i.chunk.document_id for i in dropped] == ["clinical_reference/aml"]

    def test_nothing_is_dropped_when_two_cancers_are_compared(self):
        factors = extract_factors("melanoma versus pancreatic cancer staging")
        items = [chunk("melanoma", "clinical_reference", "Melanoma Treatment (PDQ®)"),
                 chunk("pancreatic_cancer", "clinical_reference", "Pancreatic Cancer Treatment (PDQ®)")]
        kept, dropped = keep_anchor_documents(items, factors)
        assert len(kept) == 2 and not dropped


class TestCombinationEvidence:
    def test_only_blocks_naming_two_factors_are_admissible(self):
        factors = extract_factors(HER2_Q)
        blocks = [
            Block(1, "Stages I, II, and III HER2-Positive Breast Cancer", "Trastuzumab ..."),
            Block(2, "Stage Information", "Stage II is defined as ..."),
            Block(3, "Metastatic HER2-Positive Breast Cancer", "Pertuzumab ..."),
        ]
        assert blocks_mentioning_several(blocks, factors) == {1: ["Stage II", "HER2-Positive Disease"]}

    def test_the_anchor_cancer_type_does_not_count_as_a_factor(self):
        """Every block of the breast summary mentions breast; that is no combination."""
        factors = extract_factors(HER2_Q)
        blocks = [Block(1, "Breast cancer overview", "Stage II breast cancer ...")]
        assert blocks_mentioning_several(blocks, factors) == {}

    def test_stage_inside_a_list_of_stages_counts(self):
        factors = extract_factors(HER2_Q)
        assert factors[1].mentioned_in("Systemic Therapy for Stages I, II, and III Breast Cancer")
        assert not factors[1].mentioned_in("Treatment of Stage III breast cancer")


class TestConnectionCheck:
    ANSWER = "## What the Documentation Says About Stage II\nX [1].\n\n## How These Factors Connect\n{body}\n\n## Sources\n- [1] A"

    def test_citing_an_admissible_block_is_compliant(self):
        result = check_connections(self.ANSWER.format(body="Block 1 states both [1]."), {1: ["a", "b"]})
        assert result["compliant"] and result["cited"] == [1]

    def test_citing_a_block_outside_the_allowed_set_is_flagged(self):
        """Joining two single-factor sources into a combination is the failure."""
        result = check_connections(self.ANSWER.format(body="Together [2][3]."), {1: ["a", "b"]})
        assert not result["compliant"] and result["outside_allowed"] == [2, 3]

    def test_with_no_admissible_block_only_the_fixed_sentence_is_compliant(self):
        ok = check_connections(self.ANSWER.format(body=NO_COMBINATION_SENTENCE), {})
        assert ok["compliant"] and ok["states_no_combination"]
        bad = check_connections(self.ANSWER.format(body="They combine well [1]."), {})
        assert not bad["compliant"]

    def test_a_missing_section_is_not_compliant(self):
        assert not check_connections("## Sources\n- [1] A", {})["compliant"]


# ----------------------------------------------------------- pipeline route
class RecordingProvider:
    name, model = "stub", "stub-1"

    def __init__(self):
        self.prompts: list[tuple[str, str]] = []

    def is_available(self):
        return True

    def generate(self, system_prompt, user_prompt):
        self.prompts.append((system_prompt, user_prompt))
        return LLMResponse(text=f"## How These Factors Connect\n{NO_COMBINATION_SENTENCE}",
                           provider="stub", model="stub-1")


class FixedRetriever:
    def __init__(self, items):
        self.items, self.queries = items, []

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None):
        self.queries.append(query)
        return list(self.items)


def run(question):
    from src.pipeline import RAGPipeline

    retriever = FixedRetriever([
        chunk("breast_cancer", "clinical_reference", "Breast Cancer Treatment (PDQ®)", text="Stage II text"),
    ])
    provider = RecordingProvider()
    answer = RAGPipeline(retriever=retriever, provider=provider, config=CONFIG).answer(question)
    return answer, retriever, provider


class TestPipelineRouting:
    def test_a_multi_factor_question_takes_the_factor_route(self):
        answer, retriever, provider = run(HER2_Q)
        assert answer.decomposition.method == "factor"
        # Whole question first (the answer-at-all gate), then one pass per factor.
        assert retriever.queries[0] == HER2_Q
        assert len(retriever.queries) == 1 + 3
        system, user = provider.prompts[0]
        assert "FACTORS ARE REPORTED, NEVER COMBINED" in system
        assert "## What the Documentation Says About HER2-Positive Disease" in user

    def test_context_blocks_are_tagged_by_factor_name(self):
        answer, _r, _p = run(HER2_Q)
        assert "ANSWERS: Stage II" in answer.context.text

    def test_the_connection_check_is_recorded(self):
        answer, _r, _p = run(HER2_Q)
        assert answer.factor_check is not None and answer.factor_check["compliant"]

    def test_factor_routing_can_be_switched_off(self):
        result = decompose(HER2_Q, config=replace(CONFIG, use_factor_decomposition=False))
        assert result.method != "factor"


# --------------------------------------------------- context budget ordering
def test_budget_drops_the_weakest_chunks_not_the_second_best():
    """Budget before reordering: q65 and the relapsed-AML factor were lost to this."""
    items = []
    for rank in range(5):
        items.append(RetrievedChunk(
            chunk=Chunk(chunk_id=f"t/d::{rank}", document_id=f"t/d{rank}", source_tier="clinical_reference",
                        title=f"Doc {rank}", section="S", text=f"unique{rank} " * 150,
                        doc_path="x.md", token_count=150),
            score=5.0 - rank, method="hybrid+rerank", rerank_score=5.0 - rank,
        ))
    one_block = len(build_context(items[:1], CONFIG).text)
    context = build_context(items, replace(CONFIG, max_context_chars=one_block * 3 + 10))
    assert context.truncated
    assert sorted(b.chunk_id for b in context.blocks) == ["t/d::0", "t/d::1", "t/d::2"]


class TestNearMissCancers:
    """Rare cancers next to an included one must not be anchored to it."""

    def test_small_cell_lung_cancer_is_not_non_small_cell(self):
        types = [f.label for f in extract_factors("What chemotherapy is used for small cell lung cancer?")
                 if f.kind == "cancer_type"]
        assert types == ["Small Cell Lung Cancer"]

    def test_non_small_cell_is_still_recognised(self):
        types = [f.label for f in extract_factors("stage IV non-small cell lung cancer")
                 if f.kind == "cancer_type"]
        assert types == ["Non-Small Cell Lung Cancer"]

    def test_chronic_lymphocytic_leukemia_is_not_aml(self):
        assert [f for f in extract_factors("How is chronic lymphocytic leukemia treated?")
                if f.kind == "cancer_type"] == []


class TestStatusAwareEvidence:
    """Co-mention must respect status and history, found by a manual read."""

    @pytest.mark.parametrize("question, label, text, expected", [
        (HER2_Q, "HER2-Positive Disease", "HER2-negative hormone receptor-positive disease", False),
        (HER2_Q, "HER2-Positive Disease", "HER2-positive breast cancer", True),
        (HER2_Q, "No Prior Chemotherapy", "neoadjuvant chemotherapy was given", False),
        (HER2_Q, "No Prior Chemotherapy", "previously untreated patients", True),
        ("melanoma with prior immunotherapy and BRAF mutation", "Prior Immunotherapy",
         "immunotherapy with checkpoint inhibitors", False),
        ("melanoma with prior immunotherapy and BRAF mutation", "Prior Immunotherapy",
         "patients who progressed on prior anti-PD-1 immunotherapy", True),
    ])
    def test_mention_detection(self, question, label, text, expected):
        factor = next(f for f in extract_factors(question) if f.label == label)
        assert factor.mentioned_in(text) is expected


# ------------------------------------------------- factor-value citation check
@dataclass
class CBlock:
    number: int
    section: str
    text: str


def _answer(sections: dict[str, str]) -> str:
    parts = [f"## What the Documentation Says About {k}\n{v}" for k, v in sections.items()]
    return "\n\n".join(parts + ["## How These Factors Connect\nx", "## Sources\n- [1] x"])


HER2_BLOCKS = [
    CBlock(3, "Metastatic HER2-Negative Hormone Receptor-Positive Breast Cancer",
           "CDK inhibitors are approved with endocrine therapy for HER2-negative disease."),
    CBlock(5, "Systemic Therapy for Stages I, II, and III Breast Cancer",
           "The first decision is whether to give systemic therapy before or after surgery."),
    CBlock(6, "Metastatic HER2-Positive Breast Cancer",
           "Trastuzumab and pertuzumab are approved for HER2-positive metastatic disease."),
    CBlock(7, "Treatment of Stage III breast cancer", "Stage III disease is treated with ..."),
]


class TestFactorValueCheck:
    def test_the_real_step25_misfile_fails(self):
        """Verbatim from the final step-25 run: HER2-negative content, HER2-positive heading."""
        answer = _answer({
            "HER2-Positive Disease": (
                "The documentation states that several HER2-targeted agents are approved for "
                "HER2-positive metastatic breast cancer [6]. Additionally, the summary notes that CDK "
                "inhibitors have been approved by the FDA in combination with endocrine therapy for the "
                "first-line and later-line treatment of advanced, HER2-negative hormone receptor-positive "
                "breast cancer [3]. *(Note: Block [3] specifically addresses HER2-negative disease.)*"),
        })
        report = check_factor_citations(answer, HER2_BLOCKS, extract_factors(HER2_Q))
        her2 = next(s for s in report["sections"] if s["factor"] == "HER2-Positive Disease")
        verdicts = {c["citation"]: c["verdict"] for c in her2["citations"]}
        assert verdicts == {6: "ok", 3: "misfiled"}
        assert not report["passed"]

    def test_a_stage_mismatch_fails(self):
        answer = _answer({"Stage II": "For stage III disease, PDQ lists chemotherapy [7]."})
        report = check_factor_citations(answer, HER2_BLOCKS, extract_factors(HER2_Q))
        stage = next(s for s in report["sections"] if s["factor"] == "Stage II")
        assert stage["citations"][0]["verdict"] == "misfiled"

    def test_a_range_including_the_value_passes(self):
        answer = _answer({"Stage II": "For stages I, II, and III, the first decision is timing of therapy [5]."})
        report = check_factor_citations(answer, HER2_BLOCKS, extract_factors(HER2_Q))
        stage = next(s for s in report["sections"] if s["factor"] == "Stage II")
        assert stage["passed"]

    def test_a_treatment_history_mismatch_fails(self):
        q = "stage IV NSCLC with an EGFR mutation that progressed after chemotherapy"
        blocks = [CBlock(1, "Treatment of Newly Diagnosed Stage IV NSCLC", "Chemotherapy is listed.")]
        answer = _answer({"Prior Chemotherapy":
                          "For newly diagnosed stage IV disease, chemotherapy is listed [1]."})
        report = check_factor_citations(answer, blocks, extract_factors(q))
        section = next(s for s in report["sections"] if s["factor"] == "Prior Chemotherapy")
        assert section["citations"][0]["verdict"] == "misfiled"

    def test_the_permitted_uncited_note_is_recorded_not_failed(self):
        """The rule allows one separate line on the other value - with no citation."""
        answer = _answer({"HER2-Positive Disease": (
            "Trastuzumab is approved for HER2-positive metastatic disease [6]. "
            "The documentation also covers HER2-negative disease, which does not apply here.")})
        report = check_factor_citations(answer, HER2_BLOCKS, extract_factors(HER2_Q))
        her2 = next(s for s in report["sections"] if s["factor"] == "HER2-Positive Disease")
        assert her2["passed"] and len(her2["uncited_other_value_notes"]) == 1

    def test_a_citation_whose_block_never_names_the_value_is_unsupported(self):
        blocks = [CBlock(2, "General Information", "Breast cancer is common.")]
        answer = _answer({"HER2-Positive Disease": "Trastuzumab is used [2]."})
        report = check_factor_citations(answer, blocks, extract_factors(HER2_Q))
        her2 = next(s for s in report["sections"] if s["factor"] == "HER2-Positive Disease")
        assert her2["citations"][0]["verdict"] == "unsupported"


class TestFactorValueRuleIsShared:
    def test_every_answer_prompt_carries_the_general_rule(self):
        import src.llm_provider as lp
        for name in ("GROUNDED_SYSTEM_PROMPT", "MULTI_TIER_SYSTEM_PROMPT", "FACTOR_SYSTEM_PROMPT"):
            assert lp.FACTOR_VALUE_RULE in getattr(lp, name), name

    def test_the_rule_names_every_factor_category_not_one_example(self):
        from src.llm_provider import FACTOR_VALUE_RULE
        for category in ("stage", "biomarker", "treatment history", "any other named clinical"):
            assert category in FACTOR_VALUE_RULE


def test_status_patterns_accept_the_en_dash_pdq_uses():
    """PDQ writes 'Hormone Receptor–Positive' (en dash); a hyphen-only pattern missed it."""
    q = "Hormone receptor-positive, HER2-negative stage I breast cancer"
    hr = next(f for f in extract_factors(q) if f.label == "Hormone Receptor-Positive Disease")
    her2neg = next(f for f in extract_factors(q) if f.label == "HER2-Negative Disease")
    assert hr.mentioned_in("Stages I, II, and III HER2-Negative Hormone Receptor–Positive Breast Cancer")
    assert her2neg.mentioned_in("HER2–negative disease")


def test_a_typo_in_a_heading_does_not_hide_its_citations():
    """Seen live: '## What. the Documentation Says About No Prior Chemotherapy'."""
    answer = ("## What. the Documentation Says About No Prior Chemotherapy\n"
              "A trial in locoregional recurrence compared chemotherapy with none [2].\n\n## Sources\n- [2] x")
    blocks = [CBlock(2, "Treatment of Locoregional Recurrent Breast Cancer", "chemotherapy versus no chemotherapy")]
    report = check_factor_citations(answer, blocks, extract_factors(HER2_Q))
    section = next(s for s in report["sections"] if s["factor"] == "No Prior Chemotherapy")
    assert section["present"]
    assert section["citations"][0]["verdict"] == "misfiled"      # recurrence != no prior treatment


def test_a_missing_factor_section_fails():
    report = check_factor_citations("## Sources\n- [1] x", [], extract_factors(HER2_Q))
    assert not report["passed"]


def test_wild_type_is_the_other_value_of_a_mutation_factor():
    """Seen live under 'BRAF Mutation': 'discouraged for ... wild-type BRAF melanoma'."""
    from src.clinical_factors import conflicting_value
    braf = next(f for f in extract_factors("metastatic melanoma with a BRAF V600E mutation")
                if f.label == "BRAF Mutation")
    assert conflicting_value(braf, "BRAF inhibitors are discouraged for patients with wild-type BRAF melanoma [3].")
    assert conflicting_value(braf, "BRAF and MEK inhibitors improve outcomes for BRAF-mutated melanoma [3].") is None
