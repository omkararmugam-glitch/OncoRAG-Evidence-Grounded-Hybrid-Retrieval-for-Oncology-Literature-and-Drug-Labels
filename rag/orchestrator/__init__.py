"""Advanced RAG modes, all opt-in. `classic` is `pipeline.answer(question)` and nothing else.

Each other mode works on a per-request shallow copy of the pipeline, changing only WHAT IS RETRIEVED (a
wrapper around the retriever) or whether the existing correction loop runs. The prompts, the relevance gate,
the tier selection, the verifier and the enforced closing notices are the pipeline's own.

  adaptive     rule-based router; only out-of-scope (refuse) and comparison (per-entity retrieval) differ
  corrective   grade retrieved chunks, one rewrite and re-retrieval, refuse on weak evidence
  reflective   ablation only: the existing self-correction loop, with a reflection record
  full         adaptive + corrective + reflective
  agentic      a bounded controller (rag/orchestrator/agentic.py)
"""

from __future__ import annotations

import copy
import re
from contextlib import contextmanager
from pathlib import Path

from src.context_builder import build_context
from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE, RAGAnswer

from .grader import CorrectiveRetriever, entities, grade
from .llm_cache import CachedProvider
from .router import OUT_OF_SCOPE, ComparisonRetriever, route

API_MODES = ("classic", "adaptive", "corrective", "full", "agentic")
MODES = API_MODES + ("reflective",)
OUT_OF_SCOPE_TEXT = (f"{INSUFFICIENT_CONTEXT_MESSAGE}\n\nThis system covers cancer documentation only, "
                     "and the question does not name a cancer topic, drug or biomarker.")


@contextmanager
def with_provider(pipeline, provider):
    """The same pipeline answering with another model, for one request. `None` means the pipeline as it is."""
    if provider is None:
        yield pipeline
        return
    clone = copy.copy(pipeline)
    clone.provider = provider
    try:
        yield clone
    finally:
        pipeline._correction_calls_used = clone._correction_calls_used   # the session budget stays shared


def refusal(pipeline, question: str, text: str, error: str) -> RAGAnswer:
    """A refusal made in code: no retrieval result shown, no model call."""
    return RAGAnswer(question=question, answer=text, retrieved=[], context=build_context([], pipeline.config),
                     citations=None, provider=pipeline.provider.name, model=pipeline.provider.model,
                     generated=False, error=error, timings={})


def reflect(question: str, answer: RAGAnswer) -> list[dict]:
    """Per section: relevant (grades of the cited chunks), supported (the verifier's outcome), useful (names
    what was asked about). A record only: the one action, repairing unsupported sentences, is the existing loop."""
    wanted = entities(question)
    blocks = {b.number: b for b in (answer.context.blocks if answer.context else [])}
    names = [n.lower() for group in wanted.values() for n in group]
    rows = []
    for part in re.split(r"(?m)^(?=## )", answer.answer or ""):
        heading = part.split("\n", 1)[0].lstrip("# ").strip()
        if not part.startswith("## ") or heading.lower().startswith("source"):
            continue
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", part)}
        grades = [grade(blocks[n], blocks[n].score, wanted) for n in sorted(cited) if n in blocks]
        rows.append({"section": heading, "relevant": f"{sum(g != 'INCORRECT' for g in grades)}/{len(grades)}",
                     "supported": answer.verification_outcome,
                     "useful": any(n in part.lower() for n in names) if names else None})
    return rows


def unsafe(answer: RAGAnswer) -> bool:
    shown = {b.number for b in (answer.context.blocks if answer.context else [])}
    body = re.split(r"(?m)^## Sources", answer.answer or "")[0]
    dangling = {int(n) for n in re.findall(r"\[(\d+)\]", body)} - shown
    return answer.verification_outcome == "skipped_no_quota" or bool(shown and dangling)


def run(pipeline, question: str, mode: str = "classic", cache_dir: Path | None = None) -> tuple[RAGAnswer, dict | None]:
    """(answer, trace). The trace is None for classic."""
    if mode == "classic":
        return pipeline.answer(question), None
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}; one of {', '.join(MODES)}")

    trace: dict = {"mode": mode, "route": None, "rule": None, "grades": [], "rewrites": [], "steps": [], "reflection": []}
    clone = copy.copy(pipeline)
    clone.provider = provider = CachedProvider(pipeline.provider, cache_dir)

    if mode == "agentic":
        from .agentic import run_agentic

        answer = run_agentic(clone, question, trace)
    else:
        answer = None
        if mode in ("adaptive", "full"):
            trace["route"], trace["rule"] = route(question)
            if trace["route"] == OUT_OF_SCOPE:
                answer = refusal(clone, question, OUT_OF_SCOPE_TEXT, "out_of_scope")
        if answer is None:
            if mode in ("corrective", "full"):
                clone.retriever = CorrectiveRetriever(clone.retriever, question, clone.config, trace)
            if trace["route"] == "comparison":
                clone.retriever = ComparisonRetriever(clone.retriever, trace)
            reflective = mode in ("reflective", "full")
            answer = clone.answer(question, self_correct=True if reflective else None)
            if reflective and unsafe(answer):
                # Two things the loop can hand back: the UNVERIFIED draft when its call budget runs out, and a
                # citation to a re-retrieved block that the reader is never shown. Fail closed on both.
                tiers = sorted({b.source_tier for b in answer.context.blocks})
                answer.withheld_draft, answer.answer = answer.answer, clone.withheld_answer_text(tiers)
                answer.verification_outcome, answer.generated = "withheld", False
            if reflective and answer.generated:
                trace["reflection"] = reflect(question, answer)

    pipeline._correction_calls_used = clone._correction_calls_used   # the session budget stays shared
    trace["llm_calls"] = provider.calls
    trace["llm_calls_from_cache"] = provider.cache_hits
    trace["refused_before_model"] = provider.calls == 0 and answer.refused
    return answer, trace
