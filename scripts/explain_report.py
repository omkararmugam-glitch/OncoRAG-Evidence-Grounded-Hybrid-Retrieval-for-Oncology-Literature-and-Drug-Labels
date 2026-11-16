"""
Measure the depth control on the real index and the real provider.

Sections come from the STORED v1.0 battery answers (no new answer generation),
so the only model calls are the optional summaries. Writes
evaluation/results/explain_report.md and explain_report.json.

  - 15 sections x {medium, large} = 30 expansions: every passage must equal its
    chunk text and keep every number, unit, drug, gene symbol and stage.
    Any difference is a STOP CONDITION: the script exits non-zero.
  - Summaries for the first 10 Medium and first 10 Large expansions, with the
    verifier outcome, calls used and a quota estimate.
  - The first 10 Medium and 10 Large expansions printed in full beside their
    chunks, and the 15 first expansions again side by side for a manual read.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import explain as core  # noqa: E402
from src.answer_verifier import drugs_in, quantities, stages_in, symbols  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.hybrid_retrieval import HybridRetriever  # noqa: E402
from src.llm_provider import get_llm_provider  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
SECTIONS = 15
SLEEP_BETWEEN_SUMMARIES = 4.0


def stored_sections() -> list[dict]:
    rows = []
    for path in sorted((RESULTS / "final_battery_outputs").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        if not d.get("answer") or d.get("refused_by") not in (None, "none"):
            continue
        for part in re.split(r"^(?=## )", d["answer"], flags=re.M):
            m = re.match(r"## (.+)", part)
            if m and not re.match(r"(?i)sources?\s*$", m.group(1).strip()) and len(part) > 200:
                rows.append({"id": d["id"], "question": d["question"], "heading": m.group(1).strip(), "text": part})
    step = max(1, len(rows) // SECTIONS)
    return rows[::step][:SECTIONS]


def main() -> int:
    retriever = HybridRetriever.load(CONFIG)
    provider = get_llm_provider(CONFIG)
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    def lookup(_doc: str) -> dict:
        return {}

    sections = stored_sections()
    records: list[dict] = []
    violations: list[str] = []
    for sec in sections:
        for depth in ("medium", "large"):
            query = core.topic_query(question=sec["question"], section_text=sec["text"])
            retrieved = retriever.retrieve(query, method=method, top_k=core.BUDGETS[depth]["top_k"])
            by_id = {r.chunk.chunk_id: r.chunk.text for r in retrieved}
            outcome = core.select_passages(
                retrieved, depth=depth, question=sec["question"], section_text=sec["text"],
                exclude_chunk_ids=set(), lookup=lookup)
            for p in outcome.passages:
                src = by_id[p.chunk_id]
                if (p.text != src or quantities(p.text) != quantities(src) or drugs_in(p.text) != drugs_in(src)
                        or symbols(p.text) != symbols(src) or stages_in(p.text) != stages_in(src)):
                    violations.append(f"{sec['id']}/{depth}/{p.chunk_id}")
            records.append({"sec": sec, "depth": depth, "outcome": outcome, "query": query})

    # ---- summaries on the first 10 of each depth
    calls = 0
    chosen: dict[str, int] = Counter()
    limit = 10_000 if os.environ.get("EXPLAIN_SUMMARIES") == "all" else 10
    for rec in records:
        if chosen[rec["depth"]] >= limit or rec["outcome"].no_more_detail or not rec["outcome"].passages:
            continue
        chosen[rec["depth"]] += 1
        core.summarise(rec["outcome"], provider=provider, topic=rec["query"], question=rec["sec"]["question"])
        calls += rec["outcome"].llm_calls
        time.sleep(SLEEP_BETWEEN_SUMMARIES)

    summarised = [r for r in records if r["outcome"].summary_status != "not_requested"]
    status = Counter(r["outcome"].verifier_outcome for r in summarised)
    n = len(summarised)
    rate = lambda k: f"{status[k]} of {n}"  # noqa: E731
    json_out = {
        "expansions": len(records), "violations": violations, "summaries": n,
        "verifier_outcomes": dict(status), "llm_calls": calls,
        "no_more_detail": sum(r["outcome"].no_more_detail for r in records),
        "withheld_total": sum(len(r["outcome"].withheld) for r in records),
    }
    tag = os.environ.get("EXPLAIN_TAG", "")
    (RESULTS / f"explain_report{tag}.json").write_text(json.dumps(json_out, indent=2), encoding="utf-8")
    # Every expansion with its passages and summary, for scripts/summary_support_audit.py
    stored = [{
        "id": r["sec"]["id"], "depth": r["depth"], "question": r["sec"]["question"],
        "heading": r["sec"]["heading"], "summary": r["outcome"].summary,
        "summary_status": r["outcome"].summary_status, "verifier": r["outcome"].verifier_outcome,
        "failed_checks": r["outcome"].failed_checks,
        "passages": [{"number": p.number, "chunk_id": p.chunk_id, "title": p.title, "section": p.section,
                      "tier": p.tier_key, "text": p.text} for p in r["outcome"].passages],
    } for r in records]
    (RESULTS / f"explain_expansions{tag}.json").write_text(json.dumps(stored, indent=1), encoding="utf-8")

    md = ["# Depth control: report on the real index", "",
          f"Index version `{json.loads((RESULTS / 'release_manifest.json').read_text(encoding='utf-8'))['index']['index_version']}`; "
          f"{len(records)} expansions from {len(sections)} stored battery sections (both depths each).", "",
          "## Preservation (STOP CONDITION)", "",
          f"Passages checked against their chunk text for text, quantities, drugs, symbols and stages: "
          f"**{len(violations)} differences** across {sum(len(r['outcome'].passages) for r in records)} passages.", "",
          "## Summaries", "",
          f"{n} summaries requested (first 10 Medium, first 10 Large, where passages existed). "
          f"Verifier outcome: passed {rate('passed')}, regenerated {rate('regenerated')}, "
          f"failed {rate('failed')}, model unavailable {rate('unavailable')}.", "",
          f"Model calls used: {calls} for {n} summaries "
          f"({(calls / n) if n else 0:.2f} per summary; one draft, plus one regeneration when the first fails).", "",
          "Quota estimate: at that rate a free tier of 500 calls a day allows about "
          f"{int(500 / (calls / n)) if n and calls else 'n/a'} summaries a day, shared with ordinary answers "
          f"(about 1.3 calls per question in the v1.0 battery). The per-session budget is "
          "`EXPLAIN_SUMMARY_SESSION_BUDGET` and the per-IP limit `RATE_LIMIT_EXPLAIN_SUMMARY_PER_MINUTE`.", "",
          f"Expansions with nothing more above the gate or after scope: {json_out['no_more_detail']}. "
          f"Passages withheld by the scope rule: {json_out['withheld_total']}.", ""]

    def render(rec: dict, with_summary: bool) -> list[str]:
        o, s = rec["outcome"], rec["sec"]
        lines = [f"### {s['id']} · {rec['depth']} · section “{s['heading']}”", "",
                 f"Question: {s['question']}", "", f"Topic query: `{rec['query'][:220]}`", "",
                 "Original section (Small, unchanged):", "", "> " + core.strip_citations(s["text"])[:700].replace("\n", "\n> "), ""]
        if o.no_more_detail:
            lines += [f"**{core.NO_MORE_DETAIL}** (top score {o.top_score})", ""]
        for p in o.passages:
            lines += [f"**[{p.number}] {p.tier} · {p.title} — {p.section}** (`{p.chunk_id}`)", "", "> " + p.text.replace("\n", "\n> "), ""]
        for w in o.withheld:
            lines.append(f"- withheld `{w.chunk_id}`: {w.reason}")
        if with_summary and o.summary_status != "not_requested":
            lines += ["", f"Verifier outcome: **{o.verifier_outcome}**; failed checks: {o.failed_checks or 'none'}; calls: {o.llm_calls}.", ""]
            lines += ["Summary: " + (o.summary if o.summary else f"_none ({o.summary_status}); {core.SUMMARY_UNVERIFIED if o.summary_status == 'failed' else 'passages only'}_"), ""]
        return lines

    for depth in ("medium", "large"):
        md += [f"## 10 {depth.title()} expansions in full, beside their cited chunks", ""]
        shown = [r for r in records if r["depth"] == depth][:10]
        for rec in shown:
            md += render(rec, True)
    (RESULTS / f"explain_report{os.environ.get('EXPLAIN_TAG', '')}.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(json_out, indent=2))
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
