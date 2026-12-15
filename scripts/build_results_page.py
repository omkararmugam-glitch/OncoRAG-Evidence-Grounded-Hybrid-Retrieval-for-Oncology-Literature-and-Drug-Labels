"""Write web/public/results-data/results.json, the data behind the dashboard's Results page, from committed result files.

  python scripts/build_results_page.py

No figure is typed here: every cell is read from a result file and carries that file's path. The files are copied
next to the page so each number links to its source. Re-run after any of them changes; a test fails if stale.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "public" / "results-data"
R = "evaluation/results"
ARMS_MODES = ("classic", "adaptive", "corrective", "reflective", "full", "agentic")


def load(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def exists(path: str) -> bool:
    return (ROOT / path).exists()


def pct(k: int, n: int, wilson: list[float]) -> str:
    return f"{k}/{n} ({k / n * 100:.1f}%) [{wilson[0] * 100:.1f}, {wilson[1] * 100:.1f}]"


def rate(value: dict) -> str:
    return pct(value["k"], value["n"], value["wilson95"])


class Sources:
    def __init__(self) -> None:
        self.found: dict[str, dict] = {}

    def add(self, path: str, index_from: str | None = None) -> str:
        """Register a source file; `index_from` is a committed file that names the index of that run."""
        if path not in self.found:
            index = None
            if index_from and exists(index_from):
                match = re.search(r"\b[0-9a-f]{16}\b", (ROOT / index_from).read_text(encoding="utf-8"))
                index = match.group(0) if match else None
            date = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path], cwd=ROOT, capture_output=True,
                                  text=True, check=False).stdout.strip()
            self.found[path] = {"date": date or "not committed", "index_id": index or "not recorded",
                                "file": "sources/" + path.replace("/", "__")}
        return path


def table(title: str, note: str, columns: list[str], rows: list[tuple[str, list[tuple[str, str]]]]) -> dict:
    return {"title": title, "note": note, "columns": columns,
            "rows": [{"label": label, "cells": [{"text": text, "source": source} for text, source in cells]}
                     for label, cells in rows]}


def shipped(sources: Sources) -> list[dict]:
    summary = sources.add(f"{R}/v13_summary.json", f"{R}/v13_summary.json")
    rows, refusal = [], []
    for label, path in (("Held-out set", f"{R}/v13_heldout_scores.json"), ("Seen battery (re-run)", f"{R}/v13_rerun_scores.json")):
        sources.add(path, summary)
        data = load(path)
        rows.append((label, [(str(data["questions"]), path), (rate(data["overall_pass"]), path), (str(data["run_incomplete"]), path)]))
        absent = data["refusal_verified_absent"]
        for layer, key in (("Gate only", "gate_only_stopped_before_any_model_call"),
                           ("End to end", "refused_end_to_end_gate_or_model")):
            refusal.append((f"{layer}, {label.lower()}", [(rate(absent[key]), path)]))
    gate = load(summary)["gate_only_absent_live_index"]
    refusal.append(("Gate only, separate 30-question check on the live index", [(rate(gate), summary)]))
    return [
        table("Shipped pipeline (v1.3)", "Passed out of the answers the provider completed, 95% Wilson interval. One reader.",
              ["Set", "Questions", "Passed", "Run incomplete"], rows),
        table("Refusing questions about things the documents do not contain",
              "Two different layers, never summed: the relevance gate alone, and the whole system.", ["Measurement", "Refused"], refusal),
    ]


def self_correction(sources: Sources) -> dict:
    rows = []
    for label, name in (("Design set", "self_correction_ab"), ("Held-out, first measure", "self_correction_ab_heldout"),
                        ("Held-out, re-run after fixes", "self_correction_ab_heldout_rerun")):
        path = sources.add(f"{R}/{name}.json", f"{R}/{name}.json")
        rates = {r["label"]: r for r in load(path)["summary"]["rates"]}

        def cell(start: str) -> tuple[str, str]:
            r = next(v for k, v in rates.items() if k.startswith(start))
            return f"{r['successes']}/{r['n']} ({r['rate'] * 100:.1f}%) {r['ci_95']}", path

        rows.append((label, [cell("BEFORE: withheld"), cell("AFTER:  withheld"), cell("AFTER:  partially"), cell("false-correction")]))
    return table("Self-correction, before and after", "Each row is a separate run over its own stored answers.",
                 ["Run", "Withheld before", "Withheld after", "Partly withheld after", "False corrections"], rows)


def providers(sources: Sources) -> list[dict]:
    path = f"{R}/provider_comparison/summary.json"
    if not exists(path):
        return []
    sources.add(path, "evaluation/provider_comparison_plan.md")
    data, rows = load(path), []
    for name, label in (("heldout", "Held-out"), ("battery", "Seen battery")):
        for arm in ("gemini", "ollama"):
            a = data[name][arm]
            common, absent, fp = a["common"], a["absent"], a["false_premise"]
            rows.append((f"{label}: {arm}", [(f"{a['passed_common']}/{common}", path), (f"{a['absent_refused']}/{absent}", path),
                                             (f"{a['absent_refused_gate']}/{absent}", path),
                                             (f"{a['false_premise_accepted']}/{fp}", path), (str(a["provider_failed"]), path)]))
        c = data[name]["comparison"]
        rows.append((f"{label}: verdict", [(f"local won {c['won']}, lost {c['lost']}: {c['verdict']}", path)]
                     + [("", path)] * 4))
    note = ("Same retrieval, prompts, verifier and scorer; only the model differs. "
            + ("STOP conditions: " + "; ".join(data["stop_conditions"]) if data["stop_conditions"] else "No STOP condition."))
    return [table("Model comparison", note, ["Arm", "Passed", "Absent refused, end to end", "Absent refused, gate only",
                                             "False premise accepted", "Provider failed"], rows)]


def modes(sources: Sources) -> list[dict]:
    path = f"{R}/advanced_modes/summary.json"
    if not exists(path):
        return []
    sources.add(path, "evaluation/advanced_modes_plan.md")
    data, rows = load(path), []
    for arm in ARMS_MODES:
        cells = []
        for name in ("heldout", "battery"):
            a = data[name][arm]
            cells += [(f"{a['passed_common']}/{a['common']}", path), (f"{a['won']} / {a['lost']}", path),
                      (f"{a['absent_refused']}/{a['absent']}", path)]
        rows.append((arm, cells))
    return [table("Advanced modes, ablation", "Opt-in modes against classic. Won / lost are questions against classic.",
                  ["Mode", "Held-out passed", "Held-out won / lost", "Held-out absent refused", "Battery passed",
                   "Battery won / lost", "Battery absent refused"], rows)]


def reranker(sources: Sources) -> list[dict]:
    path = "evaluation/reranker/retrieval_results.json"
    if not exists(path):
        return []
    sources.add(path, f"{R}/v13_summary.json")
    data = load(path)
    rows = [(arm, [(f"{a['source_in_top5']}/{data['questions']} [{a['interval'][0] * 100:.1f}, {a['interval'][1] * 100:.1f}]", path),
                   (f"{a['mrr']:.3f}", path)]) for arm, a in data["arms"].items()]
    note = (f"Test half of the chunk-grounded questions. Top 5: won {data['top5']['won']}, lost {data['top5']['lost']} "
            f"({data['top5']['verdict']}); reciprocal rank: won {data['reciprocal_rank']['won']}, lost "
            f"{data['reciprocal_rank']['lost']} ({data['reciprocal_rank']['verdict']}).")
    return [table("Fine-tuned reranker, retrieval", note, ["Reranker", "Source chunk in top 5", "MRR"], rows)]


def gallery(sources: Sources) -> list[dict]:
    """Every answer that did not pass, with the chunks it cited."""
    runs = [("Shipped, held-out", "evaluation/v13_heldout_verdicts.json", f"{R}/v13_heldout_outputs"),
            ("Shipped, seen battery", "evaluation/v13_rerun_verdicts.json", f"{R}/v13_rerun_outputs")]
    for name in ("heldout", "battery"):
        runs.append((f"Local model, {name}", f"{R}/provider_comparison/verdicts/{name}_ollama.json",
                     f"{R}/provider_comparison/{name}/ollama"))
    found = []
    for run, verdict_file, outputs in runs:
        if not exists(verdict_file):
            continue
        sources.add(verdict_file)
        for v in load(verdict_file)["verdicts"]:
            record = f"{outputs}/{v['id']}.json"
            if v["verdict"] in ("pass", "run_incomplete", "excluded") or not exists(record):
                continue
            r = load(record)
            found.append({"run": run, "id": v["id"], "question": r["question"], "verdict": v["verdict"],
                          "reason": v.get("reason", ""), "withheld": r.get("verification_outcome") == "withheld",
                          "answer": r.get("withheld_draft") or r.get("answer") or "",
                          "chunks": [{k: c[k] for k in ("number", "title", "section", "text")} for c in r.get("cited_chunks", [])],
                          "source": verdict_file})
    return found


def build() -> dict:
    sources = Sources()
    tables = [*shipped(sources), *providers(sources), *modes(sources), *reranker(sources), self_correction(sources)]
    failures = gallery(sources)
    return {"tables": tables, "failures": failures, "sources": sources.found}


def main() -> int:
    data = build()
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "sources").mkdir(parents=True)
    for path, meta in data["sources"].items():
        shutil.copyfile(ROOT / path, OUT / meta["file"])
    (OUT / "results.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(data['tables'])} tables, {len(data['failures'])} failures, {len(data['sources'])} sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
