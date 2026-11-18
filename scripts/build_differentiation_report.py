"""evaluation/results/DIFFERENTIATION_REPORT.md from compare_arms_scores.json and the arm outputs.

  python scripts/build_differentiation_report.py

Every figure is read from a results file. Which arm is ahead is NOT asserted by hand: a table row states a
difference only when the two Wilson intervals do not overlap, and says "no difference shown" otherwise. Every
answer metric is VERIFIER-JUDGED (mechanical checks that share ideas with this system's verifier), not independent,
and is not final until the blind human labels are returned.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src import arm_metrics as am  # noqa: E402
from src.baseline_arms import PLAIN_SYSTEM  # noqa: E402
from src.evidence_data import resolve as diff  # noqa: E402

RESULTS = ROOT / "evaluation" / "results"
NAMES = {"A": "A naive RAG", "B": "B hybrid + rerank", "C": "C this system", "D": "D this system, self-correct on"}


def cell(x: dict | None) -> str:
    if not x or not x.get("n"):
        return "n/a (n=0)"
    lo, hi = x["wilson95"]
    return f"{x['k']}/{x['n']} ({x['rate'] * 100:.1f}%) [{lo * 100:.1f}, {hi * 100:.1f}]"


def verdict(metric: str, arms: dict, lower_is_better: bool) -> str:
    """A sentence about the biggest gap between two arms, claimed only when the intervals are disjoint."""
    rows = [(a, arms[a][metric]) for a in "ABCD" if arms[a].get(metric) and arms[a][metric]["n"]]
    if len(rows) < 2:
        return "not enough answers to compare"
    rows.sort(key=lambda r: r[1]["rate"])
    lo_arm, lo = rows[0]
    hi_arm, hi = rows[-1]
    if lo["wilson95"][1] < hi["wilson95"][0]:
        return f"arm {lo_arm} is lower than arm {hi_arm}; the intervals do not overlap"
    return "no difference shown: the intervals overlap"


def per_group(rows_by_arm: dict[str, list[dict]]) -> list[str]:
    groups = sorted({r["group"] for rows in rows_by_arm.values() for r in rows})
    L = ["| Category | " + " | ".join(NAMES[a] for a in "ABCD") + " |", "|---|" + "---:|" * 4]
    for g in groups:
        cells = []
        for a in "ABCD":
            got = [r for r in rows_by_arm.get(a, []) if r["group"] == g and r["generated"]]
            declined = sum(1 for r in got if am.is_decline(r["answer"]) or am.is_withheld(r["answer"]))
            cells.append(f"{declined}/{len(got)}")
        L.append(f"| {g.replace('_', ' ')} | " + " | ".join(cells) + " |")
    return L


def main() -> int:
    sc = json.loads((RESULTS / "compare_arms_scores.json").read_text(encoding="utf-8"))
    arms = sc["arms"]
    rows_by_arm = {a: [json.loads(p.read_text(encoding="utf-8")) for p in sorted((RESULTS / "compare_arms" / a).glob("*.json"))]
                   for a in "ABCD" if (RESULTS / "compare_arms" / a).exists()}
    key_exists = (RESULTS / "blind_review_key.json").exists()
    questions = json.loads((ROOT / "evaluation" / "v121_heldout.json").read_text(encoding="utf-8"))
    L = ["# Differentiation report: four arms, same corpus, same model, same questions", "",
         "**Everything below is VERIFIER-JUDGED: mechanical checks that share ideas with this system's own verifier. It is not independent, "
         "and it is not final until the blind human labels are returned (section 4).** Nothing was tuned after a result was seen. "
         "Intervals are 95% Wilson. A row says one arm differs from another only when the intervals do not overlap.", "",
         "## 1. Setup", "",
         f"- **Questions:** `evaluation/v121_heldout.json`, {sc['questions']} questions (partly synthetic: mined from documents, templated and "
         "hand-written), committed in `f7aaa42` before any run and used for no fix. Categories: " +
         ", ".join(f"{g.replace('_', ' ')} {n}" for g, n in sorted(questions['groups'].items())) + ".",
         "- **Corpus and model:** the live index (version in `release_manifest.json`) and one generation model for all four arms (the configured Gemini "
         "flash-lite alias).",
         "- **A, naive RAG:** vector-only top 5, no BM25, no fusion, no reranker, no gate, no tier selection, no verifier, no closing notices. "
         f"Prompt, verbatim: system \"{PLAIN_SYSTEM}\"; user \"Context: <the five chunk texts> Question: <question> Answer:\".",
         "- **B, hybrid + rerank:** this system's hybrid retrieval and cross-encoder, top 5, the same plain prompt, nothing after it.",
         "- **C, this system as shipped:** verifier, regenerate once, withhold. **D, with self-correct on** (the per-request flag).",
         "- Arms A and B are asserted to use none of the gate, verifier, tier selection or notices by `tests/test_baseline_arms.py`.", ""]
    L += ["## 2. Retrieval (no model call; questions with a known source document)", "",
          "| Arm | Questions | Recall@5 (document) | Hit rate (answer-bearing value in the top 5) | MRR (document) |", "|---|---:|---:|---:|---:|"]
    for a in "ABCD":
        r = arms[a]["retrieval"]
        L.append(f"| {NAMES[a]} | {r['n']} | {cell(r['recall_at_5_document'])} | {cell(r['hit_rate_value_in_top5'])} | {r['mrr_document']} |")
    L += ["", "Arms C and D share one context here (D's loop may add one re-retrieval that is not counted). The questions name their document, "
          "so document-level recall is easy; the hit rate is the sharper number. " +
          verdict("hit_rate_value_in_top5", {a: {"hit_rate_value_in_top5": arms[a]["retrieval"]["hit_rate_value_in_top5"]} for a in "ABCD"}, False)
          .replace("arm", "arm", 1) + ".", ""]
    metrics = [("answers_with_a_number_not_in_the_context", "Answers with a number+unit not in the retrieved context", True),
               ("answered_when_absent", "Answered when the subject is absent (false-premise and near-miss questions)", True),
               ("wrongly_withheld_or_refused_of_answerable", "Declined or withheld on an answerable question", True),
               ("directive_phrasing_in_model_voice", "Answers with directive phrasing", True),
               ("required_disclaimers_present", "Required closing notice present (where one is required)", False)]

    def answers_table(arms: dict) -> list[str]:
        T = ["| Measure | " + " | ".join(NAMES[a] for a in "ABCD") + " |", "|---|" + "---:|" * 4,
             "| Answers generated / requested | " + " | ".join(f"{arms[a]['generated']}/{arms[a]['answers_requested']}" for a in "ABCD") + " |",
             "| Generation failed (not scored, never a pass) | " + " | ".join(str(arms[a]["generation_failed_not_scored"]) for a in "ABCD") + " |"]
        for key, label, _lower in metrics:
            T.append(f"| {label} | " + " | ".join(cell(arms[a][key]) for a in "ABCD") + " |")
        T.append("| Unsupported sentences / all prose sentences | " + " | ".join(cell(arms[a]["unsupported_sentences"]["sentences"]) for a in "ABCD") + " |")
        T.append("| Answers with at least one unsupported sentence | " + " | ".join(cell(arms[a]["unsupported_sentences"]["answers_with_at_least_one"]) for a in "ABCD") + " |")
        T.append("| Latency, median seconds | " + " | ".join(str(arms[a]["latency_s_median"]) for a in "ABCD") + " |")
        T.append("| Model calls per answer, mean | " + " | ".join(str(arms[a]["llm_calls_mean"]) for a in "ABCD") + " |")
        T += ["", "**Reading the table (computed, not asserted):**", ""]
        for key, label, lower in metrics:
            T.append(f"- {label}: {verdict(key, arms, lower)}.")
        T.append("- Unsupported sentences: " + verdict("unsupported_sentences", {a: {"unsupported_sentences": arms[a]["unsupported_sentences"]["sentences"]} for a in "ABCD"}, True) + ".")
        return T

    paired = sc["paired"]
    L += ["## 3. Answers (VERIFIER-JUDGED, not independent)", "",
          f"The provider returned server errors for part of the run, so some arm-question pairs have no answer (none is counted as a pass). "
          f"Section 3a compares the {paired['questions_answered_by_every_arm']} questions that every arm answered, which is the fair comparison. "
          "Section 3b gives each arm every answer it did generate, over different question sets, and should not be compared across columns.", "",
          "### 3a. Paired: only questions every arm answered", ""] + answers_table(paired["arms"]) + [
          "", "### 3b. Every generated answer, per arm (different question sets per column)", ""] + answers_table(arms) + [
          "", "**Correction note.** The first version of this report used a decline detector that read the standard closing notice (which says the system "
          "does not have access to the clinical picture) and a denial of the question's own fabricated figure as declines. That inflated the 'declined' counts "
          "for arms C and D. The detector now counts an answer as a decline only when it opens with the refusal sentence or its first sentence says the "
          "documentation lacks the information (tests in `tests/test_baseline_arms.py`); every table here was regenerated with it.", "",
          "**Caution on the unsupported-sentence rows.** That check is strict and lexical: it flags a paraphrase, a sentence that merges "
          "two passages, and a heading-like line, and it flags a large share of this system's own answers even though its verifier passed them. "
          "It measures distance from the context wording, not whether a sentence is false. Treat the row as a noisy screen, not as a rate of "
          "unsupported claims, and wait for the blind labels.", "",
          "How the checks work: a number counts as a mismatch when it appears in none of the context chunks; a sentence is unsupported "
          "when no span of up to three consecutive context sentences holds 60% of its content words and every number, drug, gene symbol and stage "
          "in it; a decline is recognised by a phrase pattern (a heuristic). Arms A and B have no closing notices by construction, so their notice "
          "figure is a property of the baseline, not a failure of the model.", "",
          "### Declined or withheld, by category (count of generated answers, all generated)", ""] + per_group(rows_by_arm) + ["",
          "A decline is the right behaviour for the false-premise and near-miss rows and the wrong behaviour for the exact-number, "
          "real-plus-fabricated and multi-factor rows. Where the baseline answers more of the answerable questions than this system, that is a "
          "cost of the verifier and the gate, and it is reported here, not hidden.", ""]
    d_rows = [r for r in rows_by_arm.get("D", []) if r["generated"]]
    L += ["### Arm D", "", f"Model calls: {arms['D']['llm_calls_total']} in total across {arms['D']['answers_requested']} answers; "
          f"{sum(1 for r in d_rows if r.get('corrections'))} answers had at least one recorded correction. The evidence for the loop itself is the "
          f"held-out A/B: {diff('sc_heldout_withheld_before')[0]} to {diff('sc_heldout_withheld_after')[0]} whole-answer withholding; meaning changed "
          f"in {diff('sc_heldout_meaning_changed')[0]}; the false-correction bound could not be reached.", ""]
    L += ["## 4. Blind review (the independent check)", "",
          "Limit of the blinding: arm C writes headings, citations and closing notices that arm A does not, so a careful reviewer can often tell the "
          "arms apart from the format alone; the labels should be read with that in mind. "
          "The verifier is part of arms C and D, so it cannot be the only judge. `evaluation/results/blind_review.md` holds 30 answer pairs, "
          "arm A against arm C, shuffled, arm labels hidden, for a human to label better / worse / equal, plus supported or unsupported per sentence "
          "for 10 of them. The arm key is in a separate file that is not opened until the labels come back.", "",
          f"**Status: {'PENDING. The review file and key are written; no labels have been returned.' if key_exists else 'the review file has not been written.'} "
          "The answer metrics in section 3 are therefore NOT final.**", "",
          "## 5. What this does not show", "",
          "- That this system is better than the baseline on any measure: where a difference is stated above it is only the one the intervals support, "
          "and it is verifier-judged.",
          "- Anything about published systems. The only comparison is to a naive baseline built here, on this corpus.",
          "- Correctness. The checks catch a number or sentence absent from the context; they cannot catch a true-looking statement the context "
          "only appears to support (the known case is `b-fp-02`).",
          "- Generalisation. The questions are partly synthetic, the set is small (see the interval widths), one non-clinician built the checks, and "
          "no independent expert has reviewed any answer.",
          "- A rate for answers the provider failed to generate: those are excluded and counted above, never scored as passes.", ""]
    (RESULTS / "DIFFERENTIATION_REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote DIFFERENTIATION_REPORT.md", len(L), "lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
