# Query Decomposition (Iterative Multi-Step Retrieval)

Raw numbers in [`decomposition.json`](decomposition.json). Reproduce with:

```bash
python scripts/decomposition_eval.py                 # no API calls
python scripts/decomposition_eval.py --save evaluation/results/decomposition.json
```

---

## What this is — and what it is not

A **deterministic, fixed-step** layer in front of the existing pipeline:

```
question
   |
   1. DECOMPOSE   regex rules split it into sub-questions
   |              (single-intent -> skip everything below, run the old pipeline)
   |
   2. GATE        whole question scored once against POOL_FLOOR -> refuse, or go on
   |
   3. RETRIEVE    the UNCHANGED pipeline, once per sub-question
   |              hybrid -> RRF -> rerank -> tier selection / gate
   |
   4. MERGE       fair-share round-robin into the existing sectioned answer,
                  every block tagged with the sub-question(s) it answered
```

**It is not an agent.** Every step is pre-defined and runs in the same order
every time. There is no tool selection, no action loop, no self-critique, no
follow-up question generation and no memory between turns. The number of
retrieval passes is fixed at the moment the question is split, and the split is
made by regex rules, not by a model. The same question always produces the same
sub-questions.

There is one optional model call. It is **off by default**. When on, it runs at
most once, and only when the rules found a boundary they could not resolve. It
can change how many sub-questions there are and nothing else. On this corpus it
changes no outcome (see below).

Core retrieval, scoring, fusion, reranking and gating code is untouched. Step 3
calls the same two functions the single-pass path calls, `retrieve_hybrid()`
then `select_by_tier()`, once per sub-question.

---

## Headline result

Section-level assertions check that a chunk from the right document **and the
right section** reached the prompt. Both columns are run by the same script, in
the same process, on the same 16 questions:

| Group | n | Decomposition OFF | Decomposition ON |
| --- | ---: | ---: | ---: |
| Single-intent (control) | 8 | 8/8 (100%) | 8/8 (100%) |
| **Bundled multi-intent** | 8 | **5/8 (62%)** | **7/8 (88%)** |
| All | 16 | 13/16 (81%) | 15/16 (94%) |

**Fixed:** q67, q65. **Regressed:** none. **Still failing:** q43.

### Why the baseline reads 62% here and 75% in step 14

Step 14 checked the **top-5 retrieved** chunks (`evaluate.py`). This script
checks the blocks that **reached the prompt**, after the gate, tier selection
and the context budget. That is stricter, because a chunk that was retrieved
but never reached the prompt cannot be cited. The two measures disagree on one
question, q65, and the reason turned out to be a separate bug (below).

---

## The three questions that moved, one at a time

### q67 — the dilution case, fixed

> *"What is hypertension, why does it increase the risk of heart problems, what
> medication is typically used to manage it, and is it connected to stroke
> risk?"*

This is the case the layer was built for. Under the bundled question the
LISINOPRIL *Indications and Usage* chunk scored −5.13 and never reached the
prompt. Split, the medication sub-question retrieves it directly:

| Query sent to the retriever | Top chunks |
| --- | --- |
| the whole four-part question | hypertension *Complications*, CVD *Risk factors*, ibuprofen *Warnings*, lisinopril **Drug Interactions** |
| `what medication is typically used to manage it (hypertension)?` | hypertension *Management and Treatment* (+0.73), **lisinopril *Indications and Usage* (+0.18)** |

The final prompt for q67 contains six blocks. Every one is on-topic, and each
is tagged with the sub-question it answers:

```
[1] hypertension         Introduction              sub-questions 1, 2
[2] hypertension         Management and Treatment  sub-question 3
[3] lisinopril           Indications and Usage     sub-question 3   <- the fix
[4] cardiovascular dis.  Risk factors              sub-questions 4, 2
[5] cardiovascular dis.  Risk factors > Age        sub-questions 2, 4
[6] hypertension         Complications             sub-questions 2, 4, 1
```

### q65 — fixed, but NOT by fixing dilution

> *"What lifestyle changes reduce cardiovascular risk, and which blood pressure
> medicines are used?"*

q65 passes the top-5 check and fails the prompt-level check. Investigating why
turned up a **pre-existing context-builder bug, unrelated to decomposition**:

- The required chunk, hypertension *Management and Treatment*, is **rank 2**
  after reranking.
- Lost-in-the-middle ordering deals rank 2 to the **last** position of the
  prompt, by design.
- The 8000-character context budget truncates **from the end**.

So the second-best chunk is always the first one the budget cuts. Measured on
q65: with `CONTEXT_ORDERING=reranked` (the default) the prompt is truncated and
*Management* is missing; with `score_sorted` it is present.

Decomposition passes q65 only because the merged context has a different
composition. The reason for the failure is therefore not dilution, and this
fix should not be credited as one. The truncation bug is left in place in this
step, because changing the context builder would move every baseline in the
project and blur this before/after. It is recorded as a follow-up.

### q43 — still failing, and outside this layer's reach

> *"What is the first medicine offered for type 2 diabetes and how is it
> dosed?"*

The required chunk is metformin *Dosage*. Decomposition gets the metformin
document into the prompt, but only its *Indications* section. The second
sub-question is anchored to `(first medicine offered type 2 diabetes)`, which
never names metformin. So the retriever has no way to aim at metformin's dosing
section.

This is a **two-hop** question: first learn from the retrieved text that the
answer is metformin, then retrieve metformin's dosing. That needs a follow-up
query conditioned on retrieved content, which is exactly the iterative
behaviour this layer is scoped to exclude. q43 marks where a deterministic,
non-iterative decomposition stops.

---

## Three design decisions the measurements forced

None of these were in the first draft. Each was added because a measurement
showed the simpler version made something worse.

### 1. Topic anchoring — without it, decomposition is worse than nothing

Splitting a question strands its pronouns. Measured before anchoring existed:

| Sub-question, as split | What it retrieved |
| --- | --- |
| `what medication is typically used to manage it?` | seasonal allergies, anxiety disorders, low back pain |
| `how is it dosed?` | albuterol, sumatriptan |
| `how are they dosed?` | albuterol, sumatriptan, metformin *Adverse Reactions* |

Merging those results would have injected wrong-drug content into the answer. So
a sub-question that cannot stand alone gets the question's topic appended. That
covers any sub-question with a dangling pronoun (*it, its, they, that…*) or with
fewer than three content words. The topic is the first clause's content words,
found by filtering out question words, auxiliaries and stopwords, with no
parsing and no model. The reader always sees their own wording; only the
retriever sees the anchor.

**Selective, not universal, and that is a measured trade.** Anchoring *every*
later sub-question was run against the same checks:

| | Bundled assertions | Bundled albuterol probe |
| --- | ---: | --- |
| Selective anchoring (default) | **7/8** | albuterol **out** |
| Anchor everything | 6/8 — **q41 regresses** | albuterol **in** |

q41's second clause, `how is treatment started and stopped?`, finds the
sertraline *Dosage* section on its own. With `SSRI used anxiety disorders`
appended it drifts to the patient-facing overview. q41 is a formal assertion and
the albuterol wording is an ad-hoc probe, so selective anchoring stays the
default.

A known weakness: the anchor carries the first clause's predicate as well as
its subject. For *"What are the warning signs of a migraine and how is it
managed?"* the anchor is `warning signs migraine`, not `migraine`. A
noun-phrase extractor would fix that, at the cost of a parser dependency.

### 2. Fair-share merge — the budget is a cap, not a quota

Cross-encoder scores from different queries are on different scales, so the
merge never compares them. It deals each sub-question's rank-1 chunk, then each
one's rank-2, and so on.

Dealing until the 8-block budget was full admitted a **seasonal allergies —
Management** chunk into the hypertension answer: sub-question 3's third-best,
which had cleared its own gate. Filling leftover slots from deeper ranks put the
same chunk straight back, because the leftovers *are* the tail. The final rule
gives each sub-question at most `MAX_CONTEXT_BLOCKS // n` chunks, and unused
slots stay unused.

### 3. The whole question decides whether to answer

The first version gated each sub-question separately. That **dropped code-level
refusals from 4/7 to 3/7**. q48, *"Which vaccines are recommended for COVID-19
and how many doses are needed?"*, is refused as a whole. But its first clause
alone matches the Vaccine article well enough to clear the floor, and one
passing sub-question was enough to let the whole question through.

That is structural, not a threshold to re-tune:

1. *n* sub-questions give the gate *n* chances to pass instead of one.
2. `POOL_FLOOR` was calibrated on whole questions, and short single-intent
   queries score systematically higher on a cross-encoder.

So the whole question is scored once, against the calibrated floor, before any
sub-question is retrieved. **Decomposition decides which chunks reach the
prompt, never whether the system answers.** Refusal behaviour is identical to
the single-pass path by construction. The per-sub-question floor survives only
as a filter: a junk sub-question contributes nothing.

---

## Re-verification against everything already measured

| Check | Criterion | Before | After |
| --- | --- | ---: | ---: |
| Coverage sweep | stay 28/28 | 28/28 | **28/28** — none of the 28 questions is decomposed; rerank scores identical |
| Unanswerable, refused by the gate in code | 4/7 or better | 4/7 | **4/7** — same four questions |
| Section assertions, bundled | the key test | 5/8 | **7/8** |
| Section assertions, single-intent | no regression | 8/8 | **8/8** |
| Cross-domain leakage, context stage | stay 0% | 0.0% (16) | **0.0% (16)** |
| Ambiguous questions drawing on both domains | stay 2/3 | 2/3 | **2/3** |
| Unit tests | all pass | 274 | **319** (45 new) |
| Live end-to-end on q67 (Gemini, one call) | generation path works | — | all four parts answered, lisinopril *Indications* cited, mandated closing line present, 5/5 citations verified |

**Leakage gets a side benefit.** The two-domain questions come out more
balanced, because each domain's half of the question gets its own retrieval
pass:

| Question | Domains in prompt, OFF | Domains in prompt, ON |
| --- | --- | --- |
| leak_both_01 | law ×6, med ×1 | law ×4, med ×3 |
| leak_both_02 | med ×4, law ×2 | law ×3, med ×3 |
| leak_both_03 | med only | med only — the step-20 gap, unchanged |

`domain_leakage.py` needed one correctness fix to stay valid. Its context stage
rebuilt the prompt from a direct `select_by_tier()` call on the whole question.
Once decomposition exists that is no longer the prompt a decomposed question is
answered from, and under `--generate` its `[n]` citations would have been
resolved against the wrong block list. The script now takes both stages from
one pipeline call.

---

## Rephrasing stress test (omeprazole / albuterol) — decomposition does not help

Only two of the three step-4 wordings per document were ever written down. The
third is not reconstructed: inventing it would make this comparison look more
complete than it is. One new **bundled** wording per document is added, so the
set includes at least one case where decomposition actually runs.

| Document | Wording | OFF | ON | Split? |
| --- | --- | --- | --- | --- |
| omeprazole | original | in (−1.37) | in (−1.37) | no |
| omeprazole | *"Name a treatment for heartburn"* (recorded failure) | **out** | **out** | no |
| omeprazole | *"What causes heartburn and which drug treats it?"* (new) | out | **in (−6.40)** | yes |
| albuterol | original | in (−0.16) | in (−0.16) | no |
| albuterol | *"What drug opens the airways quickly?"* (recorded failure) | **out** | **out** | no |
| albuterol | *"What triggers asthma attacks and what drug opens the airways quickly?"* (new) | in (−6.91) | **out** | yes |

**The two recorded failures are unchanged, and that was predictable.** They are
single-intent questions, so decomposition never runs on them. Their failure is
score depth: the reranker collapses on vocabulary the label does not use
("heartburn", "opens the airways"). Dilution across sub-intents plays no part.
Splitting a question cannot supply a word the document lacks. Query expansion or
a better reranker remain the relevant fixes (SUMMARY.md, *What to try next*).

**On the two new bundled wordings, the result is one win and one loss.** The
loss is instructive. The albuterol question's second clause is, word for word,
the recorded-failure wording. Inside the bundle, "asthma" gave the reranker the
context it needed. Splitting removed that context, and the clause is
syntactically self-contained, so it is not anchored. Anchoring everything would
recover it and cost q41 (see *Topic anchoring*).

---

## The detector against the hand labels

The rules agree with the hand-assigned `intent_group` on **14/16**. Both
disagreements go the same way:

| Question | Hand label | Detected |
| --- | --- | --- |
| q33 *"What is the starting dose of sertraline for panic disorder **and why is it lower**?"* | single | 2 parts |
| q36 *"How soon can a second dose of sumatriptan be taken **and what is the 24 hour maximum**?"* | single | 2 parts |

Read plainly, both are two questions, so the labels are arguably the error. The
labels were assigned to study *section* selection, and both questions happen to
target a single section (*Dosage*), which is likely why they were grouped as
single. It costs nothing either way: both pass with decomposition off and on.

## The optional LLM fallback — measured, and off

Across all 95 questions in the project (67 eval + 28 coverage), the rules split
20 and would consult the model on **2**:

- q05, *"What is the difference between a reliever inhaler and a controller
  inhaler in asthma?"*
- q39, *"I have asthma and need a painkiller. Which common painkiller might
  trigger an attack?"*

Gemini classified both as **single-intent**, the same as the rules. On this
corpus the call changes no outcome, so it stays off. It would add a model
dependency for no measured benefit.

## Two splitter bugs found on the leakage set, not the eval set

The eval set passed cleanly. The legal questions broke two assumptions:

1. **Introductory phrases were emitted as sub-questions.** *"Under the Federal
   Arbitration Act, when is…"* produced the "sub-question" *"Under the Federal
   Arbitration Act?"*. The same happened with context-setting statements such
   as *"Courts have considered X; what did they hold…"*. A clause that is not
   itself a question is now folded forward into the question after it.
2. **The user's words were rewritten.** A rejected boundary was re-joined with a
   hard-coded "and", turning *"unfair **or** deceptive advertising"* into
   *"unfair **and** deceptive advertising"*. The split now keeps the original
   separators. A layer that claims only to split must never change what was
   asked.

Both are pinned by tests. Neither changed any of the 20 eval-set splits.

---

## Cost

| | Retrieval passes | Latency |
| --- | ---: | --- |
| Single-intent question | 1 | unchanged — the only added work is a regex match (~0.1 ms) |
| Decomposed question | 1 whole + *n* sub-questions (mean *n* = 2.2) | ~3.1× single-pass (754 → 2349 ms mean, this machine) |

Only multi-intent questions pay, and they pay in proportion to how many parts
they have. `DECOMPOSITION_MAX_SUB_QUESTIONS` (default 4) bounds the worst case.
Clauses past the cap are folded into the last sub-question, not dropped.

## Configuration

| Variable | Default | Controls |
| --- | --- | --- |
| `USE_QUERY_DECOMPOSITION` | true | The whole layer |
| `DECOMPOSITION_MAX_SUB_QUESTIONS` | 4 | Retrieval-pass budget per question |
| `DECOMPOSITION_ANCHOR_MAX_WORDS` | 6 | Length of the topic anchor |
| `DECOMPOSITION_MIN_STANDALONE_WORDS` | 3 | Below this (or with a pronoun), a sub-question is anchored |
| `DECOMPOSITION_MIN_CLAUSE_WORDS` | 3 | A rejected clause this long is flagged ambiguous |
| `DECOMPOSITION_LLM_FALLBACK` | **false** | The one optional classifier call |

## Follow-ups this step surfaced but deliberately did not take

- **Context-budget truncation drops the rank-2 chunk first** (q65, above).
  Fix: apply the character budget in best-first order, *then* reorder for
  position bias. This is a context-builder change and needs its own
  before/after.
- **Two-hop questions** (q43) need retrieval conditioned on retrieved content.
  That is iterative retrieval proper, and is out of scope for a layer defined
  as decompose → retrieve → merge.
