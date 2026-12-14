"""A bounded controller over a fixed set of actions, with a deterministic planner. No memory across questions.

Actions: search(tier, query), read_section(doc_id, section), decompose(question), verify(draft),
finish(verdict). At most 4 steps, at most 2 searches per tier, no action repeated with the same arguments.
An action that does not match the schema is rejected and never executed. Evidence only comes from the index:
`finish(answer)` hands the collected chunks to the ordinary pipeline, which gates, generates, verifies and
adds the notices exactly as in classic.

There is no model planner: the deterministic one is the only planner.
"""

from __future__ import annotations

import copy

from src.answer_verifier import verify_answer
from src.config import CONFIG
from src.context_builder import build_context
from src.decomposition import decompose_by_rule
from src.hybrid_retrieval import RetrievedChunk

from .grader import entities, grade, rewrite
from .router import COMPARISON, MULTI, OUT_OF_SCOPE, ComparisonRetriever, compared, route

TIERS = ("all", "clinical_reference", "patient_facing", "clinical_trials", "research_literature", "wikipedia_general")
SCHEMA = {"search": ("tier", "query"), "read_section": ("doc_id", "section"), "decompose": ("question",),
          "verify": ("draft",), "finish": ("verdict",)}
MAX_STEPS = 4
MAX_SEARCHES_PER_TIER = 2


class Rejected(ValueError):
    """An action that may not be executed."""


def validate(action, history: list, seen_docs: set[str]) -> None:
    if not isinstance(action, dict) or set(action) - {"action", "args", "reason"} or action.get("action") not in SCHEMA:
        raise Rejected(f"unknown or malformed action: {action!r}"[:200])
    name, args = action["action"], action.get("args")
    if not isinstance(args, dict) or set(args) != set(SCHEMA[name]) or not all(isinstance(v, str) and v for v in args.values()):
        raise Rejected(f"{name} needs string arguments {SCHEMA[name]}")
    if len(history) >= MAX_STEPS:
        raise Rejected("step limit reached")
    if any(h["action"] == name and h["args"] == args for h in history):
        raise Rejected("identical action repeated")
    if name == "search":
        if args["tier"] not in TIERS:
            raise Rejected(f"unknown tier {args['tier']!r}")
        if sum(1 for h in history if h["action"] == "search" and h["args"]["tier"] == args["tier"]) >= MAX_SEARCHES_PER_TIER:
            raise Rejected("search limit for this tier reached")
    if name == "read_section" and args["doc_id"] not in seen_docs:
        raise Rejected("only a document a search returned can be read")
    if name == "finish" and args["verdict"] not in ("answer", "refuse"):
        raise Rejected("finish takes answer or refuse")


class Evidence:
    """What the actions collected, served to the pipeline as if it were a retriever."""

    def __init__(self, inner, items: list):
        self.inner, self.items = inner, items

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def retrieve_hybrid(self, query, top_k=None, use_reranker=None, **kwargs):
        ranked = sorted(self.items, key=lambda i: -(i.rerank_score if i.rerank_score is not None else i.score))
        return ranked[: top_k or len(ranked)]


class Controller:
    def __init__(self, pipeline, question: str, trace: dict):
        self.pipeline, self.question, self.trace = pipeline, question, trace
        self.wanted = entities(question)
        self.history: list[dict] = []
        self.items: dict[str, object] = {}
        self.correct: list = []
        self.subquestions: list[str] = []

    def do(self, name: str, reason: str, **args) -> str:
        action = {"action": name, "args": args, "reason": reason}
        try:
            validate(action, self.history, {i.chunk.document_id for i in self.items.values()})
        except Rejected as exc:
            self.trace["steps"].append({**action, "observation": f"rejected: {exc}"})
            return "rejected"
        self.history.append(action)
        observation = getattr(self, f"_{name}")(**args) if name != "finish" else args["verdict"]
        self.trace["steps"].append({**action, "observation": observation})
        return observation

    def _search(self, tier: str, query: str) -> str:
        retriever = self.pipeline.retriever
        if self.trace["route"] == COMPARISON:
            retriever = ComparisonRetriever(retriever, {"steps": []})
        found = retriever.retrieve_hybrid(query, top_k=CONFIG.rerank_candidates)
        if tier != "all":
            found = [i for i in found if i.chunk.source_tier == tier]
        grades = []
        for item in found:
            g = grade(item.chunk, item.rerank_score, self.wanted, self.pipeline.config.pool_floor)
            grades.append(g)
            self.trace["grades"].append({"query": query, "chunk_id": item.chunk.chunk_id, "grade": g,
                                         "score": None if item.rerank_score is None else round(float(item.rerank_score), 3)})
            if g != "INCORRECT":
                self.items.setdefault(item.chunk.chunk_id, item)
            if g == "CORRECT":
                self.correct.append(item)
        return f"{len(found)} chunks: " + ", ".join(f"{grades.count(g)} {g}" for g in ("CORRECT", "AMBIGUOUS", "INCORRECT"))

    def _read_section(self, doc_id: str, section: str) -> str:
        parent = next(i for i in self.items.values() if i.chunk.document_id == doc_id and i.chunk.section == section)
        added = 0
        for chunk in self.pipeline.retriever.vector_index.chunks:
            if chunk.document_id == doc_id and chunk.section == section and chunk.chunk_id not in self.items:
                self.items[chunk.chunk_id] = RetrievedChunk(chunk=chunk, score=parent.score, method="read_section",
                                                            rerank_score=parent.rerank_score)
                added += 1
        return f"{added} more chunks of the section"

    def _decompose(self, question: str) -> str:
        self.subquestions = [s.query for s in decompose_by_rule(question).sub_questions]
        return f"{len(self.subquestions)} sub-questions"

    def _verify(self, draft: str) -> str:
        report = verify_answer(draft, build_context(list(self.items.values())).blocks, question=self.question)
        return "passed" if report.passed else f"{len(report.blocking)} blocking findings"

    def plan_and_run(self) -> str:
        """The deterministic planner. Returns 'answer' or 'refuse'."""
        kind, rule = route(self.question)
        self.trace["route"], self.trace["rule"] = kind, rule
        if kind == OUT_OF_SCOPE:
            return self.do("finish", "out of scope", verdict="refuse")
        if kind == MULTI and decompose_by_rule(self.question).is_multi_intent:
            self.do("decompose", "the router found several parts", question=self.question)
            for sub in self.subquestions[: MAX_STEPS - 2]:          # leave the last step for finish
                self.do("search", "one search per part", tier="all", query=sub)
        else:
            self.do("search", "compared: " + ", ".join(compared(self.question)) if kind == COMPARISON else "first search",
                    tier="all", query=self.question)
        if not self.correct and len(self.history) < MAX_STEPS - 1:
            better = rewrite(self.question)
            if better != self.question:
                self.trace["rewrites"].append({"from": self.question, "to": better})
                self.do("search", "no chunk graded CORRECT", tier="all", query=better)
        if not self.correct:
            return self.do("finish", "no CORRECT evidence after the searches", verdict="refuse")
        if len(self.history) < MAX_STEPS - 1:
            best = max(self.correct, key=lambda i: i.rerank_score or 0)
            self.do("read_section", "read the whole section of the best chunk",
                    doc_id=best.chunk.document_id, section=best.chunk.section or "")
        return self.do("finish", "evidence collected", verdict="answer")


def run_agentic(pipeline, question: str, trace: dict):
    from . import OUT_OF_SCOPE_TEXT, refusal

    controller = Controller(pipeline, question, trace)
    verdict = controller.plan_and_run()
    if verdict == "refuse" and trace["route"] == OUT_OF_SCOPE:
        return refusal(pipeline, question, OUT_OF_SCOPE_TEXT, "out_of_scope")
    final = copy.copy(pipeline)
    final.retriever = Evidence(pipeline.retriever, list(controller.items.values()) if verdict == "answer" else [])
    answer = final.answer(question)
    pipeline._correction_calls_used = final._correction_calls_used
    trace["steps"].append({"action": "verify", "args": {}, "reason": "the pipeline's own verifier, inside finish",
                           "observation": answer.verification_outcome})
    return answer
