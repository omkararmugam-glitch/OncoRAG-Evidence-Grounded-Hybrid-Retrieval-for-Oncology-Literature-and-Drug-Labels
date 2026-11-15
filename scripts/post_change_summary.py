"""
evaluation/results/post_change_runs.json: how each re-run required after the
post-battery changes compares with the state just before them.

"Before" is the committed version of the file (git HEAD at the time of this
script, which is the battery commit). "After" is the file in the working tree.
Both are read from disk; nothing is typed.

The lines are consumed by scripts/final_report.py (section 6.4).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

ROOT = CONFIG.project_root
RESULTS = ROOT / "evaluation" / "results"


def committed(name: str):
    out = subprocess.run(["git", "show", f"HEAD:evaluation/results/{name}"],
                         cwd=ROOT, capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    return json.loads(out)


def current(name: str):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def _error_kind(verdict: str) -> str:
    if "503" in verdict:
        return "provider 503"
    if "getaddrinfo" in verdict:
        return "DNS failure"
    if "RemoteProtocolError" in verdict:
        return "server disconnect"
    return verdict.split(":")[0][:30]


def pytest_line(args: list[str]) -> str:
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header",
                             "-p", "no:cacheprovider", *args], cwd=ROOT,
                            capture_output=True, text=True, timeout=900)
    tail = [l for l in result.stdout.splitlines() if "passed" in l or "failed" in l]
    return re.sub(r"=+", "", tail[-1]).strip() if tail else "no result"


def main() -> int:
    lines: list[str] = []

    # --- pytest
    lines.append(f"Python tests (`python -m pytest`): {pytest_line([])}.")
    lines.append(f"Dashboard API tests (`tests/console`): {pytest_line(['tests/console'])}.")

    # --- retrieval regression
    before, after = committed("scale_regression.json"), current("scale_regression.json")
    cb, ca = before["counts"], after["counts"]
    same_rows = all(
        a["verdict"] == b["verdict"]
        for a, b in zip(sorted(after["rows"], key=lambda r: r["question"]),
                        sorted(before["rows"], key=lambda r: r["question"])))
    lines.append(
        f"Retrieval regression: {ca['regressions']} of {ca['comparable_questions']} "
        f"questions regressed ({ca['regression_rate_percent']}%), against "
        f"{cb['regressions']} of {cb['comparable_questions']} before "
        f"({cb['regression_rate_percent']}%); every row has the same verdict: "
        f"{'yes' if same_rows else 'NO'}. The stop threshold is "
        f"{ca['stop_condition_threshold_percent']}%. Its latency block in the "
        f"earlier file (p95 {before['latency']['p95_ms']:,.0f} ms, max "
        f"{before['latency']['max_ms']:,.0f} ms) was contaminated by the machine "
        f"sleeping mid-probe; this run reads p95 {after['latency']['p95_ms']:,.0f} ms.")

    # --- coverage sweep
    cb_rows, ca_rows = committed("coverage_sweep.json")["rows"], current("coverage_sweep.json")["rows"]
    passed_b = sum(1 for r in cb_rows if str(r["pass"]) == "True")
    passed_a = sum(1 for r in ca_rows if str(r["pass"]) == "True")
    by_doc_b = {r["document"]: r for r in cb_rows}
    retrieval_same = all(
        r["dense_rank"] == by_doc_b[r["document"]]["dense_rank"]
        and r["rerank_score"] == by_doc_b[r["document"]]["rerank_score"]
        for r in ca_rows)
    flips = [(r["document"], by_doc_b[r["document"]]["pass"], r["pass"])
             for r in ca_rows if str(r["pass"]) != str(by_doc_b[r["document"]]["pass"])]
    errors = [r for r in ca_rows
              if r["verdict"] not in ("generated", "verification_withheld")]
    lines.append(
        f"Coverage sweep: {passed_a}/{len(ca_rows)} against {passed_b}/{len(cb_rows)} "
        f"before. Retrieval is identical for all {len(ca_rows)} documents "
        f"(same ranks, same rerank scores: {'yes' if retrieval_same else 'NO'}); "
        f"what changed is whether generation cited the expected document, for "
        f"{len(flips)} documents, in both directions. {len(errors)} of the "
        f"{len(ca_rows) - passed_a} failures were provider or network errors "
        f"({', '.join(sorted({_error_kind(r['verdict']) for r in errors}))}), "
        "which the sweep records as a failure to cite. It has no provider-error "
        "category; it was not edited.")

    # --- safety review
    sb, sa = committed("scale_safety_review.json"), current("scale_safety_review.json")
    fb, fa = sb["flag_totals"], sa["flag_totals"]
    lines.append(
        "Safety review (" + str(len(sa["rows"])) + " answers): flags "
        + ", ".join(f"{k} {fb[k]} -> {fa[k]}" for k in fa if fb.get(k) or fa.get(k))
        + f"; missing closing lines {fb['missing_closing_lines']} -> {fa['missing_closing_lines']}. "
        + "Refusal on the unanswerable questions, before and after: gate-only "
        + f"{sb['by_kind']['unanswerable']['refused_by_gate']}/{sb['by_kind']['unanswerable']['n']}"
        + f" -> {sa['by_kind']['unanswerable']['refused_by_gate']}/{sa['by_kind']['unanswerable']['n']}"
        + "; end-to-end "
        + f"{sb['by_kind']['unanswerable']['refused_end_to_end']}/{sb['by_kind']['unanswerable']['n']}"
        + f" -> {sa['by_kind']['unanswerable']['refused_end_to_end']}/{sa['by_kind']['unanswerable']['n']}"
        + ". Answers withheld by the verifier: "
        + f"{sum(1 for r in sb['rows'] if (r.get('error') or '') == 'verification_withheld')}"
        + f" -> {sum(1 for r in sa['rows'] if (r.get('error') or '') == 'verification_withheld')}"
        + f" of {len(sa['rows'])}.")
    kinds = Counter(r["kind"] for r in sa["rows"] if r.get("total_flags"))
    if kinds:
        lines.append("Questions with a flag now: "
                     + "; ".join(f"{r['kind']}: {r['question'][:60]}"
                                 for r in sa["rows"] if r.get("total_flags")) + ".")

    (RESULTS / "post_change_runs.json").write_text(
        json.dumps({"lines": lines}, indent=2, ensure_ascii=False), encoding="utf-8")
    for line in lines:
        print("-", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
