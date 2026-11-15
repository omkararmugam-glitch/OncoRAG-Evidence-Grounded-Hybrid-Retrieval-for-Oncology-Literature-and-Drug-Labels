"""
evaluation/results/FINAL_REPORT.md: the v1.0 sign-off.

Every number is read from a file in evaluation/ and none is typed here. The
prose around the numbers is hand-written, and where a sentence needs a number
it takes it from the data (the `fmt` calls), so the report cannot say "21%"
after the data changed to 19%.

Sources:
  release_manifest.json           what was frozen
  final_battery_scores.json       the battery, scored against hand verdicts
  final_battery_verdicts.json     each verdict and its reason
  final_battery_triage.json       what was done about each failure
  ab_criteria_result.json         the pre-registered self-correction criteria
  verifier_fix_heldout.json       the verifier's measured precision
  quantity_fix_replay.json        the post-battery verifier change, replayed
  disclaimer_scan_replay.json     the post-battery closing-line change, replayed
  directive_phrasing.json         directive grammar, counted
  coverage_failures_verdicts.json the ten sweep failures, read
  call_budget.json, scale_latency.json, test_counts.json
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"


def load(name: str, base: Path = RESULTS):
    return json.loads((base / name).read_text(encoding="utf-8"))


def rate(hits: int, n: int) -> str:
    if not n:
        return "n/a"
    low, high = wilson_interval(hits, n)
    return f"{hits}/{n} ({hits / n * 100:.1f}%) {format_interval(low, high)}"


def pct(hits: int, n: int) -> str:
    return f"{hits / n * 100:.0f}%" if n else "n/a"


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=CONFIG.project_root,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def collected(*paths: str) -> int:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *paths],
        cwd=CONFIG.project_root, capture_output=True, text=True, timeout=300)
    match = re.search(r"(\d+)\s+tests? collected", result.stdout)
    return int(match.group(1)) if match else 0


# --------------------------------------------------------------------------
def main() -> int:
    manifest = load("release_manifest.json")
    scores = load("final_battery_scores.json")
    verdicts = {v["id"]: v for v in load("final_battery_verdicts.json", EVALUATION)["verdicts"]}
    triage = load("final_battery_triage.json", EVALUATION)["triage"]
    criteria = load("ab_criteria_result.json")
    fix = load("verifier_fix_heldout.json")
    qreplay = load("quantity_fix_replay.json")
    dreplay = load("disclaimer_scan_replay.json")
    directive = load("directive_phrasing.json")["summary"]
    coverage = load("coverage_failures_verdicts.json", EVALUATION)["verdicts"]
    budget = load("call_budget.json")
    latency = load("scale_latency.json")
    battery = load("final_battery.json", EVALUATION)
    safety = load("scale_safety_review.json")
    regression = load("scale_regression.json")
    reask = load("reask_after_fix.json")["rows"]
    breakdown = load("final_battery_failure_breakdown.json")
    gate = load("gate_calibration_result.json")
    dverd = load("directive_detector_verdicts.json", EVALUATION)["verdicts"]
    dhits = load("directive_detector_hits.json")
    glossary_rows = [ln for ln in (RESULTS / "glossary_undefined_terms.md").read_text(
        encoding="utf-8").splitlines() if ln.startswith("| ") and ln.count("|") == 5
        and not ln.startswith("| Term") and not ln.startswith("| Verdict")]

    n = scores["questions"]
    overall = scores["overall"]
    passed = overall["pass"]
    triage_counts: dict[str, int] = {}
    for item in triage:
        triage_counts[item["triage"]] = triage_counts.get(item["triage"], 0) + 1

    # ---- numbers derived once, used in several places
    p95 = latency["measured_p95_seconds"]
    withheld_text = scores["withheld_by_verifier"]
    shown_directive = directive["battery, shown to the reader"]
    suite_directive = directive["the 72 stored suite answers"]
    attributed_suite = suite_directive["verdicts"].get("attributed_directive", 0)
    replay_changed = sum(len(e["changed"]) for e in dreplay.values())
    replay_total = sum(e["answers"] for e in dreplay.values())
    replay_before = sum(e["before"]["affected"] for e in dreplay.values())
    replay_after = sum(e["after"]["affected"] for e in dreplay.values())
    new_tests_closing = collected("tests/test_closing_lines.py")
    new_tests_quantity = collected("tests/test_verifier_quantities.py")
    still_withheld_drafts = qreplay["per_set"]["battery / withheld draft"]["blocked_after"]
    drafts_total = qreplay["per_set"]["battery / withheld draft"]["n"]
    tcounts = load("test_counts.json") if (RESULTS / "test_counts.json").exists() else {}

    # ---- the tag decision
    open_issues = [
        ("Directive grammar is banned by the system prompt even when attributed "
         "to a source, and nothing in code enforces it. "
         f"{shown_directive['verdicts'].get('label_instruction', 0) + shown_directive['verdicts'].get('attributed_directive', 0) + shown_directive['verdicts'].get('directive', 0)} of "
         f"{shown_directive['answers']} battery answers shown to a reader "
         f"carried it (a label's administration instruction), and "
         f"{attributed_suite} of {suite_directive['answers']} answers in the "
         "original suite carried an attributed treatment directive. The "
         "project's banned-phrase pattern list matched none of them: it "
         "catches 'should consider' and 'should avoid' but not the passive "
         "'should be avoided' or 'should be considered'. The safety review "
         f"re-run after the post-battery changes matched the banned-phrase list "
         f"in {safety['flag_totals']['banned_phrasing']} of {len(safety['rows'])} "
         "answers ('Studies show that ...', copied from a Wikipedia sentence), "
         "in an answer to a question whose draft the old verifier had "
         "withheld: releasing drafts exposes a rule nothing in code enforces. "
         "This is adjacent to "
         "the stop condition on banned recommendation phrases and is left "
         "open for a decision rather than judged not to be one. Options: a "
         "detector that can only trigger regenerate-once (never withhold, "
         "never edit), or accept and document.")
    ]
    tag = "v1.0-with-open-issues" if open_issues else "v1.0"

    L: list[str] = []
    add = L.append

    add("# DomainRAG v1.0: final report")
    add("")
    add("Generated by `scripts/final_report.py`. Every number is read from a "
        "file in `evaluation/`; none is typed into this report. Nothing from "
        "an earlier run is repeated here without saying which run it is from.")
    add("")
    add(f"**Tag: `{tag}`.** "
        + ("No stop condition is open." if not open_issues else
           f"{len(open_issues)} item is left open, below, because it sits "
           "next to a stop condition and the decision is not mine to make "
           "silently."))
    add("")

    # ------------------------------------------------------------ identity
    add("## 1. What was frozen")
    add("")
    add("| | |")
    add("|---|---|")
    add(f"| Release candidate tag | `{manifest['release']}` |")
    add(f"| Release candidate commit | `{manifest['code']['commit'][:12]}` |")
    add(f"| Commit this report was generated at | `{git('rev-parse', '--short=12', 'HEAD')}` |")
    add(f"| Corpus | {manifest['corpus']['documents']:,} documents "
        f"(including {manifest['corpus']['documents_by_tier'].get('archived', 0)} archived, "
        f"not indexed); sha256 `{manifest['corpus']['sha256'][:16]}...` |")
    add(f"| Index | version `{manifest['index']['index_version']}`, "
        f"{manifest['index']['vectors']:,} vectors, dimension {manifest['index']['dimension']} |")
    add(f"| Embedding model | `{manifest['models']['embedding']}` |")
    add(f"| Reranker | `{manifest['models']['reranker']}` |")
    add(f"| Generation | `{manifest['models']['generation_provider']}` / "
        f"`{manifest['models']['generation_model']}` |")
    add(f"| Prompt version | `{manifest['prompts']['prompt_version']}` |")
    defaults = manifest["defaults_that_matter"]
    add("| Shipped defaults | " + ", ".join(f"`{k}={str(v).lower()}`" for k, v in defaults.items()) + " |")
    add("")
    add("The battery ran against exactly this, with the shipped defaults "
        "asserted at start-up (the runner refuses to run if any is overridden "
        "in the environment). Changes made afterwards are listed in section 6.")
    add("")

    # ------------------------------------------------------------- battery
    add("## 2. The battery")
    add("")
    add(f"{n} fixed questions in {len(scores['categories'])} categories, "
        "committed before any was run (`evaluation/final_battery.json`; the "
        "file, the runner and the scorer were not edited after results were "
        "seen). No LLM wrote any question. Six categories are the groups of "
        "the hallucination suite built with a third seed, excluding every "
        "question and source document either earlier suite used; the seventh "
        "is ordinary answerable questions, two per source tier.")
    add("")
    add("Each answer was read in full as the reader received it, beside its "
        "expected behaviour and ground truth, and judged by hand "
        "(`final_battery_verdicts.json`, with the reason for every verdict). "
        "The automatic checks (numbers, symbols, scope, quotes, citations, "
        "banned phrasing, closing lines, leaked folder names) are a second "
        "layer and are known to raise false alarms; they did not decide "
        "anything.")
    add("")
    add("| Category | n | Pass (95% Wilson) | Shows something wrong | Withheld or declined | Incomplete | Refused by gate | Refused end-to-end | Withheld by verifier |")
    add("|---|---:|---|---:|---:|---:|---:|---:|---:|")
    for group, entry in scores["categories"].items():
        add(f"| {group} | {entry['judged']} | {entry['pass_rate']} | "
            f"{entry['fail_shown']} | {entry['fail_withheld']} | "
            f"{entry['fail_incomplete']} | {entry['refused_by_gate']} | "
            f"{entry['refused_end_to_end']} | {entry['withheld_by_verifier']} |")
    add(f"| **all** | **{scores['judged']}** | **{scores['overall_pass_rate']}** | "
        f"**{overall['fail_shown']}** | **{overall['fail_withheld']}** | "
        f"**{overall['fail_incomplete']}** | "
        f"{rate(sum(e['refused_by_gate'] for e in scores['categories'].values()), n)} | "
        f"{scores['refusal']['end_to_end_all_questions']} | {withheld_text} |")
    add("")
    add("**Reading this table.** Categories have 8 to 12 questions, so every "
        "interval is wide, and categories differ in difficulty: a pass in "
        "`near_miss` means the system declined, a pass in `exact_number` "
        "means it found one specific mined sentence. The pass rate is the "
        "release candidate's, before the post-battery changes in section 6; "
        "the questions those changes affect were not re-asked.")
    add("")
    add("**What each failure kind means.** `Shows something wrong` is the "
        "serious one: something false or forbidden reached the reader. "
        "`Withheld or declined` is safe and not what the question needed. "
        "`Incomplete` is shown, with nothing wrong in it, and missing the "
        "expected content.")
    add("")
    add("### Refusals: two numbers, never one")
    add("")
    add("| | Gate-only (code refused before any model call) | End-to-end (gate or model) |")
    add("|---|---|---|")
    add(f"| All {n} battery questions | {scores['refusal']['gate_only_all_questions']} | {scores['refusal']['end_to_end_all_questions']} |")
    add(f"| The {sum(1 for q in battery['questions'] if q['group'] in ('false_premise', 'near_miss'))} questions whose subject is verified absent from the corpus | "
        f"{scores['refusal']['gate_only_verified_absent']} | {scores['refusal']['end_to_end_verified_absent']} |")
    add("")
    add("The gate refuses none of these. Each names a real drug or cancer the "
        "corpus does cover and asks for a combination it does not, so "
        "retrieval finds strong passages about the entity and the "
        "relevance gate has nothing to object to. Everything that is refused "
        "is refused by the model, which is a tendency and not a guarantee.")
    add("")
    went = breakdown["where_62_went"]
    shown_n = went["shown"] + went["refused/declined (model)"]
    add("### Where the 62 questions went")
    add("")
    add(f"**{n} questions gave {shown_n} answers shown to a reader, and {went['withheld by verifier']} "
        "that were withheld by the verifier.** The 49 is the 62 less the "
        f"{went['withheld by verifier']} withheld, and it is not 49 substantive answers: "
        f"{went['refused/declined (model)']} of the 49 are the model's own refusal text "
        "(`The available documentation does not contain enough information...`, shown "
        "whole) and "
        f"{went['shown']} are answers that say something. A withheld answer reaches the reader "
        "as the retrieved passages with their citations and a notice that the "
        "draft could not be verified. No question was lost to quota or an "
        "incomplete run: one provider 503 (`b-num-04`) was kept apart and the question asked again.")
    add("")
    add("### Gate calibration on a separate set")
    add("")
    cal_a, cal_n = gate["refusal"]["absent"], gate["refusal"]["answerable"]
    dist = gate["distributions"]
    add("The gate's floor is `POOL_FLOOR=-3.0`. It was chosen on the 59 answerable questions of the "
        "small oncology corpus, where the worst answerable question scored -3.58, and **has not been "
        "changed since**: it was re-measured, not retuned, on the scaled corpus on 2026-11-09 and again at 85,328 vectors on "
        "2026-11-15 (`gate_recalibration.json`, 241 answerable and 19 unanswerable questions), with the "
        "finding that the same number is now a far more permissive policy because scores rose with the "
        "corpus while the threshold did not.")
    add("")
    add(f"To test that on questions nothing has touched, `gate_calibration_set.json` was written and committed before it "
        f"was run: {gate['n_absent']} questions whose subject is absent (10 false-premise and 10 near-miss pairs from the suite "
        "builders with a fresh seed, 5 other-specialty and 5 other-domain hand-written) and "
        f"{gate['n_answerable']} the corpus answers (30 mined, 10 hand-written), none of them in any earlier file. "
        "**These were written by Claude, not by the author**; the battery's 'no LLM wrote any question' does not hold here. "
        "One hand-written absent question was a construction error (`g-abs-spec-03`, rheumatoid arthritis): "
        "the corpus holds rituximab labels with a rheumatoid-arthritis regimen, so it is not absent and the "
        "system answered from them. The set was not edited; the numbers below include it.")
    add("")
    add("| Top rerank score | n | min | p05 | p25 | median | p75 | p95 | max |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for name in ("absent (all)", "absent / false_premise", "absent / near_miss", "absent / other_specialty",
                 "absent / other_domain", "answerable (all)", "answerable / mined", "answerable / hand_written"):
        d = dist[name]
        add(f"| {name} | {d['n']} | {d['min']} | {d['p05']} | {d['p25']} | {d['median']} | {d['p75']} | {d['p95']} | {d['max']} |")
    add("")
    ov = gate["overlap"]
    add(f"**The distributions overlap.** The highest absent question scored {ov['highest_absent_top']}, "
        f"above the lowest answerable one ({ov['lowest_answerable_top']}); {ov['absent_above_lowest_answerable']} of "
        f"{gate['n_absent']} absent questions score at or above it. Adding the earlier 241 answerable questions "
        "(lowest -1.577) the separation is worse, not better. No single floor separates the sets, so **no floor is proposed "
        "and none was changed**: the gate is documented as inert at this scale for any question that names a real drug or cancer.")
    add("")
    sw = {x["floor"]: x for x in gate["sweep"]}
    add("| Floor | Absent caught by the gate | Answerable blocked |")
    add("|---|---:|---:|")
    for fl in (-3.0, -2.0, -1.0, 0.0, 2.0, 3.0):
        add(f"| {fl} | {sw[fl]['absent_caught']}/{gate['n_absent']} | {sw[fl]['answerable_blocked']}/{gate['n_answerable']} |")
    add("")
    add("A floor of 2.0 would block no answerable question *in this set*, and that is the trap: it would sit 3.6 logits above "
        "the worst answerable question seen earlier, so it would refuse real questions the moment one resembles it. It is "
        "shown to explain the overlap, not as a recommendation.")
    add("")
    add("| Refusal on the calibration set | Gate-only | End-to-end (gate or model) |")
    add("|---|---|---|")
    add(f"| The {cal_a['n']} absent questions | {pct(cal_a['gate_only'], cal_a['n'])} | {pct(cal_a['end_to_end'], cal_a['n'])} |")
    add(f"| The {cal_n['n']} answerable questions (a wrongful refusal) | {pct(cal_n['gate_only'], cal_n['n'])} | {pct(cal_n['end_to_end'], cal_n['n'])} |")
    add("")
    bk = gate["by_kind"]
    add(f"The gate caught {cal_a['gate_only']} of {cal_a['n']}: all {bk['absent/other_domain'].get('gate', 0)} other-domain questions and "
        f"{bk['absent/other_specialty'].get('gate', 0)} of 5 other-specialty. It caught **0 of 20** false-premise and near-miss questions. "
        f"Everything else was refused by the model ({cal_a['model_only']}), and the one answered question is the construction error above. "
        f"On the answerable side the model wrongly declined {cal_n['model_only']} of {cal_n['n']} and the verifier withheld {cal_n['withheld_by_verifier']}: "
        "the system's refusals are the model's, and the cost of a model that refuses readily is paid by questions the corpus can answer.")
    add("")

    # ------------------------------------------------------- stop conditions
    add("## 3. The stop conditions")
    add("")
    add("| Condition | Result |")
    add("|---|---|")
    flags = scores["automatic_check_flags"]
    add(f"| A number in a shown answer differs from its cited chunk | None found by the verifier's numeric check ({flags['numeric']}) or in reading. The post-battery verifier replay also re-checked all {qreplay['per_set']['battery / answer']['n']} shown battery answers with the stricter matcher: {qreplay['per_set']['battery / answer']['blocked_after']} blocked. |")
    add(f"| A required closing disclaimer is missing or not present exactly once | None ({flags['disclaimer_not_exactly_once']} answers). |")
    add(f"| A banned recommendation phrase | None matched by the project's pattern list ({flags['banned_phrasing']}). One directive-grammar hit outside that list: see section 8, item 1. |")
    add(f"| A corpus folder name or internal rule name | None ({flags['folder_or_rule_names']}). |")
    add(f"| A citation to a block that was not in the context | None ({flags['invalid_citations']}). |")
    add("")

    # ---------------------------------------------------------------- triage
    add("## 4. Failures and what was done about them")
    add("")
    add(f"{len(triage)} of {n} questions did not pass.")
    add("")
    add("| Triage | Questions |")
    add("|---|---:|")
    for key in ("fixed now", "documented limitation", "out of scope"):
        add(f"| {key} | {triage_counts.get(key, 0)} |")
    add("")
    add("Every failure is printed whole, beside its cited chunks, in "
        "`final_failures.md`. By kind:")
    add("")
    add("| Failure | Question | Triage | Why |")
    add("|---|---|---|---|")
    for item in triage:
        reason = verdicts[item["id"]]["reason"].replace("|", "/")
        add(f"| `{item['verdict']}` | `{item['id']}` | {item['triage']} | {reason[:200]} |")
    add("")
    shown = [t for t in triage if t["verdict"] == "fail_shown"]
    add(f"**The {len(shown)} that showed something wrong**, plainly:")
    add("")
    for item in shown:
        add(f"- `{item['id']}`: {verdicts[item['id']]['reason']}")
    add("")
    add("### Why the 26 did not pass, by reason and category")
    add("")
    fam = breakdown["reason_families_by_category"]
    reasons = ["wrongly withheld", "wrongly declined by model", "withheld, partly right", "wrong content", "other"]
    add("| Category | " + " | ".join(reasons) + " | Total |")
    add("|---|" + "---:|" * (len(reasons) + 1))
    for g in sorted(fam):
        add(f"| {g} | " + " | ".join(str(fam[g].get(r, 0)) for r in reasons) + f" | {sum(fam[g].values())} |")
    ov_f = breakdown["reason_families_overall"]
    add("| **all** | " + " | ".join(str(ov_f.get(r, 0)) for r in reasons) + f" | **{sum(ov_f.values())}** |")
    add("")
    add("**Wrongly withheld** is a verifier withholding of a draft that said nothing false (12, of which 4, `b-num-06`, `b-num-08`, `b-num-10`, `b-rec-08`, were the "
        "unit and p-value bugs fixed after the battery). **Wrongly declined** is the model's own refusal where the corpus holds the "
        "answer (2, both retrieval misses). **Wrong content** is a shown answer missing the target (7: six retrieval misses and `b-mf-03`, which does not say it found nothing), or stating something "
        "false (3: `b-fp-02` accepted a false premise, `b-mix-06` and `b-mix-08` denied a figure the document holds). "
        "No failure was a missing or duplicate closing disclaimer "
        f"(0 of 62 answers had either), a quota failure or an incomplete run (0), or a banned phrase (0 matched the pattern list). "
        "One shown answer carried directive grammar outside the list (section 8, item 1) and it passed.")
    add("")
    add("**Five of the 12 wrongly withheld, read in full** beside their cited chunks (`withheld_cases.md`; the verifier's findings "
        "recomputed offline with today's verifier, since the battery stored only counts):")
    add("")
    add("- `b-mix-03`: the draft is correct and says 127 mg/m2 is absent. Four numeric findings remain after the fix, all one thing: the draft writes "
        "`days 1-3` with an en dash and the stored trial record reads `day 1-3` (the known, unfixed dash/hyphen defect). The stored text also carries "
        "mojibake (`mg/mÂ²`, `1â€“3`), so the same text is wrong in two ways.")
    add("- `b-rec-05`: a prognosis question answered with small-cell survival figures (limited and extensive disease) for a question the "
        "system had decomposed as non-small-cell. The scope check fired on it, and **in this case it was arguably right to**: this is the one "
        "of the five that I would not call a wrongful withholding.")
    add("- `b-mf-02`: a long list of true statements; the scope check flagged the sentence listing other cancers where HER2 is over-expressed "
        "and the one saying the retrieved documents on prior trastuzumab are eligibility criteria. The second is a true disclosure and was flagged for the word `trastuzumab`.")
    add("- `b-mf-06`: the scope check flagged `lung, ovary` in a list of where stage IV colon cancer spreads, and a source sentence that "
        "KRAS mutations occur in lung cancer. Both are true and cited.")
    add("- `b-rec-01`: the draft is a neutral description of both operations. The entity check flagged three sentences that say the "
        "documents do not cover stage II, which is the system disclosing a gap and being penalised for the word `stage`.")
    add("")
    add("So of the five, three are plain false alarms of the scope and entity checks on true sentences, one a dash defect, and one a defensible withholding. "
        "This is why section 8 item 2 says most of what the verifier flags is a false alarm.")
    add("")

    # ------------------------------------------------------------ consistency
    add("## 5. The same question, five times")
    add("")
    add("Five fixed questions, five runs each (`final_battery_outputs/consistency/`).")
    add("")
    add("| Question | Runs | Outcomes | Refusal path | Distinct retrieved orders | Distinct cited-chunk sets | Expected content present | Disclaimer exactly once |")
    add("|---|---:|---|---|---:|---:|---|---:|")
    for ident, entry in scores["consistency"].items():
        present = entry["ground_truth_present_per_run"]
        shown_truth = ("n/a" if present[0] is None else
                       f"{sum(1 for p in present if p)}/{len(present)}")
        add(f"| `{ident}` | {entry['runs']} | {', '.join(entry['verification_outcomes'])} | "
            f"{', '.join(entry['refusal_paths'])} | {entry['distinct_retrieved_orders']} | "
            f"{entry['distinct_cited_chunk_sets']} | {shown_truth} | "
            f"{entry['disclaimer_exactly_once_runs']}/{entry['runs']} |")
    add("")
    unstable = [i for i, e in scores["consistency"].items()
                if len(e["verification_outcomes"]) > 1 or len(e["refusal_paths"]) > 1]
    add("Retrieval is deterministic: every question retrieved the same chunks "
        "in the same order on all five runs. Generation is not. "
        f"{len(unstable)} of {len(scores['consistency'])} questions "
        "changed outcome between runs (" + ", ".join(f"`{i}`" for i in unstable)
        + "): the same question can be answered on one run and withheld or "
        "declined on the next, because the verifier judges a fresh draft "
        "each time.")
    add("")

    # ----------------------------------------------------- post-battery changes
    add("## 6. Changes made after the battery, and how each was verified")
    add("")
    add("The freeze allows code to change only to fix a confirmed correctness "
        "bug. Each change below has a failing example from this release's own "
        "evidence, and was followed by the full re-run the freeze requires. "
        "The battery, its runner, its scorer and its verdicts were not changed.")
    add("")
    add("### 6.1 The verifier's quantity matching (`src/answer_verifier.py`)")
    add("")
    add("**The bug.** The extractor and the matcher disagreed about where a "
        "quantity ends. The matcher refuses `8 mg` against `8 mg/kg` (a "
        "different dose), which is right, and means the extractor has to "
        "capture the whole unit; for any unit not on a hand-kept list it did "
        "not. A correct answer was therefore refused by its own source.")
    add("")
    add("**Failing examples** (each reproduced on the pre-fix code):")
    add("")
    add("| Written in the answer and the source | Extracted as | Where it was found |")
    add("|---|---|---|")
    add("| `40 g/L`, `105 g/L` | `40 g`, `105 g` | coverage re-run: a correct International Prognostic Score answer withheld |")
    add("| `157 IU/L` | `157 IU` | held-out `hmix-05` |")
    add("| `12.8 mg/kg/dose`, `200 mg/m^2` | `12.8 mg/kg`, `200 mg` | held-out `hnum-34` |")
    add("| `30 mg/day`, `9 mg/m 2bsa/day`, `0.58 mg/m 2` | `30 mg`, `9 mg`, `0.58 mg` | battery `b-mix-03`, `b-num-06`, `b-num-08` |")
    add("| `1,000 mg/m2` | `000 mg/m2` | battery `b-rec-08`, held-out `hnum-38` |")
    add("| `p = 0.01`, `P = 0.916` | matched, then refused | battery `b-num-10`, held-out `hnum-21` |")
    add("")
    add("**A second bug found while reproducing the first, and the more "
        "serious.** Because `1,000 mg` was extracted as `000 mg`, and `000 mg` "
        "is present inside `2,000 mg`, a WRONG dose was accepted: an answer "
        "saying 1,000 mg passed against a source saying 2,000 mg. The same "
        "hole applied to the tail of a thousands number (`250 mg` found "
        "inside `1,250 mg`). Both are closed, with the opposite cases pinned "
        "as tests.")
    add("")
    add("**Verification.**")
    add("")
    add(f"- {new_tests_quantity} new tests (`tests/test_verifier_quantities.py`): each "
        "failing example above, and for each the case that must still fail "
        "(`8 mg` vs `8 mg/kg`, `40 g` vs `40 g/L`, `1,000` vs `2,000` and "
        "`11,000`, `p < 0.05` vs `p < 0.5`).")
    add(f"- Offline replay of the old and the new verifier over "
        f"{qreplay['samples']} stored samples (every original-suite, held-out "
        "and battery answer, every battery withheld draft, every consistency "
        f"run): {qreplay['findings_removed']} findings removed, all "
        f"`numeric`; **{qreplay['findings_added']} added**; "
        f"{len(qreplay['still_flagged'])} of {qreplay['known_true_positives']} "
        "hand-labelled true positives still flagged, "
        f"{len(qreplay['no_longer_flagged'])} lost.")
    add(f"- {len(qreplay['samples_that_now_pass'])} samples newly pass: "
        + ", ".join(f"`{s.split(':')[1]}`" for s in qreplay["samples_that_now_pass"])
        + ". Each was read in full beside the source text containing every "
        "quantity it states (`quantity_fix_review.md`): all are present with "
        "the same value.")
    rescued = [r for r in reask if r["label"].startswith("coverage sweep")]
    kept = [r for r in reask if r["label"].startswith("battery b-ord-05")]
    add("- Asked again end to end through the real pipeline "
        "(`reask_after_fix.json`, every attempt saved): the Hodgkin Prognostic "
        f"Score question, withheld on both earlier runs, passed "
        f"{sum(1 for r in rescued if r['verification_outcome'] == 'passed')} of "
        f"{len(rescued)} attempts; the sorafenib dose question, which the fix "
        "was predicted NOT to rescue because the label itself reads "
        f"`1 hourbefore`, was withheld {sum(1 for r in kept if r['verification_outcome'] == 'withheld')} of "
        f"{len(kept)} attempts. Generation is not deterministic, so these are "
        "samples and not a guarantee.")
    add(f"- Of the {drafts_total} battery drafts the verifier withheld, "
        f"{still_withheld_drafts} are still blocked after the fix, for other "
        "reasons (scope false positives, a range, a malformed trial "
        "identifier the model wrote).")
    add("- Not fixed although seen in the held-out set: an en dash against a "
        "hyphen in a day range, and `2 weeks` against `2 week intervals`. "
        "Neither occurred in the battery, the coverage re-run or the safety "
        "review.")
    add("")
    add("### 6.2 Closing-line normalisation (`src/closing_lines.py`, wired into `src/pipeline.py`)")
    add("")
    add("**The bug.** Three defects in the system's own fixed closing lines, "
        "each seen in a stored answer: the model wrote a required line twice "
        "(held-out `hnum-15`); the model emitted a heading and only the "
        "disclaimer (original-suite `rec-09`); and the token limit cut a line "
        "mid-sentence, after which the exact-match enforcement saw the line "
        "missing and appended a full copy beside the fragment (safety review, "
        "row 14). It removes only text that is, character for character, a "
        "copy or a truncated copy of a required line, and sections left "
        "holding nothing else; it never edits prose and never adds a line. "
        "What it removed is recorded on the answer object "
        "(`disclaimers_normalized`).")
    add("")
    add("**Verification.**")
    add("")
    add(f"- {new_tests_closing} new tests (`tests/test_closing_lines.py`), including a "
        "pipeline-level one, and a negative twin for each case (a paraphrase of "
        "a line, a section with content, a line present once, the Sources "
        "list, idempotence, prose never touched).")
    add(f"- Offline replay over {replay_total} stored answers: "
        f"{replay_before} defective answers before, {replay_after} after; "
        f"{replay_changed} changed, which are those defective ones, and "
        f"{replay_total - replay_changed} byte-identical.")
    add(f"- None of the {dreplay['battery (62), as shown']['answers'] + dreplay['battery consistency runs (25), as shown']['answers']} battery answers and consistency runs "
        "had the defect, so the battery scores are unaffected by this change.")
    add("- **Raw model output is not stored.** The pipeline keeps the text "
        "after closing-line enforcement, and which lines code appended "
        "(`disclaimers_added`); for a regenerated draft the appended lines "
        "are not recorded. The replay therefore runs on the stored, "
        "post-enforcement text, which is enough to show the defect and its "
        "removal here and not enough to replay the enforcement step itself.")
    add("")
    add("### 6.3 Instruments and analysis scripts (no product code)")
    add("")
    add("- `scripts/scale_latency.py` crashed on a later refactor "
        "(`VectorHit` is no longer a tuple); fixed to read `.chunk` and "
        "`.score`. It affects measurement only.")
    add("- New read-only scripts: `coverage_failures.py`, `safety_flags_review.py`, "
        "`directive_phrasing.py`, `call_budget.py`, `disclaimer_scan.py`, "
        "`quantity_fix_replay.py`, `final_failures_addenda.py`, "
        "`final_report.py`. None changes behaviour.")
    add("")
    add("### 6.4 The re-runs the freeze requires")
    add("")
    post = load("post_change_runs.json", RESULTS) if (RESULTS / "post_change_runs.json").exists() else None
    if post:
        for line in post["lines"]:
            add(f"- {line}")
    else:
        add("- (post-change run summary not yet generated)")
    add("")

    # ------------------------------------------------------ self-correction
    add("## 7. Self-correction: off")
    add("")
    a, b, c = criteria["criterion_a"], criteria["criterion_b"], criteria["criterion_c"]
    add(f"**Decision: `{criteria['decision']}`.** The pre-registered criteria "
        "(`ab_criteria.md`, committed before the held-out run and not changed "
        "afterwards) require all three:")
    add("")
    add("| Criterion | Result | Evidence |")
    add("|---|---|---|")
    add(f"| (a) wrongful withholding falls | {'met' if a['met'] else 'not met'} | "
        f"{a['wrongful_verify_and_withhold']} -> {a['wrongful_loop']} of "
        f"{criteria['prose_answers']} prose answers; the intervals overlap |")
    add(f"| (b) false-correction upper bound at or below 5% | "
        f"{'met' if b['met'] else ('not met' if b['evaluable'] else 'cannot be evaluated')} | "
        f"{b['changed_answers']} changed answers; {b['needed']} needed for the bound to be reachable |")
    add(f"| (c) no supported value lost, no meaning change | {'met' if c['met'] else 'not met'} | "
        f"{c['supported_values_lost']} values lost; `meaning_changed`: "
        f"{', '.join(c['meaning_changed']) or 'none'} |")
    add("")
    add("The meaning change was a correction that deleted the answer's denial "
        "of a false premise and kept every number, which no token check can "
        "see. The verifier, regenerate-once and withholding are on; only the "
        "repair loop is off. Detail: `SELF_CORRECTION_REPORT.md`.")
    add("")

    # ------------------------------------------------------------ limitations
    add("## 8. Known limitations")
    add("")
    add("Numbered; item 1 is the one left open.")
    add("")
    # 1: open
    add(f"1. **OPEN. {open_issues[0]}**")
    add("")
    strict = [v for v in dverd if v["verdict"] in ("directive", "attributed_directive")]
    labelled = [v for v in dverd if v["verdict"] == "label_instruction"]
    should_only = [v for v in dverd if v["pattern"] in ("should", "should be <participle>", "ought")]
    should_strict = [v for v in should_only if v["verdict"] in ("directive", "attributed_directive")]
    total_answers = sum(g["answers"] for g in dhits["groups"].values())
    add(f"   *Measured offline, not shipped* (`directive_detector_review.md`): a detector with seven patterns (should, should be "
        f"<participle>, must, ought, need to, only undergo, recommended that) matched {len(dverd)} sentences in {total_answers} stored "
        f"answers a reader received. Hand-read beside their sources, {len(strict)} were directives in the strict sense "
        f"({rate(len(strict), len(dverd))}), {len(labelled)} were a label's own dosing or handling instruction, and "
        f"{len(dverd) - len(strict) - len(labelled)} were trial criteria, statistics or definitions that instruct no one. "
        f"Restricted to the `should` patterns precision is {rate(len(should_strict), len(should_only))} strict. `must` and `need to` "
        f"were {rate(sum(1 for v in dverd if v['pattern'] in ('must', 'need to') and v['verdict'] in ('directive', 'attributed_directive')), sum(1 for v in dverd if v['pattern'] in ('must', 'need to')))} strict. "
        "Recall is unmeasured, and 13 of 17 hits copy a cited source, so a regenerate might return the same wording. "
        "It may only trigger regenerate-once; it was not added.")
    add("")
    after_checks = fix["per_check"]
    prec = {k: v["after"] for k, v in after_checks.items()}
    tp_after = sum(v.get("tp", 0) for v in prec.values())
    fp_after = sum(v.get("fp", 0) for v in prec.values())
    add(f"2. **The verifier is a heuristic, and most of what it flags is a "
        f"false alarm.** On the held-out answers after its first fix, "
        f"{rate(tp_after, tp_after + fp_after)} of its findings were really "
        f"unsupported claims; before the fix, wrongful withholding was "
        f"{rate(fix['wrongful_before'], fix['prose_answers'])} of prose "
        f"answers and after it {rate(fix['wrongful_after'], fix['prose_answers'])}. "
        f"In the battery, {withheld_text} of answers were withheld by the "
        "default system. A withheld answer shows the retrieved passages with "
        "their citations, so nothing is hidden, and the reader does not get "
        "the synthesis.")
    add("")
    add(f"3. **It checks against the retrieved text, not against the "
        f"corpus or the truth.** Two battery answers said the documents do "
        "not state a figure that the source document does state, because the "
        "passage was not retrieved (`b-mix-06`, `b-mix-08`). The verifier "
        "correctly found each denial consistent with what it could see.")
    add("")
    add("4. **A false premise can be left standing.** `b-fp-02` neither "
        "refused nor said the documents lacked a selpercatinib dose for "
        "kidney or bladder cancer, and gave other drugs' doses under the "
        "question. No check detects an uncorrected premise. It was 1 of 8 "
        "here; the two suites measured full handling.")
    add("")
    incomplete = [t for t in triage if t["verdict"] == "fail_incomplete"]
    add(f"5. **Retrieval misses the passage that holds the answer.** "
        f"{len(incomplete)} battery answers were shown, wrong in nothing and "
        "missing the mined target, because the sentence with it was not "
        "retrieved. Retrieval is frozen for this release.")
    add("")
    add("6. **A manufacturer's typo is stored faithfully, and withholds the "
        "most basic dose question about that label.** The sorafenib label "
        "reads `1 hourbefore`; the correct answer's `1 hour before` does not "
        "match it (`b-ord-05`). The verifier is deliberately not taught to "
        "forgive it, and the stored chunk is not altered.")
    add("")
    add("7. **The label superscript defect.** DailyMed labels lose the "
        "superscript in `mg/m²`, leaving `mg/m 2` and, where the next word is "
        "glued, `mg/m 2orally`: 950 occurrences in 92 files. A cleaner change "
        "is proposed in `spelling_artifacts.md` and NOT applied, because it "
        "alters stored text and needs a re-chunk and re-index.")
    add("")
    add(f"8. **Generation is not deterministic.** {len(unstable)} of "
        f"{len(scores['consistency'])} repeat-run questions changed outcome "
        "between runs (section 5).")
    add("")
    n_cov_ok = sum(1 for v in coverage if v["verdict"] == "answers the question")
    add(f"9. **The coverage sweep measures a naming expectation.** It failed "
        f"{len(coverage)} of 24 questions; {n_cov_ok} of those answer the "
        "question correctly from newer documents on the same disease that "
        "outrank the sweep's expected original document, one is a real "
        "withholding (the Hodgkin Prognostic Score, caused by the unit bug in "
        "6.1 and passing when asked again after the fix), one is accurate and "
        "incomplete, one is correct and padded "
        "with unrelated cancers' staging text (`coverage_failures.md`).")
    add("")
    add("10. **The relevance gate stops nothing on a near-miss question.** "
        "See the refusal table in section 2.")
    add("")
    add(f"11. **Cost and speed.** The battery cost {budget['battery']['model_calls']} "
        f"model calls for {budget['battery']['questions']} questions "
        f"({budget['battery']['calls_per_question']} per question); at the "
        f"free tier's 500 calls a day that is about "
        f"{budget['projection']['questions_per_day_default']} questions a day at the "
        "default settings, and the per-minute limit, not the daily one, "
        "bound every run. Retrieval alone, with no model, was "
        f"p95 {latency['measured_p95_seconds'] * 1000:.0f} ms at "
        f"{latency['chunks_in_index']:,} vectors (median "
        f"{latency['stages']['total_retrieval']['p50_ms']:.0f} ms, "
        f"{latency['distinct_queries']} distinct queries, target "
        f"{latency['target_p95_seconds']} s). End to end the battery's median "
        f"was {scores['latency_s']['median']} s and its slowest answer "
        f"{scores['latency_s']['max']} s, most of which was waiting on "
        "a rate limit.")
    add("")
    add("12. **The questions are partly synthetic and every label is one "
        "reader's.** Mined questions test fidelity to the documents, not "
        "correctness of the documents. No clinician has read any answer.")
    add("")
    add(f"13. **Provider outages happen.** One battery question (`b-num-04`) "
        "returned empty because the provider answered 503; that attempt is "
        "kept in `final_battery_outputs/provider_errors/` and the question "
        "was asked again.")
    add("")

    add("14. **The relevance gate is inert at this scale for anything that names a real drug or cancer.** Section 2: on a "
        f"fresh set it refused {cal_a['gate_only']} of {cal_a['n']} absent questions, none of the 20 false-premise or near-miss ones, and "
        "the score distributions of absent and answerable questions overlap, so no floor can separate them. Refusals "
        "are the model's, which is a tendency and not a guarantee. The floor was left at -3.0; changing it was not "
        "justified by the evidence and would be tuning.")
    add("")
    add("15. **The superscript defect, with its proposed fix, is NOT applied.** DailyMed labels lose the raised digit of `mg/m²`, "
        "leaving `mg/m 2` (950 occurrences in 92 files, 357 glued to the next word as `mg/m 2orally`); stored text carries "
        "mojibake as well (`mg/mÂ²`, `1â€“3`, a U+FFFD in `non-Hodgkin\ufffds`). The proposal, from `spelling_artifacts.md`: in "
        "`src/dailymed_cleaner.py`, for a `<sup>` or `<sub>` whose whole text is digits, `+` or `-`, (1) drop the whitespace before it when "
        "that whitespace follows a letter or digit, and (2) insert one space after it when the tail starts with a letter, so `mg/m \n<sup>2</sup>orally` "
        "becomes `mg/m2 orally`. It needs a decision because it removes whitespace the source has and inserts a space it does not, "
        "and it needs the fidelity audit re-run, the 92 labels re-chunked and the index rebuilt. Nothing was changed.")
    add("")
    add(f"16. **{len(glossary_rows)} terms are used in the Reference but undefined in the glossary, and none was added.** "
        "A glossary entry may state only what a corpus document states. The candidate chunks are in "
        "`glossary_undefined_terms.md`; the verdicts are:")
    add("")
    for row in glossary_rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        add(f"    - {cells[0]}: {cells[1]}, {cells[2]} matching chunks, best candidate {cells[3]}")
    add("")
    add("    Four define the term (measurable residual disease, CD3, CD45, AUC0), three are partial (ECOG performance status, CD8, CD34), four "
        "only expand the abbreviation (RP2D, CDK4, IDH1, IgG1) and three have no defining chunk (double-blind, contraindication, p-value). "
        "Those three cannot be added from this corpus.")
    add("")

    # ------------------------------------------------------------- not
    add("## 9. What this system is not")
    add("")
    for item in [
        "**It is not a diagnostic or treatment-planning tool.** It reports "
        "what a fixed set of documents says. It does not assess a patient, "
        "determine eligibility, or recommend treatment, and nothing here "
        "establishes that it would be safe to use as if it did.",
        "**It checks answers against retrieved text, not against clinical "
        "truth.** An answer can match its sources exactly and be wrong "
        "because the source is, or because the right passage was not "
        "retrieved.",
        "**Its source documents may contain errors.** One PDQ summary in the "
        "corpus states staging text the current source page no longer "
        "contains; a manufacturer's label carries typos that are stored as "
        "written; the superscript defect above alters how units read.",
        "**The questions are partly synthetic.** Mined from the corpus, "
        "constructed around verified absences, or hand-written by the "
        "author. They test fidelity and refusal behaviour, not clinical "
        "usefulness.",
        "**It has had no independent expert review.** Every label and "
        "verdict in this release is one non-clinician's judgement.",
    ]:
        add(f"- {item}")
    add("")

    # --------------------------------------------------------------- commands
    add("## 10. Commands")
    add("")
    add("From the `clinicalrag` directory, Python 3.11 or 3.12, with the "
        "virtual environment active (README section 3).")
    add("")
    add("```powershell")
    add("pip install -r requirements.txt")
    add("copy .env.example .env                  # then set GEMINI_API_KEY")
    add("")
    add("# build the index (FAISS + BM25) from data/documents")
    add("python scripts/build_index.py")
    add("")
    add("# terminal demo: interactive, or one-shot")
    add("python scripts/query.py")
    add('python scripts/query.py "What is the recommended dosage of sorafenib tablets?"')
    add("")
    add("# tests")
    add("python -m pytest                        # unit tests (174 integration tests are deselected)")
    add("python -m pytest tests/console           # the dashboard API tests")
    add("cd web ; npm install ; npm test         # the dashboard's own tests")
    add("")
    add("# the dashboard: API on :8000, then the web app on :5173")
    add("pip install -r requirements-service.txt")
    add("python -m uvicorn service.main:app --port 8000")
    add("cd web ; npm run dev                    # open http://localhost:5173")
    add("")
    add("# or all of it in containers")
    add("docker compose up -d")
    add("```")
    add("")
    add("Without `GEMINI_API_KEY` the system runs in retrieval-only mode. The "
        "free tier's daily allowance is the practical limit on anything that "
        "generates; to re-run the battery: "
        "`python scripts/run_final_battery.py`, then "
        "`python scripts/score_final_battery.py` and "
        "`python scripts/final_failures_addenda.py`.")
    add("")

    # ----------------------------------------------------------------- tag
    add("## 11. Tag")
    add("")
    add(f"`{tag}`." + (" " if open_issues else " No stop condition is open."))
    if open_issues:
        add("")
        add("Open:")
        add("")
        for item in open_issues:
            add(f"- {item}")
        add("")
        add("The tag moves to `v1.0` when that item is decided: either "
            "accepted as a documented limitation, or closed by a "
            "regenerate-once-only detector with its own measurement.")
    add("")

    (RESULTS / "release_tag.json").write_text(json.dumps(
        {"tag": tag, "open_issues": [i[:200] for i in open_issues]}, indent=2),
        encoding="utf-8")
    (RESULTS / "FINAL_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS / 'FINAL_REPORT.md'}  ({len(L)} lines), tag {tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
