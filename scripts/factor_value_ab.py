"""
A/B check for the FACTOR-VALUE RULE: same retrieval, old prompt vs new prompt.

    python scripts/factor_value_ab.py              # both arms, all questions
    python scripts/factor_value_ab.py --arm new    # the current prompt only

Two question sets, answering two different questions about one prompt change:

  MULTI_FACTOR   Does the rule stop wrong-value citations under factor headings?
                 Every citation under every factor heading is checked by
                 clinical_factors.check_factor_citations, and every answer and
                 cited block is saved for a human to read against the source.

  OVER_CORRECTION  Does the rule make the model drop content that DOES belong?
                 Single-factor and non-factor questions, where a too-strict
                 reading of "only the exact value" could discard a legitimate
                 passage (a "stages II and III" passage for a stage III question).

The OLD arm strips the rule back out of the three answer prompts at runtime, so
both arms see identical retrieval and differ ONLY in the rule. Temperature is
0.1, not 0, so some wording varies between arms regardless; that is why the
comparison is read, not diffed.

Writes evaluation/results/factor_value_ab.json.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import src.llm_provider as lp
import src.pipeline as pl
from src.clinical_factors import check_factor_citations
from src.config import CONFIG, configure_stdout
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import setup_logging

configure_stdout()
LOG_PATH = setup_logging()
OUT = CONFIG.project_root / "evaluation" / "results" / "factor_value_ab.json"

MULTI_FACTOR = [
    "Stage II HER2-positive breast cancer with no prior chemotherapy — what does the documentation say about treatment approaches?",
    "What does the documentation list for stage IV non-small cell lung cancer with an EGFR mutation that progressed after chemotherapy?",
    "What treatment approaches does PDQ describe for stage III colon cancer that is MSI-H?",
    "Metastatic melanoma with a BRAF V600E mutation and prior immunotherapy — what options does the summary describe?",
    "How is relapsed or refractory acute myeloid leukemia with a FLT3 mutation treated according to the documentation?",
    # Added for this check: each invites an ADJACENT value of one of its factors.
    "Hormone receptor-positive, HER2-negative stage I breast cancer — what treatment approaches does the documentation describe?",
    "What does PDQ list for stage IIIA non-small cell lung cancer with an ALK rearrangement?",
    "What treatment does the documentation describe for previously untreated stage IV Hodgkin lymphoma?",
]

OVER_CORRECTION = [
    "What are the symptoms of breast cancer?",
    "What biomarkers are tested for in colorectal cancer?",
    "What treatment options does PDQ list for stage III colon cancer?",
    "What targeted therapies are used for EGFR-mutated non-small cell lung cancer?",
    "How is relapsed Hodgkin lymphoma treated?",
    "What is the Gleason score in prostate cancer?",
    "How does cancer immunotherapy work?",
    "How is acute myeloid leukemia classified?",
]

_OLD_FACTOR_SENTENCE = (
    "Content about a different subtype (for example HER2-NEGATIVE disease under a "
    "HER2-POSITIVE heading) is never reported under the factor, not even with a caveat."
)
_NEW_FACTOR_SENTENCE = (
    "Content about a DIFFERENT VALUE of the same factor is governed by the "
    "FACTOR-VALUE RULE below: never cited under this factor's heading."
)


def old_prompts() -> dict[str, str]:
    """The three answer prompts exactly as they were before the rule."""
    out = {}
    for name in ("GROUNDED_SYSTEM_PROMPT", "MULTI_TIER_SYSTEM_PROMPT", "FACTOR_SYSTEM_PROMPT"):
        text = getattr(lp, name)
        assert lp.FACTOR_VALUE_RULE in text, name
        text = text.replace(lp.FACTOR_VALUE_RULE + "\n\n", "")
        text = text.replace(_NEW_FACTOR_SENTENCE, _OLD_FACTOR_SENTENCE)
        assert "FACTOR-VALUE RULE" not in text, name
        out[name] = text
    return out


def run(pipeline, question: str, prompts: dict[str, str] | None) -> dict:
    saved = {n: getattr(pl, n) for n in ("GROUNDED_SYSTEM_PROMPT", "MULTI_TIER_SYSTEM_PROMPT", "FACTOR_SYSTEM_PROMPT")}
    try:
        for name, text in (prompts or {}).items():
            setattr(pl, name, text)
        answer = pipeline.answer(question)
    finally:
        for name, text in saved.items():
            setattr(pl, name, text)
    d = answer.decomposition
    factors = d.factors if d else []
    check = check_factor_citations(answer.answer or "", answer.context.blocks, factors) \
        if d and d.is_factor_mode and answer.generated else None
    return {
        "mode": d.method if d else None,
        "generated": answer.generated,
        "error": answer.error,
        "answer": answer.answer,
        "blocks": [{"n": b.number, "document": b.document_id, "section": b.section,
                    "answers": b.sub_questions, "text": b.text} for b in answer.context.blocks],
        "factor_citation_check": check,
        "invalid_citations": answer.citations.invalid_numbers if answer.citations else None,
        "cited": sorted({getattr(c, "number", None) for c in answer.citations.cited}) if answer.citations else None,
        "disclaimers_added": answer.disclaimers_added,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="FACTOR-VALUE RULE A/B")
    parser.add_argument("--arm", choices=["both", "new"], default="both")
    parser.add_argument("--interval", type=float, default=8.0)
    args = parser.parse_args()

    pipeline = pl.RAGPipeline(retriever=HybridRetriever.load(CONFIG), config=CONFIG)
    pipeline.warm_up()
    arms = {"new": None} if args.arm == "new" else {"old": old_prompts(), "new": None}

    results = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "model": pipeline.provider.model, "multi_factor": [], "over_correction": []}
    for group, questions in (("multi_factor", MULTI_FACTOR), ("over_correction", OVER_CORRECTION)):
        for question in questions:
            row = {"question": question}
            for arm, prompts in arms.items():
                print(f"  [{group} {arm}] {question[:80]}", flush=True)
                row[arm] = run(pipeline, question, prompts)
                check = row[arm]["factor_citation_check"]
                if check is not None:
                    bad = [c for s in check["sections"] for c in s["citations"] if c["verdict"] != "ok"]
                    print(f"      factor-citation check: {'PASS' if check['passed'] else 'FAIL'} "
                          f"({len(bad)} flagged)", flush=True)
                time.sleep(args.interval)
            results[group].append(row)
            OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
