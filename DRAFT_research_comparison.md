<!--
DRAFT for review - NOT yet in README.md.
Proposed placement: a new §12 at the end of the README, after "11. Known limitations".
Delete this file once the wording is approved and moved into the README.
-->

## 12. How this compares to published research

This section is positioning, not a scoreboard. It makes no claim to outperform
any published system — at 59 documents that comparison would not mean anything.
What it does claim is narrower: several failure modes documented in current
retrieval research showed up here too, at a scale small enough to trace each one
to a cause.

### Findings from the literature, checked at small scale

| Published finding | What this project measured | Verdict |
| --- | --- | --- |
| **RRF is not parameter-free, and a tuned convex combination beats it** — Bruch, Gai & Ingber, *An Analysis of Fusion Functions for Hybrid Retrieval* (ACM TOIS, 2023) | Without a reranker, convex fusion at α = 0.7 beat RRF (k = 60) on every metric (Recall@5 0.983 vs 0.975, MRR 0.992 vs 0.983), and RRF at k = 10 lost recall (0.966 vs 0.975) | **Consistent in direction.** But the gap is one question out of 59, and α was tuned on those same 59 questions |
| **Scoring more candidates with a cross-encoder has diminishing returns and can hurt** — Jacob et al., *Drowning in Documents: Consequences of Scaling Reranker Inference* (2024) | Pools of 10 / 20 / 40 candidates: identical recall, precision 0.820 / 0.803 / 0.800 | **Consistent in direction, within noise** on quality. The ~2.5× latency saving at 10 is the robust result |
| **LLMs use information at the edges of the context better than in the middle** — Liu et al., *Lost in the Middle: How Language Models Use Long Contexts* (TACL, 2024) | Implemented the edge-first ordering; three hand-checked questions produced identical sources and facts under both orderings | **Not reproduced.** Three questions and at most 8 context blocks are too little to detect a position effect either way |

Two results go further than confirming the papers — and both matter more than
the agreements do:

- **With a cross-encoder downstream, RRF's `k` stops mattering at all.**
  k = 10, 30, 60 and 100 give identical results to three decimals. The pool
  already contains every relevant document (pool recall 1.000), and the reranker
  re-sorts it from scratch, so the fusion order is thrown away. Whether that
  holds depends on pool recall, which on a real corpus is well below 1.
- **The lost-in-the-middle ordering had a measured cost, even though its benefit
  was not measurable.** It moves the second-best chunk to the end of the prompt,
  which is exactly where the context budget truncates — the reason q65 failed its
  section assertion (§11). A technique adopted because a paper recommends it can
  interact with the rest of a pipeline in ways the paper never tested.

### Where the process is comparable — rigor, not outcome

The comparable part is method: measure, diagnose, fix, re-measure, and report
what the fix broke. The relevance-gate fragility case is the clearest example.

1. **Measured.** With an absolute per-tier threshold of −3.0, two hand-judged
   chunks sat 0.02 apart with opposite verdicts: sumatriptan *Adverse Reactions*
   at −3.23 (irrelevant to a question about cold symptoms) and lisinopril dosing
   at −3.25 (exactly what a question about first-line blood-pressure drugs asked
   for). q67 cleared the threshold by 0.23, and reformatting the reranker's input
   moved it by 0.36 — enough to flip it.
2. **Diagnosed.** Cross-encoder logits have no stable absolute meaning. A
   four-part question drags every candidate's score down together; what stays
   informative is each chunk's gap to the best chunk in the same retrieval.
3. **Fixed.** A relative gate: keep chunks within a margin of the pool's best.
4. **Re-measured — and the fix broke something.** Code-level refusals on the 7
   unanswerable questions fell from 4/7 to 1/7. On an unanswerable question every
   candidate is equally poor, so every gap is near zero and a relative rule
   admits the whole pool.
5. **Fixed again, re-measured.** Two gates with separate jobs: an absolute floor
   on the pool's *top* score decides whether to answer at all; the relative rule
   decides what to keep. Refusals returned to 4/7, and coverage stayed 28/28.

The dated record of every stage, each re-measured on the current corpus, is in
`evaluation/results/relevance_gate_history.md`. The same pattern recurred in the
query-decomposition work (§7d): gating each sub-question separately dropped
refusals to 3/7, and scoring the whole question restored 4/7.
`evaluation/results/decomposition.json` records the final state — 4/7 with
decomposition off and 4/7 with it on; the intermediate 3/7 run was overwritten
there, and is documented in the gate history instead.

The same habits run through the rest of the project: null results are reported
(three of the five research-motivated changes in §7b made no measurable
difference), ablations are run off and on in the same process, a single-intent
control group separates "the reranker is weak" from "multi-intent queries dilute
it", and choices tuned on the test set are labelled as such.

### What published benchmarks have that this project does not

- **Scale.** MS MARCO's passage-ranking collection holds about 8.8 million
  passages; BEIR spans 18 datasets. This corpus is 59 documents and 516 chunks —
  small enough that every relevant document fits in a 10-candidate pool, a regime
  real retrieval systems do not operate in. Several results here (pool size,
  fusion `k`) are artefacts of that.
- **Independent, expert ground truth.** Benchmark relevance labels come from
  trained annotators, at scale, separately from the systems being evaluated. The
  67 retrieval and 19 leakage questions here were written by the person who
  built the system, which risks unconsciously writing questions it handles well.
  Section assertions were checked against the source text, but not by anyone
  independent.
- **Real documents in every tier.** The clinical-reference and patient-facing
  documents are original text written for this project in the *style* of drug
  labels and health pages — not real labels. Only the Wikipedia and legal tiers
  are real published text.
- **Statistical power.** One question is 1.7 points of recall. There are no
  significance tests or confidence intervals, and many differences reported here
  are a single question wide.
- **Held-out evaluation.** Some thresholds, and the convex α, were chosen by
  looking at scores from the same questions they are evaluated on. There is no
  separate tuning split.
- **Peer review and independent replication.** Nobody outside this project has
  checked these numbers.

This project is not a research contribution and does not claim to outperform
published systems. Its value is in applying, at a scale I could personally
verify end-to-end, the same failure modes and methodology used in current
retrieval research.
