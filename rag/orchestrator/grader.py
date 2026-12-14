"""The corrective grader: deterministic, from the cross-encoder score and entity overlap. No model call.

  INCORRECT  below the existing relevance floor, or the question names a drug and the chunk does not
  CORRECT    clears the floor and covers the drug, the cancer type and the gene symbol the question names
  AMBIGUOUS  clears the floor but misses the cancer type or the symbol

No CORRECT chunk -> the query is rewritten and retrieved once more. Still none -> nothing is returned, and
the pipeline refuses with its own standard sentence.
"""

from __future__ import annotations

import re

from src.answer_verifier import drugs_in, symbols
from src.corpus_sources import cancer_keys_in, cancer_label

ABBREVIATIONS = {
    "NSCLC": "non-small cell lung cancer", "SCLC": "small cell lung cancer", "AML": "acute myeloid leukemia",
    "ALL": "acute lymphoblastic leukemia", "CML": "chronic myeloid leukemia", "CLL": "chronic lymphocytic leukemia",
    "HCC": "hepatocellular carcinoma liver cancer", "RCC": "renal cell carcinoma kidney cancer",
    "CRC": "colorectal cancer", "DLBCL": "diffuse large B-cell lymphoma", "GBM": "glioblastoma",
    "TNBC": "triple-negative breast cancer", "HNSCC": "head and neck squamous cell carcinoma",
}


def entities(question: str) -> dict[str, list[str]]:
    drugs = drugs_in(question)
    return {"drugs": drugs, "cancers": sorted(cancer_keys_in(question)),
            "symbols": [s for s in symbols(question) if s.lower() not in drugs and s not in ABBREVIATIONS]}


def grade(chunk, score: float | None, wanted: dict, floor: float = -3.0) -> str:
    if score is not None and score < floor:
        return "INCORRECT"
    text = f"{chunk.title} {chunk.section} {chunk.text}".lower()
    if wanted["drugs"] and not any(d.lower() in text for d in wanted["drugs"]):
        return "INCORRECT"
    cancer_ok = not wanted["cancers"] or bool(set(wanted["cancers"]) & cancer_keys_in(chunk.title, chunk.section, chunk.text))
    symbol_ok = not wanted["symbols"] or any(s.lower() in text for s in wanted["symbols"])
    return "CORRECT" if cancer_ok and symbol_ok else "AMBIGUOUS"


def rewrite(question: str) -> str:
    """Expand abbreviations and add the named cancer type and drug generic names. Compound questions are
    already split by the pipeline's decomposition before this is reached."""
    out = question
    for short, long in ABBREVIATIONS.items():
        out = re.sub(rf"\b{short}\b", f"{short} ({long})", out)
    extra = [cancer_label(k) for k in sorted(cancer_keys_in(out))] + drugs_in(out)
    return out + ((" " + " ".join(extra)) if extra else "")


class CorrectiveRetriever:
    """Wraps the retriever. At most ONE rewrite-and-retrieve per question."""

    def __init__(self, inner, question: str, config, trace: dict):
        self.inner, self.config, self.trace = inner, config, trace
        self.wanted = entities(question)
        self.rewritten = False

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def graded(self, items: list, query: str) -> list[tuple[str, object]]:
        rows = [(grade(i.chunk, i.rerank_score, self.wanted, self.config.pool_floor), i) for i in items]
        self.trace["grades"] += [{"query": query, "chunk_id": i.chunk.chunk_id, "grade": g,
                                  "score": None if i.rerank_score is None else round(float(i.rerank_score), 3)}
                                 for g, i in rows]
        return rows

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None, **kwargs):
        def search(text):
            return self.inner.retrieve_hybrid(text, top_k=top_k, use_reranker=use_reranker, **kwargs)

        rows = self.graded(search(query), query)
        if not any(g == "CORRECT" for g, _ in rows) and not self.rewritten:
            self.rewritten = True
            better = rewrite(query)
            if better != query:
                self.trace["rewrites"].append({"from": query, "to": better})
                rows = self.graded(search(better), better)
        if not any(g == "CORRECT" for g, _ in rows):
            self.trace["steps"].append({"action": "insufficient_evidence", "query": query})
            return []
        return [i for g, i in rows if g != "INCORRECT"]
