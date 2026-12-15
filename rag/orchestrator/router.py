"""The adaptive router: ordered rules, the first that fires wins. No model call."""

from __future__ import annotations

import re

from src.answer_verifier import drugs_in, symbols
from src.clinical_factors import extract_factors, is_multi_factor
from src.corpus_sources import cancer_keys_in, is_oncology_text
from src.decomposition import decompose_by_rule

OUT_OF_SCOPE, SINGLE, MULTI, COMPARISON = "out_of_scope", "single_fact", "multi_factor", "comparison"
COMPARE_CUE = re.compile(r"\b(compare[ds]?|comparison|versus|vs\.?|difference[s]? between|differ|better than|or)\b", re.I)


def compared(question: str) -> list[str]:
    """The two or more drugs, else cancer types, a comparison question names."""
    drugs = drugs_in(question)
    if len(drugs) >= 2:
        return drugs
    kinds = sorted(cancer_keys_in(question))
    return [k.replace("_", " ") + " cancer" for k in kinds] if len(kinds) >= 2 else []


def route(question: str) -> tuple[str, str]:
    """(route, the rule that fired)."""
    if not (is_oncology_text(question) or cancer_keys_in(question) or drugs_in(question) or symbols(question)):
        return OUT_OF_SCOPE, "no oncology term, cancer type, drug or gene symbol"
    if COMPARE_CUE.search(question) and compared(question):
        return COMPARISON, "comparison cue and two named entities: " + ", ".join(compared(question))
    if decompose_by_rule(question).is_multi_intent:
        return MULTI, "the existing decomposition rule splits it"
    if is_multi_factor(extract_factors(question)):
        return MULTI, "two or more clinical factors"
    return SINGLE, "none of the above"


class ComparisonRetriever:
    """Retrieve once per compared entity and interleave, so neither side is crowded out of the context."""

    def __init__(self, inner, trace: dict):
        self.inner, self.trace = inner, trace

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None, **kwargs):
        names = compared(query)
        if len(names) < 2:
            return self.inner.retrieve_hybrid(query, top_k=top_k, use_reranker=use_reranker, **kwargs)
        pools = []
        for name in names:
            sub = query
            for other in names:
                if other != name:
                    sub = re.sub(rf"(?i)\b{re.escape(other)}\b", " ", sub)
            sub = " ".join(sub.split())
            self.trace["steps"].append({"action": "search_per_entity", "entity": name, "query": sub})
            pools.append(self.inner.retrieve_hybrid(sub, top_k=top_k, use_reranker=use_reranker, **kwargs))
        merged, seen = [], set()
        for row in range(max(map(len, pools))):
            for pool in pools:
                if row < len(pool) and pool[row].chunk.chunk_id not in seen:
                    seen.add(pool[row].chunk.chunk_id)
                    merged.append(pool[row])
        return merged[: top_k or len(merged)]
