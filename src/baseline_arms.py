"""The two comparison arms that are NOT this system (task 47, part 2).

  A. Naive RAG       vector-only top-5, plain prompt. No BM25, no fusion, no reranker, no relevance
                     gate, no tier selection, no verifier, no closing notices.
  B. Hybrid + rerank the retrieval ablation: this system's hybrid retrieval and cross-encoder, top 5,
                     with the SAME plain prompt and nothing after it (no gate, no tier selection, no
                     verifier, no notices). It isolates what retrieval alone changes.

Arms C (this system as shipped) and D (with self-correct on) run the real pipeline and live in
scripts/compare_arms.py.

Both arms here call a retriever and a provider and nothing else. tests/test_baseline_arms.py asserts
that: a retriever that only has `retrieve_vector` (or only `retrieve_hybrid`) is enough to run them,
and this module imports none of the verifier, the gate, the tier selector or the notice code.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

PLAIN_SYSTEM = "You are a helpful assistant. Answer the question using the context provided."


def plain_prompt(question: str, chunks: list[Any]) -> tuple[str, str]:
    """The plain 'answer from the context' prompt: the retrieved text, then the question."""
    context = "\n\n".join(c.chunk.text if hasattr(c, "chunk") else c.text for c in chunks)
    return PLAIN_SYSTEM, f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"


@dataclass
class ArmResult:
    arm: str
    question: str
    chunks: list[Any] = field(default_factory=list)       # what the model was shown
    text: str = ""
    generated: bool = False
    error: str | None = None
    llm_calls: int = 0
    latency_s: float = 0.0


def _generate(provider, arm: str, question: str, chunks: list[Any], started: float, retry_wait: float) -> ArmResult:
    system, user = plain_prompt(question, chunks)
    calls, response = 0, None
    for attempt in range(2):                              # one retry, paced for the free tier
        calls += 1
        response = provider.generate(system, user)
        if response.ok and response.text:
            break
        if attempt == 0:
            time.sleep(retry_wait)
    ok = bool(response and response.ok and response.text)
    return ArmResult(arm=arm, question=question, chunks=chunks, text=(response.text if ok else ""), generated=ok,
                     error=None if ok else (response.error if response else "no response"), llm_calls=calls,
                     latency_s=time.perf_counter() - started)


def run_arm_a(retriever, provider, question: str, top_k: int = 5, retry_wait: float = 30.0) -> ArmResult:
    started = time.perf_counter()
    chunks = list(retriever.retrieve_vector(question, top_k=top_k))[:top_k]
    return _generate(provider, "A", question, chunks, started, retry_wait)


def run_arm_b(retriever, provider, question: str, top_k: int = 5, retry_wait: float = 30.0) -> ArmResult:
    started = time.perf_counter()
    chunks = list(retriever.retrieve_hybrid(question, top_k=top_k, use_reranker=True))[:top_k]
    return _generate(provider, "B", question, chunks, started, retry_wait)
