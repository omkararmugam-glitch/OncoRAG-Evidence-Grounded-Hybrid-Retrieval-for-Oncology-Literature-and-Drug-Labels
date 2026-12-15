"""
Interactive terminal demo.

    python scripts/query.py                    # interactive loop
    python scripts/query.py "your question"    # single question, then exit

Type a question, get a grounded answer with Direct Answer / Explanation /
Practical Example / Sources, plus the retrieval trace behind it.

Commands inside the loop:
    :sources     toggle the retrieval trace (on by default)
    :context     print the exact context block sent to the model
    :models      list the model names this API key can use (Gemini)
    :config      show the active configuration
    :help        list commands
    :quit / :q   exit  (Ctrl-C and Ctrl-D also work)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import orchestrator  # noqa: E402
from rag.orchestrator.numpy_index import load_retriever  # noqa: E402
from src.citations import format_source_list
from src.config import CONFIG, configure_stdout
from src.answer_status import unverified_reason
from src.llm_provider import EXPERIMENTAL_PROVIDERS, SELECTABLE_PROVIDERS, provider_by_name
from src.logging_config import setup_logging
from src.pipeline import RAGAnswer, RAGPipeline

WIDTH = 78

# Windows consoles default to cp1252 and cannot print the characters an LLM
# emits (superscripts, en dashes, curly quotes). Do this before any output.
configure_stdout()
# Console (stderr, LOG_LEVEL, default INFO) + rotating file in logs/.
LOG_PATH = setup_logging()


def rule(char: str = "=") -> str:
    return char * WIDTH


def print_banner(pipeline: RAGPipeline) -> None:
    print()
    print(rule())
    print("  DomainRAG - Cross-Domain Hybrid Search Knowledge Engine")
    print("  vector (FAISS) + BM25 -> RRF fusion -> cross-encoder rerank -> LLM")
    print(rule())
    print(pipeline.describe())
    print(rule())
    if not pipeline.provider.is_available() or pipeline.provider.name == "none":
        print()
        print("  NOTE: no LLM API key configured.")
        print("  Running in RETRIEVAL-ONLY mode: you will still see the ranked,")
        print("  reranked, cited passages - just no generated prose answer.")
        print("  Set GEMINI_API_KEY in .env to enable it (free tier available at")
        print("  https://aistudio.google.com/apikey). ANTHROPIC_API_KEY and")
        print("  OPENAI_API_KEY also work.")
        print(rule())
    print()
    print("  Ask a question. Type :help for commands, :quit to exit.")
    print()


def print_retrieval_trace(answer: RAGAnswer) -> None:
    """Show how each passage surfaced: dense rank, BM25 rank, RRF, rerank."""
    print()
    print(rule("-"))
    print("  RETRIEVAL TRACE")
    print(rule("-"))
    print(
        f"  {'#':<3} {'VEC':>5} {'BM25':>6} {'RRF':>7} {'RERANK':>8}  SOURCE"
    )
    print(f"  {'-' * 3} {'-' * 5} {'-' * 6} {'-' * 7} {'-' * 8}  {'-' * 40}")

    for position, item in enumerate(answer.retrieved, start=1):
        ranks = item.ranks or {}
        vec = f"r{ranks['vector']}" if "vector" in ranks else "-"
        bm25 = f"r{ranks['bm25']}" if "bm25" in ranks else "-"
        rrf = f"{item.rrf_score:.4f}" if item.rrf_score is not None else "-"
        rerank = f"{item.rerank_score:+.2f}" if item.rerank_score is not None else "-"
        label = f"{item.chunk.title} - {item.chunk.section}"
        if len(label) > 40:
            label = label[:37] + "..."
        print(f"  {position:<3} {vec:>5} {bm25:>6} {rrf:>7} {rerank:>8}  {label}")

    print()
    print(
        f"  method: {answer.retrieved[0].method if answer.retrieved else 'n/a'}   "
        f"blocks in context: {len(answer.context.blocks)}   "
        f"near-duplicates dropped: {answer.context.dropped_duplicates}"
    )
    print(
        f"  retrieval: {answer.retrieval_ms:.0f} ms    "
        f"generation: {answer.generation_ms:.0f} ms"
    )
    print("  (VEC/BM25 = rank in each retriever's own list; '-' = not returned by it)")


def draft_reason(answer: RAGAnswer) -> str | None:
    """Same rule as the API's `unverified_reason`; it only reads the outcome and the citations."""
    return unverified_reason(
        generated=answer.generated, outcome=answer.verification_outcome,
        blocking=(answer.verification or {}).get("blocking"), answer_text=answer.answer or "",
        shown_numbers={b.number for b in (answer.context.blocks if answer.context else [])})


def print_answer(answer: RAGAnswer, show_trace: bool) -> None:
    print()
    print(rule())
    print(f"  QUESTION: {answer.question}")
    print(rule())

    if answer.generated:
        print()
        reason = draft_reason(answer)
        if reason:
            print(rule("!"))
            print(f"  UNVERIFIED DRAFT: {reason}")
            print("  Do not read the text below as checked against its sources.")
            print(rule("!"))
        print(answer.answer)
        print()

        if answer.was_decomposed:
            print(rule("-"))
            print(f"  QUERY DECOMPOSITION  ({answer.decomposition.method}, "
                  f"{len(answer.sub_retrievals)} retrieval passes + 1 whole-question gate)")
            print(rule("-"))
            for sub in answer.sub_retrievals:
                top = f"{sub.top_score:+.2f}" if sub.top_score is not None else "  n/a"
                state = "gated out" if sub.gated_out else f"{len(sub.selected)} chunk(s)"
                print(f"  {sub.sub_question.index + 1}. {sub.sub_question.text}")
                if sub.sub_question.anchor:
                    print(f"       retrieved as: {sub.sub_question.query}")
                print(f"       top {top}   {state}")
            print()

        if answer.sections_included:
            print(rule("-"))
            print("  TIER SELECTION")
            print(rule("-"))
            print(f"  sections_included: {answer.sections_included}")
            for tier, score in sorted(
                answer.tier_scores.items(), key=lambda kv: kv[1], reverse=True
            ):
                state = "REJECTED" if tier in answer.rejected_tiers else "included"
                print(f"    {tier:<22} best score {score:+7.2f}   {state}")
            print()

        report = answer.citations
        if report is not None:
            print(rule("-"))
            print("  CITATION CHECK")
            print(rule("-"))
            if report.cited:
                print(f"  Verified citations ({len(report.cited)}):")
                for citation in report.cited:
                    print(f"    {citation.format()}")
            else:
                print("  The answer contained no [n] citations.")

            if report.invalid_numbers:
                # A cited block number that was never in the context. This is
                # the hallucinated-citation case the project exists to catch.
                print()
                print(
                    "  WARNING - hallucinated citation(s): "
                    f"{report.invalid_numbers} do not exist in the retrieved context."
                )
            if report.uncited_blocks:
                numbers = [block.number for block in report.uncited_blocks]
                print(f"  Retrieved but not cited: {numbers}")

    else:
        print()
        # Deliberate refusals - nothing was retrievable, or the relevance gate
        # declined in code. Both already carry a written answer, so print it.
        # Only a genuine generation FAILURE falls through to the evidence dump.
        if answer.error in {"no_results", "relevance_gate"}:
            print(answer.answer)
            if answer.error == "relevance_gate":
                print()
                print(rule("-"))
                print("  RELEVANCE GATE")
                print(rule("-"))
                print(f"  Refused in code before any LLM call.")
                print(f"  Best rerank score: {answer.gate_score:+.2f}")
                if answer.rejected_tiers:
                    print("  Tiers rejected:")
                    for tier, score in sorted(
                        answer.rejected_tiers.items(), key=lambda kv: kv[1], reverse=True
                    ):
                        print(f"    {tier:<22} best score {score:+7.2f}")
                print("  sections_included: []")
        else:
            print("  [ANSWER GENERATION UNAVAILABLE]")
            print(f"  Reason: {answer.error}")
            print()
            print("  Showing the retrieved evidence instead. The retrieval stack")
            print("  (vector + BM25 + RRF + reranking) ran normally.")
            print()
            print(rule("-"))
            print("  TOP RETRIEVED PASSAGES")
            print(rule("-"))
            for block in answer.context.blocks:
                print()
                print(f"  [{block.number}] {block.title} - {block.section}")
                print(f"      tier: {block.source_tier}   score: {block.score:.4f}")
                print(f"      file: {block.doc_path}")
                body = block.text.strip().replace("\n", "\n      ")
                print(f"      {body[:700]}{'...' if len(body) > 700 else ''}")
            print()
            print(rule("-"))
            print("  SOURCES")
            print(rule("-"))
            print(format_source_list(answer.context.blocks))

    if show_trace and answer.retrieved:
        print_retrieval_trace(answer)

    print()
    print(rule())
    print()


def ask(pipeline: RAGPipeline, question: str, mode: str) -> RAGAnswer:
    """classic is pipeline.answer; any other mode also prints what it did."""
    answer, trace = orchestrator.run(pipeline, question, mode)
    if trace:
        grades = [g["grade"] for g in trace["grades"]]
        print(f"\n  MODE {mode}  route={trace['route']} ({trace['rule']})  model calls={trace['llm_calls']}")
        if grades:
            print("  grades: " + ", ".join(f"{grades.count(g)} {g}" for g in ("CORRECT", "AMBIGUOUS", "INCORRECT")))
        for r in trace["rewrites"]:
            print(f"  rewrite: {r['to']}")
        for s in trace["steps"]:
            print(f"  step: {s['action']} -> {s.get('observation', s.get('query', ''))}")
    return answer


def print_help() -> None:
    print()
    print("  Commands:")
    print("    :sources   toggle the retrieval trace table")
    print("    :context   print the exact context sent to the LLM for the last question")
    print("    :models    list the model names this API key can actually use (Gemini)")
    print("    :config    show active configuration")
    print("    :help      this message")
    print("    :quit, :q  exit")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask the knowledge base")
    # The local model is not even a choice until it is asked for: it measured worse than Gemini.
    allow = "--allow-experimental" in sys.argv[1:]
    parser.add_argument("--allow-experimental", action="store_true",
                        help="also accept experimental, NOT RECOMMENDED providers (the local model, ollama); "
                             "see evaluation/results/PROVIDER_COMPARISON.md")
    parser.add_argument("--provider", choices=SELECTABLE_PROVIDERS + (EXPERIMENTAL_PROVIDERS if allow else ()), default=None,
                        help="answer with this model; default is LLM_PROVIDER")
    parser.add_argument("--mode", choices=orchestrator.API_MODES, default="classic",
                        help="classic (default) is the shipped pipeline; the others are experimental")
    parser.add_argument("question", nargs="*")
    args = parser.parse_args()
    if args.allow_experimental:
        os.environ["ALLOW_EXPERIMENTAL"] = "1"
    print("\n  Loading DomainRAG (indexes + models)...")
    try:
        provider = provider_by_name(args.provider, CONFIG) if args.provider else None
        pipeline = RAGPipeline(retriever=load_retriever(CONFIG), provider=provider, config=CONFIG)   # retriever None unless FAISS is blocked
    except FileNotFoundError as exc:
        print(f"\n  ERROR: {exc}")
        return 1
    except RuntimeError as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    pipeline.warm_up()

    # Single-shot mode: `python scripts/query.py [--mode agentic] "how do I ..."`
    if args.question:
        question = " ".join(args.question).strip()
        print_answer(ask(pipeline, question, args.mode), show_trace=True)
        return 0

    print_banner(pipeline)

    show_trace = True
    last_answer: RAGAnswer | None = None

    while True:
        try:
            question = input("  > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Bye.\n")
            return 0

        if not question:
            continue

        lowered = question.lower()
        if lowered in {":quit", ":q", "quit", "exit"}:
            print("\n  Bye.\n")
            return 0
        if lowered == ":help":
            print_help()
            continue
        if lowered == ":sources":
            show_trace = not show_trace
            print(f"  Retrieval trace: {'ON' if show_trace else 'OFF'}\n")
            continue
        if lowered == ":models":
            # Gemini model names change between generations and availability is
            # account-dependent, so ask the API rather than guessing.
            lister = getattr(pipeline.provider, "list_models", None)
            if lister is None:
                print(
                    f"  Provider {pipeline.provider.name!r} does not support "
                    "model listing.\n"
                )
                continue
            try:
                names = lister()
                print(f"\n  Models available to this API key ({len(names)}):")
                for name in names:
                    marker = "  <-- current GEMINI_MODEL" if name == pipeline.provider.model else ""
                    print(f"    {name}{marker}")
                print()
            except Exception as exc:
                print(f"  Could not list models: {type(exc).__name__}: {exc}\n")
            continue
        if lowered == ":config":
            print()
            print(CONFIG.describe())
            print(pipeline.describe())
            print()
            continue
        if lowered == ":context":
            if last_answer is None:
                print("  Ask a question first.\n")
            else:
                print()
                print(rule("-"))
                print("  CONTEXT SENT TO THE MODEL")
                print(rule("-"))
                print(last_answer.context.text)
                print()
            continue

        try:
            last_answer = ask(pipeline, question, args.mode)
            print_answer(last_answer, show_trace)
        except KeyboardInterrupt:
            print("\n  (interrupted)\n")
        except Exception as exc:  # keep the demo alive on any single bad query
            print(f"\n  ERROR while answering: {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
