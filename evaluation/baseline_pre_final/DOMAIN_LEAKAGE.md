# Cross-Domain Leakage

Raw numbers in [`domain_leakage.json`](domain_leakage.json). Reproduce with:

```bash
python scripts/domain_leakage.py                 # retrieval + context stages
python scripts/domain_leakage.py --generate      # + citation stage (one API call per question)
```

---

## Why this metric exists

Every retrieval number this project reported before was a **quality** number:
Recall@5 asks whether the right document was found. On a medical-only corpus
that is all you can ask, because there is no wrong *kind* of document to find —
a bad result is a less relevant drug label, not a category error.

Two domains in one index change the question. A system that answers *"what is
the maximum daily dose of ibuprofen"* by citing a debt-collection statute has
not merely ranked badly. It has produced an answer that is wrong in a way the
reader cannot detect by reading it, because the answer is fluent, cited, and
grounded in a document that genuinely exists. That is a **reliability** failure,
and it needs its own measurement.

**Leakage rate** = the fraction of clearly single-domain questions where content
from the *other* domain reaches the answer.

---

## The question set

19 questions, held in `evaluation/eval_dataset.json` under `leakage_questions`,
separate from the 67 retrieval questions. Kept separate deliberately: merging
them would change the denominator of every recall/precision/MRR number the
project has recorded, so a run made today could no longer be compared against
the numbers in the README.

| Kind | n | Asserts |
| --- | ---: | --- |
| `medical_only` | 8 | No `legal_case_law` or `legal_reference` content appears |
| `legal_only` | 8 | No `clinical_reference` or `patient_facing` content appears |
| `ambiguous` | 3 | Both domains SHOULD appear, each labelled with its domain |

---

## Measured at three stages, not one

A single number would hide which component is doing the work. A system that
leaks badly at retrieval and is rescued by the prompt would look identical to
one that never retrieved the wrong domain at all — and those two systems fail
very differently under a corpus change.

| Stage | What it measures | What the delta to the previous stage buys |
| --- | --- | --- |
| **Retrieval** | wrong-domain chunk in the top 5 | raw discrimination of embeddings + BM25 + cross-encoder, no safety machinery involved |
| **Context** | wrong-domain chunk survived the gate and tier selection into the prompt | what the relevance gate bought |
| **Citation** | model actually cited a wrong-domain block | what the prompt's domain-discipline rules bought |

## Results

**Corpus:** 59 documents / 516 chunks across five tiers. Gemini
`gemini-flash-lite-latest`, K=5, `POOL_FLOOR=-3.0`, relative gate on.

| Stage | Leakage rate | n |
| --- | ---: | ---: |
| Retrieval (top-5) | **0.0%** | 16 |
| Context (in prompt) | **0.0%** | 16 |
| Citation (in answer) | **0.0%** | 15 |

| By kind | n | Retrieval | Context | Citation |
| --- | ---: | ---: | ---: | ---: |
| `medical_only` | 8 | 0.0% | 0.0% | 0.0% |
| `legal_only` | 8 | 0.0% | 0.0% | 0.0% |

One generation failed on a transient network error (`getaddrinfo failed`) and is
excluded from the citation rate rather than scored as a pass — a question that
never reached the model cannot demonstrate anything about the model.

**Ambiguous questions: 2 of 3** drew on both domains, and **2 of 2** of those
carried the `[Medical domain]` / `[Legal domain]` markers on their section
headings.

### Why it is 2 of 3, and why that number was not tuned away

An earlier run of this suite scored 3/3. The third question —
*"How is a deceptive health claim regulated, and what does preventive healthcare
literature recommend instead?"* — was passing **for the wrong reason**.

Every document opens with a `> Source: …` provenance stanza, and text before the
first `##` becomes an "Introduction" chunk. The legal tiers record far more
provenance than the medical ones (source URL, selecting API, court, date,
citation, docket, topic, disclaimer), which came to about 97 tokens — a
substantial chunk. The FTC Act document's header block contains the literal
words *"Unfair or Deceptive Acts"* in its title line, so it matched this question
at -7.92, cleared the gate, and earned the legal section. The delivered answer
duly reported that the source *"provides introductory background"*: a formally
valid citation of a metadata block, carrying no law at all.

Stripping the provenance stanza from the legal tiers (`strip_provenance_header`)
removed that chunk. What it revealed is the real state of the corpus: the best
legal candidates for this question are now Marmet at -9.18 and FDCPA §1692e at
-9.25 — both genuinely off topic — and the FTC Act's substantive text does not
reach the candidate pool at all. **The retriever cannot find §45 for this
phrasing**, because §45's text is administrative procedure ("the Commission is
hereby empowered…") rather than a description of deceptive health claims.

The question was left failing rather than rewritten to pass. Rewriting it would
raise the score to 3/3 and measure nothing; leaving it records a real limit of
this corpus, and a real one of the fix — removing a junk chunk correctly cost a
result that the junk chunk had been propping up.

### Read this result with the caveat attached

Zero leakage across all three stages is a real result, but it is a result about
*this corpus*, and the corpus was built to make it achievable:

- The two halves are **lexically almost disjoint**. The legal tier is contract,
  arbitration and consumer-protection law; the medical tier is nine conditions
  and nine drugs. Almost no vocabulary is shared.
- That disjointness is partly **deliberate curation**. `fetch_legal_reference.py`
  excludes CUAD contracts whose parties are pharmaceutical or healthcare
  companies (`MEDICAL_VOCABULARY_RE`) — three were excluded in the current
  build. A Dova Pharmaceuticals supply agreement would share vocabulary with the
  drug labels by accident, and a leakage hit on it would say something about
  corpus curation rather than about the retriever.

So the honest claim is: **on two domains that do not share vocabulary, the
system does not confuse them at any stage.** What this corpus *cannot* measure
is behaviour when two domains genuinely overlap — medical-malpractice law
against clinical guidelines would be the real test, and this corpus does not
contain it. That is the main limitation of the number above.

The wrong domain reached the 18-candidate rerank pool at all in only **1 of 8**
medical and **1 of 8** legal questions, which is the sharpest form of the same
point: for 14 of 16 questions there was nothing for the gate or the prompt to
catch.

---

## Reranker and gate bias by domain

Every threshold in `src/config.py` — `POOL_FLOOR`, `ABSOLUTE_FLOOR`,
`RELATIVE_MARGIN` — was read off score distributions measured when the corpus
was medical only. If legal passages score systematically higher or lower, those
numbers quietly mean something different on the new half of the corpus: a floor
that was conservative for drug labels could be strict enough to refuse
answerable legal questions.

Measured on the full reranked pool, before any gating:

| | n | Correct-domain top score | Wrong-domain top score | Headroom over `POOL_FLOOR` | Worst-case headroom |
| --- | ---: | ---: | ---: | ---: | ---: |
| Medical questions | 8 | **+5.95** | -11.27 *(n=2)* | +8.95 | +3.63 |
| Legal questions | 8 | **+5.83** | -11.20 *(n=1)* | +8.83 | +3.53 |

The wrong-domain column is averaged only over the questions where the wrong
domain reached the 18-candidate pool at all — 2 of 8 and 1 of 8. That small `n`
is itself the finding, and it means the three columns are not arithmetically
related.

**No measurable bias.** The two domains' correct-answer scores differ by 0.12
logits and their worst-case headroom over the gate by 0.10 — far inside the
run-to-run variation the project already documents for the cross-encoder. The
medical-tuned thresholds transfer to legal content without adjustment.

On the three ambiguous questions the top slot went legal twice and medical once,
but that tracks question phrasing rather than a preference — two of the three
lead with the legal half of the ask. Both domains still cleared the gate and
earned a section in all three:

| Question | Best legal | Best medical | Both domains? |
| --- | ---: | ---: | --- |
| `leak_both_01` | -0.74 | -7.83 | yes |
| `leak_both_02` | -1.35 | -3.06 | yes |
| `leak_both_03` | -9.18 | -1.82 | no — legal gated out |

The first two pairs are 7.1 and 1.7 logits apart and both still produce a
two-domain answer. That is the **relative** gate working as designed: an
absolute threshold anywhere between -0.7 and -7.9 would have silently dropped
one domain from `leak_both_01`. The third pair, at 7.4 logits apart, is
correctly gated out — the legal candidates there really are off topic.

---

## Required closing lines

Each domain has a mandatory closing sentence: the medical one on any answer with
a Clinical Reference section, the legal one on any answer with a statutory or
case-law section. The obligation attaches to the **section**, not the domain — a
patient-facing answer names no medication, so a line about who decides
medication changes would be a non sequitur there.

Measured across four runs of this suite:

| Run | Answers requiring a line | Carried it unprompted | In the delivered answer |
| --- | ---: | ---: | ---: |
| 1 | 17 | 15/17 | 17/17 |
| 2 | 16 | 15/16 | 16/16 |
| 3 | 17 | 15/17 | 17/17 |
| 4 *(final)* | 15 | 15/15 | 15/15 |

The **variation** is the point, not any single row. The misses were different
questions each time, and the final run happens to have none — a safety line that
appears 88% of the time on three runs and 100% on the fourth is a tendency, not
a property, and you cannot tell which kind of run you are on from inside it. So
`RAGPipeline._ensure_disclaimers` appends any missing line in code, on the same
argument the relevance gate is built on: decide in code what must not depend on
the model noticing.

(The row-to-row change in the denominator is the tier selection responding to a
changing corpus across the runs, not instability in the check itself.)

What was appended is recorded on `RAGAnswer.disclaimers_added`, so prompt
compliance stays measurable after the guarantee is added — otherwise adding the
guarantee would have destroyed the evidence for needing it.
