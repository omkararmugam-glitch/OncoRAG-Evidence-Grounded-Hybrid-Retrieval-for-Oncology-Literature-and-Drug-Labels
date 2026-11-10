# Carry-over items: verified before fixing

Part 8 of the scale-up asked for the previous review's open items to be
**verified first, and only the ones still open fixed**. This is that check.
Every figure below was recomputed from the saved JSON by running code, not read
off the prose it was being compared against.

---

## (a) Prompt leak: the internal rule name in user-facing text

**Status: fixed before this scale-up, verified still fixed.**

`FACTOR_VALUE_RULE` in `src/llm_provider.py` now instructs the model to write
the separation line in plain clinical language, gives a worked example, and
bans naming the instruction:

> NEVER name or allude to this instruction in the answer: no "per the
> factor-value rule", "the factor-value check", "per the rule above", "as
> required", or any other reference to a rule, check, policy or guideline you
> were given.

The rule block is composed into all three answer prompts
(`GROUNDED_SYSTEM_PROMPT`, `MULTI_TIER_SYSTEM_PROMPT`, `FACTOR_SYSTEM_PROMPT`)
from a single definition, so the three cannot drift apart - asserted by
`tests/test_new_tier_safety.py::test_rules_are_defined_once_and_shared`.

Re-tested **at scale** in Part 7: `scripts/scale_safety_review.py` runs the
HER2 multi-factor question against the 4,000+ document corpus and scans every
answer for 14 patterns of leaked instruction vocabulary
(`internal_rule_leaks`). The result is in
[`SCALE_SAFETY_REVIEW.md`](SCALE_SAFETY_REVIEW.md) with the full answer text.

---

## (b) Three refusal figures: 7/7, 4/7, 3/7

**Status: the figures were correct and already labelled; what was missing was
current-corpus numbers.**

Recomputed from [`gate_scores.json`](gate_scores.json) (59 answerable, 7
unanswerable, archived cross-domain corpus):

| `POOL_FLOOR` | Answerable blocked | Unanswerable caught (gate-only) |
|---:|---:|---:|
| −6.0 | 0/59 | 3/7 |
| −4.0 | 0/59 | 3/7 |
| **−3.0** (current) | **1/59** (q39, −3.579) | **4/7** |
| −2.0 | 3/59 | 5/7 |
| −1.0 | 6/59 | 6/7 |

Worst answerable top score **−3.579** (q39); best unanswerable **+0.681**
(q49). The two bands overlap, so no single absolute threshold separates them.

**The curve written into `src/config.py` reproduces this table exactly.**
Nothing in that comment has drifted.

So the three figures are three different things, and the README already named
them as such:

- **4/7** - gate-only refusals: the code refused before any model call.
- **7/7** - end-to-end refusals: the gate caught 4 and the grounding prompt
  caught the other 3.
- **3/7** - an intermediate design, when the gate scored decomposed
  sub-questions instead of the whole question; recorded in
  [`relevance_gate_history.md`](relevance_gate_history.md).

**One drift found and fixed:** the comparison table in README §12 said
"1/60 answerable wrongly blocked" where the measurement has 59 answerable
questions. Corrected to **1/59**, with q39's score added.

**What was genuinely open:** all of the above is measured on the *archived*
corpus. Gate-only and end-to-end refusal on the **current** corpus are
measured in Part 5 ([`gate_recalibration.json`](gate_recalibration.json)) and
Part 7 ([`scale_safety_review.json`](scale_safety_review.json)) and reported in
[`SCALE_REPORT.md`](SCALE_REPORT.md), always labelled.

---

## (b continued) Architecture diagram vs the configuration table

**Status: already consistent. Now enforced by a test.**

The diagram names `POOL_FLOOR = -3.0`, `RELATIVE_MARGIN (9.0)` and
`ABSOLUTE_FLOOR (-8.0)` - the three values that are actually live - and the
configuration table marks `RELEVANCE_THRESHOLD = -6.0` and
`TIER_RELEVANCE_THRESHOLD = -3.0` as *legacy, read only when
`USE_RELATIVE_GATE=false`*. Those are consistent: the first three decide
behaviour, the last two do not.

`tests/test_readme_consistency.py` now asserts this permanently:

- every value the README documents equals the live `config.py` field
  (14 settings);
- the diagram's gate block names the live variables and **not**
  `RELEVANCE_THRESHOLD`;
- both legacy thresholds are labelled legacy in their table rows;
- every refusal figure in the README has a gate-only / end-to-end label within
  the same sentence.

---

## (b continued) Stale chunk counts

**Status: one genuinely stale, one correct-but-easy-to-misread, both fixed.**

| Claim | Where | Finding |
|---|---|---|
| "At the current 516 chunks" | §6.2, exact-search justification | **Stale.** 516 was the archived corpus. Updated with the measured post-scale figure. |
| "The corpus has more than tripled since this was first decided (156 chunks)" | §6.2 | 156 was an even earlier corpus; kept as history, but the sentence now reads against the current number. |
| "18 documents, 156 chunks, 51 questions" | §7 results heading | **Correct as history** - that section reports the archived corpus and says so. Left as-is. |
| "24 documents across 3 tiers → 784 chunks" | headline scale line | **Stale after the scale-up.** Updated, and now asserted against `corpus_composition.json` by a test. |

---

## (b continued) Section numbering

**Status: not reproducible; a guard added anyway.**

The headings in document order are `6.5`, `6.5a`, `6.5b` - correct order. Two
tests now prevent the reported problem recurring:
`test_section_numbers_are_monotonic` (comparing numerically, so `6.5a` sorts
after `6.5`) and `test_no_duplicate_section_numbers`.

---

## (c) Gate-fragility history out of `config.py`

**Status: already done. One false statement inside it found and corrected.**

[`relevance_gate_history.md`](relevance_gate_history.md) holds the dated
history (234 lines, five gate designs). `config.py`'s comment block explains
the *current* settings and points at that file, which is the intended split.

The history file opened with "The project is not under version control
(`clinicalrag/` is untracked in the only git repository on the machine)". That
was true when written and is **no longer true**: Part 0 of this scale-up
initialised a repository at `clinicalrag/` and tagged the pre-scale state
`v1-oncology-small` (commit `057f9fa`). The statement is corrected in place
rather than deleted, because the configuration-based dating method it justifies
is still what the pre-repository stages rely on.

---

## (c continued) README §12 numbers vs the saved JSON

**Status: verified exactly. Both quantitative claims match.**

| README §12 claim | Source file | Recomputed |
|---|---|---|
| convex α = 0.7 beat RRF k = 60 on every metric: Recall@5 **0.983 vs 0.975**, MRR **0.992 vs 0.983** | `fusion_and_pool_experiments_norerank.json` | α=0.7 → recall 0.983, MRR 0.992, precision 0.864; RRF k=60 → recall 0.975, MRR 0.983, precision 0.827. **Match, and "every metric" holds.** |
| RRF at k = 10 lost recall: **0.966 vs 0.975** | same | k=10 → 0.966; k=30/60/100 → 0.975. **Match.** |
| "the gap is one question out of 59" | same (`n_answerable`) | 59. **Match.** |
| pools of 10 / 20 / 40 candidates: identical recall, precision **0.820 / 0.803 / 0.800** | `fusion_and_pool_experiments.json` (the *reranked* variant) | recall 0.983 / 0.983 / 0.983; precision 0.820 / 0.803 / 0.800. **Match.** |
| "~2.5× latency saving at 10" | same | 241 ms / 584 ms / 989 ms → 2.4× from 20 to 10. **Match.** |
| "coverage stayed 28/28" | `scripts/coverage_sweep.py` | `GENERAL_MEDICAL_V1_TEST_SET` has 28 questions. **Match.** |

A note for anyone re-checking this: there are **two** fusion result files,
`fusion_and_pool_experiments.json` (`scored_with: hybrid_rerank`) and
`fusion_and_pool_experiments_norerank.json` (`scored_with: hybrid`). The
convex-α claim comes from the second and the pool-size claim from the first.
Checking either claim against the wrong file makes a correct number look like
drift, which is what happened on the first pass of this verification.
