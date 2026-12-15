# DomainRAG: Oncology Hybrid Search Knowledge Engine

A retrieval-augmented generation system over **real, published oncology
sources** — NCI PDQ summaries in both the patient and health-professional
versions, FDA drug labels, MedlinePlus health topics, open-access research
articles and ClinicalTrials.gov registry records — combining **dense vector
search**, **BM25 keyword search**, **Reciprocal Rank Fusion** and
**cross-encoder reranking**, then generating an answer that is strictly
grounded in the retrieved passages, cited back to them, and **reported, never
recommended**.

The core runs as Python scripts in a terminal, with nothing else to
install or host. An optional service and web dashboard (FastAPI and React,
`service/` and `web/`; see `docs/ARCHITECTURE.md` and `docs/RUNBOOK.md`) sit
on the same pipeline, and a `docker-compose.yml` runs them together. They add
no behaviour of their own: the answer, its citations and its refusals come
from the same code the terminal demo runs.

**Scale (default oncology corpus):** 4,170 documents across 5 tiers → 81,329 chunks (v1.2.1), 9,484,018 indexed words ·
16 cancer types, largest 11.4% of the corpus ·
24-question regression sweep · 150+ chunk-grounded, 22 unanswerable and 10
multi-factor evaluation questions · 1,451 unit tests (plus 174 integration). Every document is
about cancer; nothing else is indexed. Every document is real published text
with its source URL and licence recorded. Numbers: [`SCALE_REPORT.md`](evaluation/results/SCALE_REPORT.md).

<!-- final-run:status:begin -->
> **Release status: `v1.0`.** Final battery of 62 fixed questions, each answer read and judged by hand: **36/62 (58.1%) [0.457, 0.695]** passed (3 showed something wrong, 15 were withheld or declined, 8 were incomplete). On the questions whose subject is verified absent from the corpus, **gate-only** refusal was 0/16 (0.0%) [0.000, 0.194] and **end-to-end** refusal was 14/16 (87.5%) [0.640, 0.965]. Self-correction is **off** by default. Results by category with intervals, the known-limitations list, the post-battery changes and what this system is not: [`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md).
<!-- final-run:status:end -->

<!-- v12-quality:status:begin -->
> **v1.2: corpus-wide data-quality repairs.** Each defect class was found across all 4,172 documents and fixed once, in the cleaner that caused it, then checked against the raw download (19,185 words removed, 3,826 inserted: restored units, every one present in the raw text). The index was rebuilt once: 85,323 chunks (was 85,328). 1 of 200 previously retrievable questions lost their expected document. **Re-run of a seen battery** (the v1.0 questions, unchanged): **37/62 (59.7%) [0.473, 0.710])**, against 36/62 in v1.0; this set was seen during development, so it only shows the rebuild did not move it. **Held-out set** (62 questions, written and committed before any run): **48/62 (77.4%) [0.656, 0.860])**. **Synthetic** (SYNTHETIC, retrieval only, n=125): source chunk in the top 5 for 110/125 (88.0%) [0.811, 0.926]. Gate-only refusal on verified-absent questions was 0/16 (0.0%) [0.000, 0.194] and end-to-end 16/16 (100.0%) [0.806, 1.000] (held-out). No wrong answer was shown in either battery. The one-reader hand verdicts, what was fixed and what was not, and what this cannot guarantee: [`DATA_QUALITY_REPORT.md`](evaluation/results/DATA_QUALITY_REPORT.md). Figures elsewhere in this README that were not re-measured on the rebuilt corpus describe the corpus before it (85,328 chunks).
<!-- v12-quality:status:end -->

<!-- v13-status:begin -->
> **v1.3: final close-out.** Index `857e37f9dd71bb68`, 81,329 chunks. Re-run of the seen 62-question battery (not an unseen test): **36/56 (64.3%) [51.2%, 75.5%]** of the 56 answers the provider completed passed (6 run incomplete, never scored as passes). New partly-synthetic held-out set of 70 questions, committed before it ran: **47/62 (75.8%) [63.8%, 84.8%]** of 62 judged (7 run incomplete). Synthetic chunk-grounded set (retrieval only, model-written questions): source chunk in the top 5 for 101/125 (80.8%) [0.730, 0.867]. One reader judged everything; the answers passed on a mechanical rule were not individually read. Every item of the close-out with its status and evidence: [`CLOSEOUT_REPORT.md`](evaluation/results/CLOSEOUT_REPORT.md). Details, the twelve limitations and the failures in full: [`STAGE_E_REPORT.md`](evaluation/results/STAGE_E_REPORT.md), [`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md), [`DIFFERENTIATION_REPORT.md`](evaluation/results/DIFFERENTIATION_REPORT.md).
<!-- v13-status:end -->

<!-- v121:status:begin -->
> **v1.2.1: provenance lines out of indexed text, titles as the source states them.** Header-only chunks (3,916 of 85,323) reached the final context for 23.2% of 82 questions, so the `> Source:` stanza is no longer chunked (it stays in the document file and manifest). The index was rebuilt once: **81,329 chunks**, version `857e37f9dd71bb68`; 719 DailyMed titles are stored as DailyMed lists them. Checks on all chunks and documents: 0 unrecoverable, 0 metadata or vector mismatches, 0 body words lost. Retrieval regression: 1 of 200 previously retrievable questions lost (0.5%; limit 5%). Retrieval-only passes are identical question by question before and after: **battery re-run of a seen set 23/38 (60.5%) [44.7%, 74.4%]; new partly-synthetic held-out set (60) 24/32 (75.0%) [57.9%, 86.7%]**. Generation subset of 25: 19 of 23 judged passed (82.6%) [62.9%, 93.0%] by one reader. Details and limits: [`STAGE_A_REPORT.md`](evaluation/results/STAGE_A_REPORT.md), [`STAGE_B_REPORT.md`](evaluation/results/STAGE_B_REPORT.md), [`STAGE_C_REPORT.md`](evaluation/results/STAGE_C_REPORT.md). Figures elsewhere in this README measured at 85,323 or 85,328 chunks describe earlier builds.
<!-- v121:status:end -->


> **This is categorically not a diagnostic or treatment-planning tool.** It
> reports what PDQ documents say about a cancer type, a stage, a biomarker or a
> treatment history. It does not have, and cannot have, the complete clinical
> picture a treatment decision requires, and every answer that touches
> treatment says so.

> **History.** The project began as ClinicalRAG (hand-written drug labels and
> patient pages), became DomainRAG when a legal domain was added to measure
> cross-domain leakage, and was then narrowed to oncology on a mentor's advice
> to focus on one topic. Both earlier corpora are **archived, not deleted**
> (`data/documents/archived/`), and every result measured on them is labelled
> as such below. §7–§7d and the gate history were measured on the archived
> general-medical + legal corpus; §7e is the oncology corpus.

---

## 1. Problem statement

An LLM asked a cancer treatment question will answer it. That is the problem.
It will produce a fluent, confident treatment plan for "stage II HER2-positive
breast cancer" whether or not any source supports it, and a plausible treatment
plan stated with authority is worse than no answer at all.

Retrieval-augmented generation addresses this by forcing the model to answer
from documents you control, and by making every claim traceable to a source.
NCI's PDQ summaries are the right documents for that: public domain, maintained
by NCI editorial boards, and published at two reading levels. But naive RAG has
failure modes of its own, and this project is built around five of them.

**1. Semantic search alone misses precise terms.** A bi-encoder maps text into a
vector space where "the cancer came back" sits near "recurrent disease" —
exactly what you want for paraphrased questions. But it also blurs `EGFR
L858R`, `stage IIIB`, `FLT3-ITD` and `MSI-H` into their neighbourhoods, and in
oncology those tokens ARE the question: stage IIIA and stage IIIB have
different treatment sections. BM25 has the opposite profile: it matches literal
strings and cannot generalise at all. So the system runs both and fuses them.

**2. Careless chunking creates false context — and this project measured it
happening.** On the NSCLC professional summary, a small leftover of the
*first-line* therapy section was merged into the following section, so
*second-line* options were indexed under a first-line heading. The model then
reported docetaxel and ramucirumab as options for newly diagnosed stage IV
disease — citing a real block. No downstream component could detect it; a
manual read of the answer against its source did (§5.0, §7e). Chunk boundaries
and chunk labels are safety properties, not formatting.

**3. Citations can be fabricated.** Asking a model to cite its sources produces
citations. It does not produce *correct* citations. This system verifies them
after generation.

**4. A retriever cannot return nothing — so it returns the nearest wrong thing.**
Nearest-neighbour search always has a nearest neighbour. Ask about small cell
lung cancer in a corpus that has only NON-small cell lung cancer and you get the
NSCLC summary, ranked and scored, and an obliging model will write an answer
from it. The answer is fluent, cited, and grounded in a document that really
exists — about a different disease. In an all-oncology corpus this is sharper
than it was across medicine and law, because every cancer question looks
topically relevant to every cancer document (§7e measures exactly that).

**5. A question that names several clinical factors reads like a case — and
invites a synthesis the documentation never made.** "Stage II, HER2-positive, no
prior chemotherapy" bundles three factors that dilute each other in a single
reranking pass, and a model given sources about each will happily join them:
"PDQ lists X for stage II and Y for HER2-positive disease, *so* this patient's
treatment is X plus Y". That last step is clinical reasoning, presented with
the documentation's authority but without its evidence. The multi-factor layer
(§7e) retrieves per factor, reports per factor, and allows a "How These Factors
Connect" statement **only where a single source states the combination** —
which blocks qualify is decided in code, not by the model.

**That boundary is a design decision, not a missing feature.** The system
connects documented facts; it does not weigh them into a recommendation. A
system that did weigh them would need the patient's full clinical picture,
validated reasoning and clinical accountability — none of which a retrieval
system over public summaries has, or should pretend to.

**Non-goals.** This is a retrieval and generation core, not an agent, not a
product. There is no API layer, no persistence beyond index files, and no UI.
That scope is deliberate — the interesting engineering is in the retrieval
pipeline, and wrapping it in a web service would add surface area without adding
substance.

---

<!-- diff-evidence:begin -->
## 1b. What this project does differently (and what the evidence does not show)

Generated from [`docs/reference/what-is-different.large.md`](docs/reference/what-is-different.large.md); every figure is resolved from the results file named beside it. Figures measured on an earlier corpus size say so. The comparison arms are in [`evaluation/results/DIFFERENTIATION_REPORT.md`](evaluation/results/DIFFERENTIATION_REPORT.md).

This is educational and research software and is not medical advice. This page lists what the project did
differently from a plain retrieval-and-answer setup, the file that holds the evidence for each choice, and the
figure that file contains. Every figure is resolved from its results file when the page is built. A choice is
listed with what its figure does not show, because a figure without its limits reads as more than it is. No
choice here is ranked against published systems: the only comparison made is to a naive baseline on this
corpus, in `evaluation/results/DIFFERENTIATION_REPORT.md`.

### Batteries fixed before they were run

- **What it is.** The question files were written and committed before any output was generated, and a
  question is never edited after its result is seen.
- **Evidence.** `evaluation/final_battery.json`, `evaluation/results/final_battery_scores.json`.
- **Figure.** 62 questions; 36/62 (58.1%) [0.457, 0.695] judged by hand by one reader; 3 showed something wrong. Commit order: the question file was first committed 2026-11-15T20:16, its scores 2026-11-15T20:51.
- **What it shows.** The verdict was not chosen after reading the answers, and the set was frozen first.
- **What it does not show.** That the pass rate carries over to other questions. One reader made every
  verdict. The set has since been re-run, so a re-run of it measures a seen set.

### Hybrid retrieval with a hand-written fusion step

- **What it is.** Keyword search and meaning-based search run separately and are merged by reciprocal rank
  fusion, written in this repository (`src/rrf.py`) rather than taken from a library, then re-scored by a
  cross-encoder.
- **Evidence.** `evaluation/results/fusion_and_pool_experiments.json` (archived corpus),
  `evaluation/results/compare_arms_scores.json` (this corpus).
- **Figure.** On the archived corpus, on the archived corpus (243 chunks, 59 questions) vector-only scored Recall@5 0.983 and MRR 0.975; the default hybrid scored 0.983 and 0.966. On this corpus, the answer-bearing value was in
  the top five for vector-only retrieval in 13 of 24 (54.2%, 95% interval 35.1% to 72.1%) and for hybrid with re-scoring in
  19 of 24 (79.2%, 95% interval 59.5% to 90.8%).
- **What it shows.** How each retrieval arm behaves on questions whose source document is known.
- **What it does not show.** That one arm is ahead: compare the two intervals before reading a difference into
  them, because they are wide at this sample size. The archived-corpus figure shows no difference between
  vector-only and hybrid at that size.

### An answer verifier that checks, not only prompts

- **What it is.** After generation, code checks each number with its unit, each drug, gene symbol and stage,
  the scope of the question, quoted text and every citation against the retrieved passages, and withholds an
  answer it cannot tie to them.
- **Evidence.** `src/answer_verifier.py`, `evaluation/results/verifier_fix_heldout.json`,
  `evaluation/results/final_battery_failure_breakdown.json`.
- **Figure.** on 93 held-out prose answers it withheld 17 (down from 44 before its false-positive fix), and 14 of those 17 were hand-labelled wrongful. on the 62-question battery it withheld 13 drafts and passed 3 answers that showed something wrong.
- **What it shows.** The checks run on every answer and their results are counted.
- **What it does not show.** A number passes when it appears in a cited passage, not when that passage answers
  the question asked. Many withheld drafts were hand-labelled as false alarms, so withholding costs good answers.

### The split-gate finding, written with its dates

- **What it is.** A relevance gate whose floor was chosen on a small corpus. When the corpus grew, the same floor
  stopped separating answerable from absent questions. The history was recorded with the corpus size beside each
  measurement and the floor was left unchanged rather than tuned to look better.
- **Evidence.** `evaluation/results/relevance_gate_history.md`, `evaluation/results/gate_calibration_result.json`.
- **Figure.** measured at 85,328 chunks (before the v1.2.1 re-index): the gate alone refused 6 of 30 questions whose subject is absent, and 0 of 20 false-premise and near-miss ones. the dated history of the split gate is in evaluation/results/relevance_gate_history.md.
- **What it shows.** That a threshold measured at one size cannot be assumed at another.
- **What it does not show.** A working gate. The figure is from the index before the latest rebuild.

### A cross-domain leakage metric

- **What it is.** When a second domain (legal) shared the index, retrieval, context and citations were checked
  for answers drawing on the wrong domain. The legal domain is now archived and is not in the live index.
- **Evidence.** `evaluation/results/domain_leakage.json`.
- **Figure.** on 19 questions (16 single-domain) against the archived medical-and-legal corpus, retrieval leakage 0.0%, context leakage 0.0%, citation leakage 0.0%.
- **What it shows.** The metric exists and was measured on that corpus.
- **What it does not show.** Leakage on the current corpus, which holds one domain.

### A corpus lint and an ingestion quality gate

- **What it is.** Eleven detectors run over every document and chunk; defect classes are fixed once, in the
  cleaner that caused them, and only where a hand-labelled sample showed the detector to be at least 95% precise.
  A document that fails the ingestion gate is not indexed.
- **Evidence.** `evaluation/results/data_quality.json`, `src/corpus_lint.py`, `src/quality_gate.py`.
- **Figure.** 19,185 words removed and 3,826 inserted across 4,172 documents, every inserted word present in the raw download. After the last rebuild, 1 of 200 previously retrievable questions lost their expected document.
- **What it shows.** The repairs are checked word by word against the raw download, and retrieval was
  re-measured after them.
- **What it does not show.** That every defect class is fixed. Classes whose detector was below the precision
  bar stay report-only, and the precision labels come from one reader.

### Self-correction, measured and shipped as an opt-in

- **What it is.** A bounded loop that repairs an answer the verifier would withhold, with a visible list of
  every change. It is off by default and is switched on per request with the Ask page toggle.
- **Evidence.** `evaluation/results/ab_criteria.md` (written before the run),
  `evaluation/results/self_correction_ab_heldout.json`, `evaluation/results/self_correction_ab_heldout_rerun.json`,
  `evaluation/results/self_correction_ab.json`.
- **Figure.** Held-out run: whole-answer withholding 10.6% (17 of 161) to
  1.2% (2 of 161); meaning changed in 1 of 17 changed answers; false corrections
  0 of 17 changed answers (95% upper bound 0.184). Run again: 9.3% (15 of 161) to
  0.6% (1 of 161) with 15 changed answers. First run on the design set, which ran before
  the verifier fix and is superseded as a decision: 30.6% (22 of 72) to
  4.2% (3 of 72), meaning changed in 4 of 22 changed answers.
- **What it shows.** The loop withholds fewer whole answers, and every change can be read.
- **What it does not show.** That the loop is safe to rely on. The false-correction bound the criteria asked for
  could not be reached (could not be evaluated: too few changed answers), many repairs replace a section with a statement that
  the documentation lacks the information, and the rate of changed meaning is not shown to be zero.

### Limitations written from measurements

- **What it is.** The limitations are taken from result files, each with its rate, including the case where the
  system passed a wrong answer.
- **Evidence.** `evaluation/results/FINAL_REPORT.md` (items 22 to 32), `evaluation/results/STAGE_C_REPORT.md`.
- **Figure.** 3 of 62 battery answers showed something wrong and the verifier passed them, among them b-fp-02 (a true dose in the wrong context).
- **What it shows.** Where the checks fail is recorded, not only where they work.
- **What it does not show.** That the list is complete. No clinician has reviewed it.

### What this page does not claim

It makes no ranking against any published system. The only comparison it makes is to a naive
baseline on this corpus, with synthetic and partly synthetic questions, one non-clinician reader, and no
independent expert review.
<!-- diff-evidence:end -->

## 2. Architecture

```
                              user question
                                    |
          ORCHESTRATOR  (rag/orchestrator/) - OPT-IN, see "Advanced modes"
          classic (default): passes straight through, unchanged
          adaptive / corrective / full / agentic (experimental): may refuse
            out-of-scope questions, grade and filter the retrieved chunks,
            rewrite the query once, or run the self-correction loop
          it never changes the prompts, gates, verifier or closing notices
                                    |
                  QUERY DECOMPOSITION  (src/decomposition.py,
                                        src/clinical_factors.py)
                  deterministic regex rules - NOT an agent
                  2+ clinical factors -> one pass PER FACTOR, anchored
                    to the cancer type; other cancers' PDQ text dropped;
                    answer sectioned BY FACTOR (see §7e)
                  multi-intent  -> one pass PER SUB-QUESTION (§7d)
                  either way: gate the WHOLE question once first,
                    merge fair-share by rank
                  single-intent -> straight through, unchanged
                                    |
              +---------------------+---------------------+
              |                                           |
      DENSE RETRIEVAL                             SPARSE RETRIEVAL
   all-MiniLM-L6-v2 (384-d)                        rank-bm25 Okapi
   L2-normalized vectors                    shared tokenizer, decimals kept
   FAISS IndexFlatIP                        ("eGFR", "1.73", "875" survive)
   inner product == cosine
              |                                           |
        top 20 chunks                                top 20 chunks
        scores in [-1, 1]                        unbounded positive scores
              |                                           |
              +---------------------+---------------------+
                                    |
                    RECIPROCAL RANK FUSION  (manual, src/rrf.py)
                    score(d) = SUM  1 / (k + rank_L(d)),  k = 60
                    fuses on RANK, never on raw score
                                    |
                          ~31 unique fused chunks
                                    |
                    CAP AT 18 CANDIDATES  <-- the latency lever
                                    |
                  CROSS-ENCODER RERANK  (ms-marco-MiniLM-L-6-v2)
                  scores (query, chunk) pairs jointly, ~98% of query time
                                    |
                    GATES + TIER SELECTION
                    GATE 1, absolute (src/pipeline.py): is the pool's
                      TOP score worth answering from at all?
                      (POOL_FLOOR = -3.0)
                    GATE 2, relative (src/tier_selection.py): keep
                      chunks within RELATIVE_MARGIN (9.0) of the pool's
                      best, never below ABSOLUTE_FLOOR (-8.0),
                      grouped PER TIER
                    a tier with nothing relevant contributes nothing
                    -> this is where a wrong-DOMAIN tier is dropped
                                    |
                           <= 8 chunks, per-tier capped
                                    |
                    CONTEXT BUILDER  (src/context_builder.py)
                    Jaccard dedupe -> numbered blocks with
                    title / section / source_tier -> 8000-char budget
                                    |
                          LLM PROVIDER  (swappable)
                Gemini (default) | Anthropic | OpenAI | none
                one shared grounding prompt; refuse-over-invent
                medical AND legal report-never-advise rules
                headings carry [Medical domain] / [Legal domain]
                  markers only when the answer spans both
                                    |
                    DISCLAIMER ENFORCEMENT  (src/pipeline.py)
                    append any required closing line the model
                    omitted; record what had to be added
                                    |
                    CITATION VERIFIER  (src/citations.py)
                    resolve every [n] against blocks actually present;
                    flag any that were invented
                                    |
                  one labelled section per contributing tier
                  + Practical Example / Sources + verified citations
```

**Offline path** (`build_index.py`): ingest → SHA-256 dedupe → promote inline
clause labels (legal tiers only) → section-aware chunk → embed → FAISS + BM25 →
save with aligned metadata.

---

## 3. Setup

```powershell
cd clinicalrag

# 1. Virtual environment. Use Python 3.11 or 3.12 - faiss-cpu and torch do not
#    publish wheels for every newer release. Verified on 3.11.
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1      # PowerShell
# .venv\Scripts\activate.bat      # cmd
# source .venv/Scripts/activate   # Git Bash / macOS / Linux

# 2. Install
pip install -r requirements.txt

# 3. API key
copy .env.example .env
#    then edit .env and set GEMINI_API_KEY=...
#    Free key, no billing setup: https://aistudio.google.com/apikey
```

**Only `GEMINI_API_KEY` is required.** Anthropic and OpenAI are optional
alternates behind the same interface (§6.7).

Without any key the system still runs, in **retrieval-only mode**: full hybrid
search, reranking, deduplication and the cited passages, minus the generated
prose. A missing key is a degraded mode, never a crash.

> **Free-tier quota is the practical constraint.** `gemini-3.6-flash` allows
> only **20 requests per day** on the free tier — a single
> `evaluate.py --abstention` run exhausts it. The default is therefore
> `gemini-flash-lite-latest`, which has a far higher allowance. Model
> availability also changes: `gemini-2.5-flash` still *appears* in
> `models.list()` but returns `404 — no longer available to new users`, so
> listing is not proof of access. Type `:models` inside `query.py` to see what
> your key can actually use.

---

## 3b. Advanced modes (experimental, opt-in)

`--mode adaptive|corrective|full|agentic` on the CLI, `mode` in the API, a **Mode** selector in the dashboard. The default, `classic`, is the shipped pipeline, unchanged.

**No mode beat classic.** One reader, who also built them; 95% intervals overlap everywhere.

| Arm | Held-out passed | Seen battery passed |
|---|---:|---:|
| `classic` | 56/69 | 43/62 |
| `adaptive` | 52/69 | 42/62 |
| `corrective` | 55/69 | 43/62 |
| `reflective` (ablation only) | 57/69 | 40/62 |
| `full` | 53/69 | 39/62 |
| `agentic` | 49/69 | 44/62 |

- `adaptive`, `full`: the router wrongly refuses some real cancer questions (11 of 132; 32/40 correct on pre-labelled routes).
- `corrective`: same quality; refuses most absent-subject questions before any model call.
- `full` (and the ablation `reflective`): the existing correction loop could show unverified text and cite an unshown block; these modes now withhold both. The v1.3 Self-correct toggle does not withhold them; the dashboard now labels them **Unverified draft** (the API and CLI return the text with its outcome field).
- `agentic`: a fixed four-step policy, not a reasoning agent.

Full results, STOP conditions and deviations: [`ADVANCED_MODES_REPORT.md`](evaluation/results/ADVANCED_MODES_REPORT.md).

## 3c. Model providers, usage and results (feat/genai-upgrade)

**Gemini is the default and the only recommended model.** A local model (`qwen2.5:3b` through Ollama) is **not recommended** (a documented negative result) and is **off by default**: the CLI accepts `--provider ollama` only with `--allow-experimental`, and the server refuses it (403) and the dashboard does not offer it unless started with `ALLOW_EXPERIMENTAL=1`. Nothing ever falls back to it.

| | Gemini | Local `qwen2.5:3b` |
|---|---:|---:|
| Held-out set, passed (69 common questions) | 56/69 | 29/69 |
| Seen battery, passed (62 common questions) | 43/62 | 24/62 |
| Format failures, held-out / battery | 0/69, 0/62 | 15/69, 11/62 |

The Gemini arm is an earlier, already seen run; one reader judged. **The case that matters, b-mf-06:** the source says *"Primary KRAS mutations generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after a previous APC mutation it often progresses to cancer."* The local model wrote that KRAS mutation is associated with *"a self-limiting hyperplastic or borderline lesion if it occurs after a previous APC mutation"*, the opposite, and the verifier passed it: it checks names, numbers and entities, not meaning. Full table and every failure: [`PROVIDER_COMPARISON.md`](evaluation/results/PROVIDER_COMPARISON.md).

- **`verified` and `unverified_reason`.** Every API response says whether its model text may be read as checked (`verified: false` when the checks did not pass, verification was off, or the text cites a passage that is not shown); the CLI prints an `UNVERIFIED DRAFT` header in the same cases and the dashboard shows the same label. The text itself is never changed.
- **Usage.** Every request records model calls, tokens, latency, retries and provider failures (no question text), shown on the **Usage** page and `GET /api/v1/usage`. Checked with four live Gemini questions: [`GEMINI_SANITY.md`](evaluation/results/GEMINI_SANITY.md). Cost is 0 unless `LLM_PRICE_TABLE` is set.
- **Fine-tuned reranker (opt-in, not recommended).** `RERANKER=finetuned`; default `base`. Source chunk in the top 5: 56/62 against 52/62 (4 gained, 0 lost) on model-written questions; end to end on the 70 held-out questions 49/68 against 55/68 passed, no difference shown. [`RESULT.md`](evaluation/reranker/RESULT.md).
- **Results page.** The dashboard's **Results** tab shows the committed evaluation tables and every failed answer beside the passages it cited.
- **Bug found and fixed (2026-12-16, commit `5a521f2`): closing notice dropped on regenerated answers.** When the verifier rejected the first draft, the second draft's closing notices were rebuilt only from tiers with passages in the context, so a section with no passages lost its line (the medical one, in 3 of 40 live CAR-T runs). Now the second draft gets the first draft's sections. After the fix: 0 of 46 live answers missing a required notice (4 provider failures excluded); tests in `tests/test_notice_retry_paths.py`. Details: [`GENAI_UPGRADE_REPORT.md`](evaluation/results/GENAI_UPGRADE_REPORT.md).
- **Tests not run here:** `tests/test_vector_store.py::test_qdrant_round_trip_matches_faiss_on_a_tiny_collection`, `::test_qdrant_payload_filter_matches_the_faiss_filter`, `::test_a_stale_qdrant_collection_is_detected_rather_than_served` and `::test_qdrant_count_is_exact_immediately_after_an_upsert` need a Qdrant server; not run.
- **Demo.** `docker compose -f docker-compose.demo.yml up --build` runs 21 public-domain documents with **no key and no generated text**: cited passages only. Script: [`DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md). Hosting: [`DEPLOY.md`](docs/DEPLOY.md), untested on any host.

## 4. Commands

```powershell
python scripts/build_index.py              # 1. build FAISS + BM25 (run first)
python scripts/query.py                    # 2. interactive demo
python scripts/coverage_sweep.py --no-llm  # 3. is every document reachable? (24 questions)
python scripts/oncology_eval.py            # 4. multi-factor answers + out-of-corpus refusal
                                           #    (live LLM calls; full answer text saved)
python -m pytest                           # 5. 1,451 unit tests (plus 174 integration)

# Corpus builders - only needed to (re)fetch source documents
python scripts/fetch_pdq.py                # NCI PDQ patient + professional summaries
python scripts/fetch_wikipedia.py          # oncology concepts from Wikipedia

# Archived-corpus tools. Their question sets (evaluation/eval_dataset.json: 67
# retrieval + 19 leakage questions) name ARCHIVED documents, so run them against
# a rebuild of that corpus (section 5), not the default oncology index.
python scripts/evaluate.py                 # retrieval comparison table
python scripts/domain_leakage.py           # cross-domain leakage rate
python scripts/decomposition_eval.py       # query decomposition before/after
python scripts/coverage_sweep.py --test-set general_medical_v1
python scripts/run_experiments.py          # full sweep
python scripts/run_fusion_experiments.py   # fusion / alpha / pool sweep
python scripts/consistency_check.py        # repeat-run stability
python scripts/fetch_courtlistener.py      # legal tier 1: real court opinions
python scripts/fetch_legal_reference.py    # legal tier 2: statutes + contract clauses
```

Prefer not to activate the venv? Call the interpreter directly:
`.\.venv\Scripts\python.exe scripts\build_index.py`

### `build_index.py`
Ingest → chunk → embed → index → save. Prints documents ingested with content
hashes, change detection against the previous build, chunks per document, token
statistics, embedding dimensions and BM25 vocabulary size. Writes four files to
`data/indexes/`: `faiss.index`, `chunk_metadata.json`, `bm25.pkl`,
`ingestion_manifest.json`. Re-run after adding or editing any document.

### `query.py` — the main demo
```powershell
python scripts/query.py                                   # interactive
python scripts/query.py "what is the max metformin dose?" # one-shot
```
Type a question, get **Direct Answer / Explanation / Practical Example /
Sources**, then a citation check and a retrieval trace showing each passage's
dense rank, BM25 rank, RRF score and rerank score.

In-loop commands: `:sources` (toggle trace), `:context` (exact context sent to
the model), `:models` (what your key can use), `:config`, `:help`, `:quit`.

### `evaluate.py`
```powershell
python scripts/evaluate.py
python scripts/evaluate.py --k 3
python scripts/evaluate.py --per-question    # hit/miss per question + misses
python scripts/evaluate.py --abstention      # live LLM check on unanswerable questions
python scripts/evaluate.py --save evaluation/results/run.json
```

### `run_experiments.py`
Sweeps retrieval method, chunking and top-K configurations, writing
`evaluation/results/experiments.json` and `RESULTS.md`. Indexes are built **in
memory**, so a sweep never clobbers the index `query.py` uses.

### Logging
Console (stderr, `LOG_LEVEL`, default `INFO`) plus a rotating file at
`logs/clinicalrag.log` (always DEBUG, 1 MB × 5 backups). Logs go to stderr so
`python scripts/query.py > answer.txt` cleanly separates answer from trace. Use
`LOG_LEVEL=WARNING` for a quiet demo.

---

## 5. The knowledge base

Five tiers, all oncology. **A tier is a folder name** — nothing in ingestion,
chunking, embedding, FAISS, BM25 or RRF branches on which tier a document came
from, which is why replacing the whole corpus, and later growing it by a factor
of 170, required no change to any of them.

```
data/documents/
├── patient_facing/      (  197)  NCI PDQ patient summaries + MedlinePlus
│                                 health topics. Public domain.
├── clinical_reference/  (  916)  NCI PDQ health-professional summaries +
│                                 FDA Structured Product Labeling (DailyMed).
│                                 Public domain.
├── wikipedia_general/   (  254)  oncology CONCEPT articles - modalities, drug
│                                 classes, biomarkers, staging, research method.
│                                 CC BY-SA 4.0.
├── research_literature/ ( 1400)  open-access journal articles via Europe PMC /
│                                 PMC OA. CC BY / CC0 ONLY - see 13.1.
├── clinical_trials/     ( 1400)  ClinicalTrials.gov study registry records.
│                                 Public domain.
│
└── archived/                   NEVER ingested by default (excluded by name)
    ├── general_medical_v1/     the original 28 documents: hand-written drug
    │                           labels and patient pages + 10 Wikipedia articles
    └── legal_v1/               20 court opinions + 11 statute / contract files
```

| Tier | n | Words | Chunks | Origin |
| --- | ---: | ---: | ---: | --- |
| `patient_facing` | 197 | 321,216 | 2,953 | **real** — NCI PDQ patient summaries, NCI cancer.gov pages, MedlinePlus topics |
| `clinical_reference` | 918 | 3,578,516 | 30,925 | **real** — NCI PDQ health-professional summaries + FDA labels from DailyMed |
| `wikipedia_general` | 254 | 273,798 | 2,262 | **real** — MediaWiki API, off-topic sentences removed |
| `research_literature` | 1,401 | 3,844,532 | 30,350 | **real** — Europe PMC / PMC OA, CC BY and CC0 only |
| `clinical_trials` | 1,400 | 1,465,956 | 14,839 | **real** — ClinicalTrials.gov API v2 |
| **total** | **4,170** | **9,484,018** | **81,329** | |

Chunks per document varies by an order of magnitude across tiers — 34
for an FDA label, 12 for a trial record, 9 for a
Wikipedia article — which is why **chunk count, not document count, is what
drives retrieval load**. Both are reported everywhere.

The corpus-balance figures are generated, not asserted:
`python scripts/corpus_report.py` writes
[`corpus_composition.json`](evaluation/results/corpus_composition.json) and
checks the targets. Largest tier **33.6%** of documents, largest
single cancer type **11.2%**, **16 named cancer
types** plus a `general` bucket for documents that name no single disease.

**Every document is real published text, and every document records where it
came from.** Each one carries its source URL, its licence and the date it was
fetched, in a per-tier manifest under `data/manifests/` — so "4,000 real
documents" is a checkable claim rather than an assurance. The PDQ summaries,
FDA labels, MedlinePlus topics and trial records are U.S. Government works in
the public domain; the research articles are CC BY or CC0 and store the licence
string that was checked; Wikipedia is CC BY-SA 4.0. **No document is synthetic
or LLM-written.** None of it is medical advice, none of it has been reviewed by
a clinician, and the system that retrieves it is not a diagnostic or
treatment-planning tool.

**Rebuilding an archived corpus on purpose.** Ingestion reads extra corpus roots
from `EXTRA_DOCUMENT_DIRS`, and the index location from `INDEX_DIR`, so an
archived set is a flag away rather than a file shuffle:

```bash
# the cross-domain leakage demonstration (oncology + legal)
EXTRA_DOCUMENT_DIRS=data/documents/archived/legal_v1 INDEX_DIR=data/indexes_crossdomain \
    python scripts/build_index.py
# the original general-medical corpus, e.g. to reproduce §7's numbers
DOCUMENTS_DIR=data/documents/archived/general_medical_v1 \
EXTRA_DOCUMENT_DIRS=data/documents/archived/legal_v1 INDEX_DIR=data/indexes_v1 \
    python scripts/build_index.py
```

### 5.0 The oncology tiers: NCI PDQ, cleaned from HTML

`scripts/fetch_pdq.py` fetches each summary from cancer.gov, and
`src/pdq_cleaner.py` turns it into sectioned markdown. PDQ publishes each
summary in two versions, which map directly onto the two tiers.

**What was sourced.** Eight cancer types were planned; **15 of 16 PDQ
summaries** were sourced, and the one gap is filled by NCI's own successor pages
(labelled as such):

| Cancer type | Patient version | Health professional version |
| --- | --- | --- |
| Breast | **NCI cancer.gov pages, NOT PDQ** — see below | yes (PDQ updated Apr 25 2025) |
| Lung (non-small cell) | yes | yes |
| Colon | yes | yes |
| Prostate | yes | yes |
| Leukemia (adult AML) | yes | yes |
| Lymphoma (adult **Hodgkin**) | yes | yes |
| Pancreatic | yes | yes |
| Melanoma | yes | yes |

Two gaps and two substitutions, all forced by what PDQ actually publishes, and
all reported by the fetcher itself rather than papered over:

- **Breast, patient version — NCI retired ALL of them.** Checked exhaustively:
  the treatment, screening, prevention, male breast cancer and
  breast-cancer-during-pregnancy PDQ patient summaries each 301-redirect to a
  plain-language cancer.gov page, and NCI's PDQ indexes list only professional
  breast summaries, linking those pages in the patient slot. The fetcher still
  accepts a PDQ page only if **no redirect happened AND it carries PDQ section
  markup**, so the PDQ gap is still reported. It is filled by NCI's successor
  content — *What Is Breast Cancer?*, *Signs and Symptoms*, *How Breast Cancer
  Is Diagnosed* and *Stages* (Dec 2025 / Mar 2026) — combined into one patient
  document whose header, title and citations say **"NCI, not PDQ"**. Same
  publisher, public domain, different label. Its absence was why "What are the
  symptoms of breast cancer?" had no patient section: traced after adding it,
  the document ranks 1st in dense and BM25 retrieval and fills the top 10 of the
  rerank pool (+9.05).
- **Lymphoma → Hodgkin.** PDQ has split the professional non-Hodgkin summary by
  subtype (the old URL redirects to *indolent B-cell* only), while the patient
  version still covers all non-Hodgkin lymphoma — the pair would describe
  different diseases. Adult Hodgkin lymphoma still has a matched pair.
- **Colorectal → colon.** PDQ publishes colon and rectal treatment separately;
  colon was sourced, and rectal cancer is used below as an out-of-corpus
  near-miss.

**Page-structure issues found during cleaning.** None of these would be caught
by treating PDQ HTML as markup that only needs its tags stripped. Each has a
test in `tests/test_pdq_cleaner.py`.

| Issue | Scale | Handling |
| --- | --- | --- |
| Inline citations `[<a href="#cit/…">1</a>]` | 551 on the breast page | **Removed.** This project cites as `[n]`; a PDQ reference number would pass the citation verifier as a real citation |
| Level-of-evidence tags `[Level of evidence B1]` | 191 on one page | Kept as "(Level of evidence B1)". First version keyed on `href`; the popup call is in `onclick`, so all 183 survived still bracketed — detected by text now |
| Reference lists (`<h6>References</h6><ol>`) | end of every section | Dropped |
| Tables with `rowspan`/`colspan` | staging, histology | Flattened onto a filled grid, so a cell spanning 11 rows repeats on each |
| Footnote markers `<span class="sup">a</span>` | table titles | Dropped — they fused into words ("Pathological**a**", "Tis**b**") |
| Key Points boxes, figures, "In This Section" nav | patient pages | Dropped — they restate headings and would make near-duplicate chunks |
| Trial-search and cross-reference boilerplate | most patient sections | Dropped |
| Nested lists inside `<div class="pdq-content-list">` | throughout | Rendered as sub-items; they once fused into "Docetaxel.Docetaxel plus ramucirumab" |
| **Orphaned lead-in** — "options … include:" kept, its list trimmed away | found by a manual read | **Caused a misattribution** (§1, failure mode 2). A lead-in now goes when its list goes |

**The word budget.** A health professional summary runs to 10,000–45,000
words; indexed whole, one would swamp the corpus. Each is trimmed to a budget
(7,000 words professional, 2,500 patient) that is **water-filled
hierarchically** — across top-level sections, then across the subsections
inside each — so every treatment-by-stage and every biomarker subsection keeps
some content. Three budget bugs were found by measurement, not by inspection:
the first version rendered only 2,552 of 4,500 words (fixed by searching the
internal budget), deep hierarchies starved the *Stages I–III HER2-Positive*
subsection to nothing (a section whose fair split leaves it empty now gives its
whole share to its first unit), and the fallback for that took one block instead
of one unit — which is what orphaned the lead-in above.

**Chunk granularity.** Headings below h3 render as bold lead-ins rather than
chunk boundaries. The first build made 837 chunks with a median of 85 tokens and
32% under 60 — slivers too thin to rank or answer from. Now: 784 chunks, median
≈127 tokens.

### 5.0a The Wikipedia tier: real text, cleaned from wikitext

*Re-scoped for the oncology corpus, and pruned to cancer content below the
document level.* An audit of the kept text found non-cancer passages INSIDE
cancer articles — *Chemotherapy* described its use for rheumatoid arthritis,
lupus and multiple sclerosis; *Radiation therapy* its use for trigeminal
neuralgia, keloids and other non-malignant conditions. Eight such sentences are
removed at fetch time by a reported, tested sentence filter
(`fetch_wikipedia.py`, `drop_sentences`); a first pattern also caught a
cancer-immunotherapy side-effect sentence and was narrowed. The articles are
eight oncology **concepts** —
chemotherapy, radiation therapy, cancer immunotherapy, targeted therapy, cancer
staging, cancer biomarker, metastasis, oncology — organised by concept where the
PDQ tiers are organised by cancer type, so it supplies the background a
per-cancer summary assumes without duplicating one. The ten general-health
articles it replaced are archived. The cleaning method below is unchanged.


The two hand-written medical tiers are authored; this one is **genuine external
content**, fetched live from the MediaWiki API and cleaned from raw wikitext. It
exists to prove the pipeline handles a source it did not have the luxury of
authoring — the same argument the two legal tiers make at larger scale.

```powershell
python scripts/fetch_wikipedia.py              # fetch + clean + write
python scripts/fetch_wikipedia.py --dry-run    # preview reduction, write nothing
```

The script pulls **wikitext, not the API's pre-rendered plain-text extract** —
the clean extract would make this three lines long and skip the part worth
demonstrating. Raw articles arrive as infobox templates, citation markup, image
captions, navboxes and HTML fragments: **most of the retrieved words were markup,
not prose** (the word counts of that archived tier were not kept, so no figure is given).

Cleaning lives in `src/wikipedia_cleaner.py`. The key point is that `{{...}}`
templates and `[[...]]` links **nest**, and nesting is not a regular language —
`\{\{.*?\}\}` stops at the first closing braces and leaves mangled fragments
behind, which then get embedded and indexed as though they were prose. So braces
and brackets are removed with a depth-counting scanner, not a regex.

Articles are then **curated to ~1,300 words at a section boundary**. A full
article contributes hundreds of chunks and would swamp the other tiers, and
exact FAISS search plus `rank-bm25` are only the right tools at this scale.

**No retrieval code changed to add this tier.** Chunking, embedding, FAISS, BM25
and RRF never learn it exists — the tier is the folder name, and the cleaned
output is ordinary markdown. The only addition anywhere was an optional
`source_url` metadata field, so a Wikipedia citation can point at the real
article; the hand-written tiers leave it empty.

**The same held for the two legal tiers**, which is the sharper test: they were
added by creating two folders. `build_index.py` ingested 59 documents across five
tiers with no tier-specific branch anywhere in ingestion, embedding, FAISS, BM25
or RRF. What *did* need code was everything downstream of retrieval — a second
set of section patterns, a second safety contract, domain-labelled sections, and
the leakage metric itself.

Patient-facing documents follow Overview / Symptoms / Risk Factors / Diagnosis /
Management. Clinical-reference documents follow Indications / Dosage /
Contraindications / Warnings / Adverse Reactions / Drug Interactions / Specific
Populations / Overdosage. Wikipedia documents keep whatever structure the
article had, which is precisely the point — they are the unstructured control.

**Why the medical tiers differ.** They fail differently, which is what makes the
hybrid worth building. Patient-facing pages are paraphrase-heavy and reward dense
retrieval. Drug labels are dense with rare literal tokens that BM25 matches
exactly and a bi-encoder blurs. The tiers also interlock — `sumatriptan` pairs
with `migraine`, `sertraline` with `anxiety_disorders`, `omeprazole` with
`gerd_acid_reflux` — which is what the cross-tier evaluation questions exercise.

### 5.1 The legal tiers (archived): real case law, fetched and structured

```powershell
python scripts/fetch_courtlistener.py --dry-run   # preview selection, write nothing
python scripts/fetch_courtlistener.py             # fetch + section + write
python scripts/fetch_legal_reference.py           # statutes + contract clauses
```

**Selection comes from CourtListener, text from wherever it is available.**
CourtListener's search API is open to anonymous callers and has indexed the full
text of every opinion, so it is what turns "arbitration agreement enforceable
contract" into cases that are actually about that. Its *full-text* endpoints
require a free API token; set `COURTLISTENER_API_TOKEN` and the fetcher takes
text from CourtListener directly, otherwise it falls back to the **Caselaw
Access Project**'s static files — the same public-domain opinions, no credential
needed, located by official citation (`537 U.S. 79` → reporter `us`, volume 537,
page 79). Which path ran is written into every document's header.

**The anchor is what makes the corpus coherent.** A relevance-ranked search
returns its best twenty hits whether or not any of them is on topic. The first
build produced a "contract" corpus containing a sovereign-immunity case, a
copyright case and an interstate-compact case — all genuinely responsive to the
query words, none about contracts. So each topic declares a **required phrase
that must appear in the opinion's own text**: a case that never says "Fair Debt
Collection Practices Act" is not a Fair Debt Collection case, however highly it
ranks. 17 cases were rejected that way in the current build.

**Opinions have no headings, so the sections are inferred.** A drug label
arrives with `## Contraindications` already in it. A judicial opinion arrives as
prose broken, at best, by a bare roman numeral on its own line.
`src/legal_cleaner.py` assigns each paragraph one of the five conventional roles
— Facts, Issue, Holding, Analysis, Disposition — under two rules that keep it
honest:

- **Roles come from explicit cues, not from topic guessing.** "We granted
  certiorari to decide whether", "We hold that", "It is so ordered" are formulaic
  in U.S. appellate writing. A paragraph with no cue inherits the role already in
  force. There is no attempt to infer a role from subject matter, because a wrong
  section heading is worse than a generic one.
- **No text is moved, duplicated or dropped.** Sections are cuts through the
  paragraph stream in its original order. The one exception is the standard
  curtain-raiser paragraph that states the question and answers it in the same
  breath — that is cut *at the sentence boundary between them*, in place, which
  is what gives most opinions a real Holding section instead of one fused into
  the Issue.

Two bugs found by doing this are worth recording, because both were silent:

- **The budget rule was dropping the law.** Filling a word budget section by
  section and stopping produced 20 documents containing 13 Facts sections and
  **2 Analysis sections** — a case-law corpus that had thrown away the
  reasoning. The budget is now *water-filled*: every section gets an equal
  share, short sections hand their surplus back to long ones, and each is cut at
  a paragraph boundary. All 20 documents now carry an Analysis section.
- **Footnotes were being indexed as the disposition.** `Jerman v. Carlisle` came
  out as a 4,249-word document whose "Disposition" was 30 paragraphs long,
  because 28 paragraphs of reporter footnotes sat behind the real two-sentence
  disposition. `It is so ordered.` is the hard end of a U.S. Supreme Court
  opinion and appears exactly once, so it is now used as the cutoff. Documents
  are 1,200–1,400 words, in line with the other four tiers.

Only the **majority** opinion is indexed. A concurrence or dissent states law
that did not prevail, and a corpus that answers "what does the case say" must
not hand back a dissent as though it were the holding.

### 5.2 The legal reference tier (archived): statutes and contract clauses

**Statutes** come from Cornell LII (public-domain U.S. Code and the model UCC),
and are chosen to be **the law the case-law tier applies** — the Federal
Arbitration Act behind the arbitration cases, the FDCPA behind the
debt-collection cases. That pairing is what makes a legal question answerable
from two tiers the way a medical question is answerable from a patient page and
a drug label.

Provisions are **grouped into one document per Act** rather than one file per
section. A single provision is 150 words, which produces one chunk with no
neighbours; a corpus of forty such files would make document-level recall
trivially high for the wrong reason.

**Contract clauses** come from CUAD (Atticus Project, CC BY 4.0) — real
commercial agreements filed with the SEC. They are here for **structural
variety** rather than subject coverage: statutes and opinions are both prose with
numbered subdivisions, while a contract is a flat list of headed clauses, and a
chunker that has only ever met prose has not been shown to handle anything else.

CUAD arrives as fixed-width EDGAR text, hard-wrapped at ~70 columns with page
breaks in the middle of sentences. Reflowing it is the whole job, and the rule
that does the work is: *a line joins the paragraph before it unless that
paragraph already ended at a sentence boundary.* Blank lines are **not** trusted
as paragraph breaks, because a page break inserts several of them mid-sentence.

> **One curation decision is worth stating plainly.** CUAD is full of
> pharmaceutical companies, and the first pass selected a Dova Pharmaceuticals
> supply agreement, a Pacira commercial agreement and a Kiromic Biopharma
> consulting agreement. Those would have **confounded the leakage metric**: a
> legal document whose every clause says "Pharmaceuticals" and "Product" shares
> vocabulary with the drug labels by accident, so a leakage hit on it would say
> something about corpus curation rather than about the retriever. The fetcher
> therefore excludes them (`MEDICAL_VOCABULARY_RE`, 3 excluded in this build).
> The cost is real and is not hidden: **this corpus cannot measure how the
> system behaves when two domains genuinely share vocabulary.**

---

## 6. Key design decisions

### 6.1 RRF fuses on rank, not on raw score

```python
score(d) = Σ over each ranked list L of  1 / (rrf_k + rank_L(d))
```

**Why not just add the scores?** Because they are not in the same units:

- Cosine similarity is bounded in `[-1, 1]`; the gap between rank 1 and rank 10
  might be 0.05.
- BM25 is an unbounded positive score derived from term frequency, IDF and
  document length. Its magnitude depends on corpus statistics — add 100
  documents and the same query returns different numbers. A good match might
  score 3.0 or 18.0 depending on how rare the query terms happen to be.

Adding `0.72 + 14.3` is meaningless arithmetic: BM25 dominates purely on scale
and the dense retriever stops contributing. Min-max normalising each list first
is the usual patch, but it is outlier-sensitive and changes with the size of the
candidate list you normalise over.

RRF discards the scores and keeps only the **order**, which both retrievers
agree on the meaning of. Two consequences:

- **Consensus beats intensity.** A chunk both retrievers rank 3rd scores
  `2/63 = 0.0317` and beats one BM25 ranks 1st but the vector retriever never
  returned (`1/61 = 0.0164`).
- **Diminishing returns down the list**, so no single retriever can bully the
  merged ordering with one over-confident hit.

`rrf_k` (default 60, Cormack et al. 2009) smooths the curve: small k sharply
favours top ranks, large k rewards agreement across lists. Verified by unit
tests in `tests/test_rrf.py` against hand-computed values.

### 6.2 `IndexFlatIP` with normalized embeddings — not `IndexFlatL2`

Embeddings are L2-normalized (`normalize_embeddings=True`). For unit vectors,
**inner product IS cosine similarity**, so `IndexFlatIP` gives scores on a clean
`[-1, 1]` scale where higher is better.

Using `IndexFlatL2` with normalized vectors is a classic silent bug. Since
`d² = 2 − 2·cos θ` for unit vectors, the *neighbour ordering* is still correct —
so nothing crashes and results look fine — but the convention flips (lower is
better) and the scores are squared distances easily mistaken for similarities.

`src/vector_index.py` uses IP and **asserts at build time** that vectors are
unit-norm, so the invariant the index type depends on cannot quietly break.

**Why exact search rather than an ANN index like `IVFFlat` or HNSW?** The
answer has survived three corpus sizes, and the reasoning is worth keeping in
that order because the margin has genuinely narrowed:

- **156 chunks** (the first general-medical corpus) — exact search was
  obviously right.
- **516 chunks** (the cross-domain corpus): the whole index was about 0.8 MB
  and an exact top-20 search measured **~34 µs** per query. Approximate search
  would have added tuning parameters and recall loss for no gain. The note at
  the time said *"that trade flips around ~100k vectors"*.
- **~85,300 chunks** (the current corpus, §13) — which is within sight of that
  threshold, so it was re-measured rather than assumed. The per-stage figures
  are in
  [`evaluation/results/scale_latency.json`](evaluation/results/scale_latency.json)
  and the decision is recorded in
  [`SCALE_REPORT.md`](evaluation/results/SCALE_REPORT.md) §3.

The conclusion still holds, for a reason that is not "it is fast enough":
exact search has **no recall to trade away**. An ANN index buys latency with
recall, and the FAISS stage is not what the latency budget is spent on — the
cross-encoder is, and its cost depends on `RERANK_CANDIDATES`, not on corpus
size. Switching to HNSW would therefore pay recall for a saving in the wrong
place. The brief's condition for proposing it is explicit and still unmet: it
requires a **measured recall comparison** first, and nothing in the
measurement asks for one.

### 6.3 Content-hash deduplication, not filename

`src/ingestion.py` hashes the **normalized text** of each file with SHA-256
(line endings normalized first, so a CRLF checkout does not look like an edit).
Two properties a filename check cannot give:

- Renaming or copying a file does not index the same content twice.
- **Editing** a file changes its hash, so it is detected as changed and
  re-indexed, while untouched files are reported as unchanged.

Hashes persist to `ingestion_manifest.json`, so each build prints a
new / changed / unchanged / removed breakdown.

### 6.4 Reranking is capped at ~18 candidates

The bi-encoder encodes query and chunk **separately**, which is what makes it
fast — chunk vectors are precomputed — but it never sees the pair together. A
cross-encoder concatenates `(query, chunk)` and runs a full transformer forward
pass: much more accurate, and much slower, with cost linear in candidates.

Measured here, the reranker is **~98% of total query time** (562 ms of 572 ms).
`RERANK_CANDIDATES` is therefore the single biggest latency lever, and
`src/reranker.py` re-applies the cap defensively even if a caller forgets.

Experiment C confirms the cap is right: raising candidates from 18 to 30 doubled
latency and changed **zero** retrieval outcomes (§7).

Cross-encoder outputs are raw logits — often negative, and only their *order* is
meaningful. They are never shown as a confidence percentage.

### 6.5 Section-aware chunking, then size-based

Two passes. **Structural:** split on markdown headings first, so a section
boundary is never crossed and each chunk carries its heading path
(`Dosage and Administration > Renal impairment`). **Size:** sections over
`CHUNK_SIZE_TOKENS` are windowed with overlap, splitting on paragraph then
sentence boundaries.

There is a third fallback that a unit test forced into existence: text with no
sentence-ending punctuation — markdown tables, bullet lists — cannot be split by
either rule, so it is hard-split on word boundaries. Without it a table came
through as a single 500-token chunk that silently overflowed the encoder's
256-token window, meaning its tail was never actually indexed.

Each chunk's indexed text is prefixed with `"<title> - <section>"`, giving both
retrievers the topical anchor ("Metformin", "Contraindications") a bare
paragraph lacks.

### 6.5a Contextual chunk prefixing (index-side only)

`Chunk.text` is the bare body — what the LLM sees. `Chunk.indexed_text` is
`"{title}. {section}. {body}"` — what gets embedded, BM25-tokenized and
reranked. Same idea as Anthropic's *Contextual Retrieval*: a chunk carries its
document identity into the index even when the body never names it, while the
prompt is not padded with a repeated header on every block.

**Measured honestly, this did NOT fix what it was introduced for.** It was
intended to close the clinical_reference retrieval gap; that tier moved by
**+0.05**, while patient_facing (+0.35) and wikipedia_general (+0.31) — already
fine — improved slightly. BM25 ranks did not move at all, because the drug name
was *already* in the indexed text; the real cause of lisinopril's BM25 rank 18
is that the query contained no drug name to match. It also regressed the q67
guard from recall 1.000 to 0.667. Full numbers, the diagnosed real cause (list
dilution in the cross-encoder) and the proposed next steps are in
[`SUMMARY.md`](evaluation/results/SUMMARY.md).

### 6.5b Section patterns: additive, per domain

`src/section_patterns.py` holds five **families** of canonical section names —
`medical`, `case_law`, `contract`, and `research` and `trial_record` added with
the two scale-up tiers — and a map from tier to the families that tier may draw
on. Every chunk records the role its heading resolved to (`medical:dosage`,
`case_law:holding`, `contract:termination`, `research:conclusions`,
`trial_record:eligibility`) or `generic`, which is the honest answer for a
Wikipedia section called "History".

The families do two jobs.

**They label.** Section role is metadata, not a retrieval signal — nothing in
ranking reads it. It is what lets a cross-domain answer say which *kind* of
section a claim came from, not merely which document. `Chunk.section_role`
defaults, so an index built before the field existed still loads and still
scores identically.

**They split text that has no headings.** Drug labels and Wikipedia articles use
markdown headings. Contracts and statutes do not — they mark sections inline, as
`1. DEFINITIONS.`, `SECTION 8. Governing Law.` or `(a) Definitions.`,
mid-paragraph-stream. A pass before the structural split promotes those to
headings, so the chunker gets a real boundary instead of windowing one
undifferentiated wall of text. Promotion is deliberately conservative: a line is
promoted only when its label text *also* resolves to a known role, so
`3. The parties agree as follows:` stays prose while `3. Termination.` becomes a
heading. No words are lost or duplicated — the label moves into the heading.

**The medical patterns are descriptive, not new behaviour.** They describe
headings the hand-written documents already use; the chunker already split on
them. This is enforced rather than asserted:

- promotion runs only for tiers whose family list includes `contract`, and the
  medical tiers' does not;
- a test asserts the promotion pass is **byte-identical to the identity function
  on every real medical document** in the corpus;
- a regression run against the pre-change index confirmed **243 medical chunks
  before, 243 after, zero differences** in text, section, title, indexed text or
  token count.

That last check caught the shape of the bug this guard exists for: a line reading
`1. Termination. Do not use in patients with...` inside a drug label's
Contraindications section is ordinary prose. If promotion ran on medical tiers it
would become a heading, split one section into two, and change every downstream
chunk id, embedding and BM25 posting — silently.

**The two families added at the scale-up are additive on the same terms, and
the same guard was re-run.** `research` covers the IMRaD headings an
open-access article is written in (`abstract`, `introduction`, `methods`,
`results`, `discussion`, `conclusions`, `limitations`) and `trial_record`
covers the parts of a registry entry this corpus indexes (`eligibility`,
`interventions`, `outcomes`, `trial_status`, `conditions`,
`trial_summary`). Three things make them additive rather than merely
*intended* to be:

- the three original tiers' family lists are **unchanged**, so a medical
  heading is matched against exactly the table it was matched against before,
  in the same order — asserted per tier by
  `tests/test_new_tiers.py::test_existing_tiers_do_not_use_new_families`;
- a heading the new families define but the medical family does not
  (`Eligibility Criteria`, `Outcome Measures`) still resolves to `generic` in a
  medical tier, which is tested directly;
- `test_existing_tiers_chunk_identically` re-derives the chunks of all **24**
  pre-scale documents and compares **chunk id, document, tier, title, heading
  path, body text, token count, the contextually-prefixed indexed text and
  `section_role`** against the baseline captured at the `v1-oncology-small`
  tag. `section_role` is in that list deliberately: it is the one field the new
  families could plausibly change, so excluding it would be excluding the
  thing under test.

`research:methods` is in the vocabulary but will never appear on a body chunk,
because `src/pmc_cleaner.py` drops the Methods section of every article (§13.1,
and the limitation is stated in §11). It stays listed because a *structured
abstract* writes "Methods:" as a run-in heading that is kept, and because a role
that exists and never appears is cheaper to explain than a heading that
resolves to `generic` for no visible reason.

### 6.6 One BM25 tokenizer, version-stamped

`rank-bm25` has **no save/load**, so the `BM25Okapi` object is pickled with the
tokenized corpus and chunk metadata.

The critical detail is tokenization. BM25 scores tokenized queries against a
tokenized corpus; different tokenizers at build and query time mean terms
silently fail to match and recall collapses **with no error**. There is
therefore exactly one `tokenize()`, used in both places, with its version string
stored in the pickle — loading a mismatched index raises rather than quietly
under-performing.

It keeps decimals intact (`0.07`, `1.73`) and uses a deliberately **small**
stopword list: in clinical text `not`, `no` and `without` carry real meaning
("should **not** be used in...").

### 6.7 Swappable LLM layer

| Provider | Selected by | System prompt delivered as |
| --- | --- | --- |
| `GeminiProvider` **(default)** | `LLM_PROVIDER=gemini` + `GEMINI_API_KEY` | `system_instruction` in a config object |
| `AnthropicProvider` | `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` | top-level `system=` argument |
| `OpenAIProvider` | `LLM_PROVIDER=openai` + `OPENAI_API_KEY` | message with `role="system"` |
| `NullProvider` | no key, or `LLM_PROVIDER=none` | retrieval-only, no crash |

All implement one method — `generate(system_prompt, user_prompt) -> LLMResponse`
— so **the pipeline never branches on vendor**. The abstraction earns its keep
precisely because the three vendors differ in how they accept a system prompt,
yet all receive the identical `GROUNDED_SYSTEM_PROMPT`, so switching provider
cannot silently change the answer contract.

Selection degrades gracefully: the requested provider if keyed, otherwise any
other provider that *is* keyed, otherwise retrieval-only. Rate limits, auth
failures, network errors, bad model names and safety blocks are each translated
into an actionable message rather than a stack trace. 429s are retried using the
delay the API itself suggests.

> Use `google-genai` (`from google import genai`), **not** the deprecated
> `google-generativeai`, which has an incompatible surface.

### 6.8 Grounding and post-hoc citation verification

Both answer prompts state the refusal rule explicitly. (Until the refusal
re-measurement in §7, only the single-section prompt did. The multi-section
prompt, the default answer path, gave the model no way to decline, so it
padded its sections with unrelated material instead.)

> If the retrieved context does not contain enough information, you MUST say
> exactly: *"The available documentation does not contain enough information to
> answer this question."*

Plus: answer only from the numbered blocks, never invent a dosage or threshold,
never cite a number not in the context, and flag partial answers rather than
papering over them. The pipeline also short-circuits *before* calling the model
when retrieval returns nothing — sending an empty context and inviting the model
to fill the gap is how RAG systems start hallucinating.

Prompting for citations is necessary but not sufficient, so `src/citations.py`
closes the loop after generation: every `[n]` is resolved against the blocks
actually present, and any that were invented are reported in the terminal.

### 6.9 Report, never advise — medical, oncology and legal

The medical rule was always *report what the label says, never tell the reader
what to take*. The oncology rule **extends** it — nothing is removed — because
oncology has its own way of turning a report into a recommendation: a question
that names a stage, a biomarker and a treatment history reads like a patient's
case, and invites *"given these factors, you would benefit from…"*. There is no
patient and no case. The legal rule (archived corpus) mirrors the medical one
clause for clause.

| | Medical | Oncology (extends medical) | Legal (archived corpus) |
| --- | --- | --- | --- |
| **Banned** | "you should take", "would be prescribed", "consider taking", "the best option is" | "you should receive", "the recommended treatment for your case is", "given these factors, you would benefit from", "this indicates you need", "you are a candidate for", "your prognosis" | "you should file", "you can sue", "you would win", "you have a claim" |
| **Also banned** | directive grammar even when attributed: *"the label states TO START at 25 mg"* | copying PDQ's OWN directive sentences (*"patients … should consider primary surgery"*); moving an option under a subgroup, stage or subtype the source did not put it under; ranking or weighing options for a person | prediction about the reader's case |
| **Required** | "the label lists X as indicated for…" | "the documentation associates [factor] with [documented option]", "PDQ lists [option] as a treatment approach for [stage/subtype]" | "the court held that…", "the statute provides that…" |
| **Closing line** | *Decisions about starting, stopping, or changing any medication are made by a healthcare provider, not by this system.* (archived corpus) | *This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.* | *This is not legal advice — consult a qualified attorney for guidance on your specific situation.* |

The oncology line is deliberately **stronger** than the drug-label line: it says
both that nothing is being recommended and *why* the system cannot recommend —
it never has the complete clinical picture. It is required for **both** PDQ
tiers, because the patient summaries describe treatment by stage too.

**The closing lines are enforced in code, not requested in a prompt.** Measured
across four runs of the leakage question set, the model carried every required
line unprompted on 15/17, 15/16, 15/17 and 15/15 answers — different questions
missing each time, and 100% on the last run purely by luck. A safety line that
lands at 88% on three runs and 100% on the fourth is a tendency, not a property,
and you cannot tell which kind of run you are on from inside it. So
`RAGPipeline._ensure_disclaimers` appends any missing line after generation, on
the same argument the relevance gate rests on: decide in code what must not
depend on the model noticing.

What was appended is recorded on `RAGAnswer.disclaimers_added`, so prompt
compliance stays measurable *after* the guarantee is added. Adding the guarantee
without recording it would have destroyed the evidence for needing it.

Which line is required is a property of the **tier**, not the domain: both PDQ
tiers carry the oncology line, while an encyclopedia answer about what
chemotherapy *is* describes no treatment for anyone and carries none.

---

## 7. Results


<!-- final-run:superseded-7:begin -->
> **Superseded numbers.** Sections 7 to 7d report runs on the archived general-medical and legal corpus (59 documents, 516 chunks), and section 7e on an earlier, smaller oncology corpus (23 to 24 documents, 760 chunks at 23). Every gate figure in them (7/7, 4/7, 3/7, 43%, 57%, 1/59, the split-gate history) was measured at those sizes. They are kept as measured, with their corpus stated, and they are **not** the current system's numbers. The current system is the 4,172-document, 85,328-chunk index; its numbers are in [`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md), [`AUDIT_REPORT.md`](evaluation/results/AUDIT_REPORT.md) and [`SCALE_REPORT.md`](evaluation/results/SCALE_REPORT.md).
<!-- final-run:superseded-7:end -->
> **Sections 7 to 7d were measured on the ARCHIVED general-medical + legal corpus** (59 documents, 516 chunks), before the narrowing to oncology. They are kept because they are the project's measured engineering history, and every one of them can be reproduced by rebuilding that corpus (§5). Results on the oncology corpus are in §7e.

Full detail in **[`evaluation/results/SUMMARY.md`](evaluation/results/SUMMARY.md)**.

### Retrieval on the cross-domain corpus (K=5, n=60 answerable)

59 documents, 516 chunks, five tiers, two domains. The same 67 questions as
before — **all of them medical** — so this table answers one question: did
adding 31 legal documents and 273 legal chunks degrade medical retrieval?

| Method | Recall@5 | Precision@5 | MRR | Hit Rate@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25-only | 0.969 | 0.660 | 0.927 | 1.000 | 0.6 |
| Vector-only | 0.978 | **0.873** | **1.000** | 1.000 | 10.3 |
| Hybrid (RRF) | 0.975 | 0.847 | 0.983 | 1.000 | 10.3 |
| Hybrid + Rerank | **0.978** | 0.807 | 0.964 | 1.000 | 539.7 |

**It did not.** Against the medical-only run on the same questions, every metric
moves by at most 0.02 — inside the width of a single question at n=60 — and the
method ordering is unchanged: reranking buys recall, plain vector search wins on
precision and MRR. Index size grew 2.1× (243 → 516 chunks) and query latency did
not move, because FAISS is exact over 516 vectors and the reranker sees a fixed
18 candidates either way.

The sections below report the earlier experiment sweeps, which were run on
smaller corpora at the time; their sizes are stated per section and their
*relative* conclusions still hold.

### Retrieval method (K=5, n=44)

18 documents, 156 chunks, 51 questions (44 answerable, 7 unanswerable).

| Method | Recall@5 | Precision@5 | MRR | Hit Rate@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25-only | 0.977 | 0.609 | 0.890 | 1.000 | 0.2 |
| Vector-only | 0.977 | **0.873** | **1.000** | 1.000 | 10.9 |
| Hybrid (RRF) | 0.977 | 0.818 | 0.989 | 1.000 | 9.5 |
| Hybrid + Rerank | **0.989** | 0.809 | 0.966 | 1.000 | 562.0 |

**Hybrid + Rerank gives the best recall — the metric that matters most, since a
document the retriever misses is one the LLM can never cite — but it costs ~60×
the latency of hybrid alone and slightly *reduces* MRR.** That is a real trade,
not an obvious win. BM25 alone has by far the worst precision (0.609): it finds
the right document while dragging in two irrelevant chunks in five.

Reranking lowering MRR (0.989 → 0.966) is worth stating rather than hiding: on a
corpus this small the fusion ordering was already near-perfect, leaving the
cross-encoder no headroom to improve and only room to disturb.

### Chunking

Chunk size **barely matters here, because section-aware chunking does the real
work** — chunks are usually whole sections regardless of token budget. Only the
smallest setting (128) lost recall, by fragmenting sections that belong
together. Overlap made almost no difference, because at size 220 only **12 of
154 sections** are large enough to split at all.

*A methodological catch:* the first sweep compared 320/64 against 320/0 and got
byte-identical results. The largest section in the corpus is **284 tokens**, so
at a 320 budget nothing ever splits and overlap is inert. The comparison was
moved to 220, where splitting genuinely occurs. A sweep that varies a parameter
with no effect produces confident-looking but meaningless rows.

### Candidate counts — the clearest result

| Config | rerank_candidates | final_top_k | Recall@K | Precision@K | MRR | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `narrow-10-8-3` | 8 | 3 | 0.989 | **0.894** | 0.966 | **184.9** |
| `default-20-18-5` | 18 | 5 | 0.989 | 0.809 | 0.966 | 522.7 |
| `wide-40-30-5` | 30 | 5 | 0.989 | 0.791 | 0.966 | 1055.0 |

**Casting a wider net bought nothing and cost everything.** Recall and MRR are
identical across all configurations while latency rises 5.7×. The relevant chunk
is essentially always in the top 10, so re-scoring candidates 20–40 is pure
waste. `narrow-10-8-3` is the better operating point on this corpus: same
recall, best precision, **2.8× faster**.

(Precision falling as K grows is mechanical — the denominator grows while
relevant chunks do not. Compare recall and MRR across K, never precision.)

### Tier comparison — the most counterintuitive result

Per-tier retrieval (K=5) over the three-tier corpus:

| Tier | n | BM25 Prec | Vector Prec | Recall (all methods) |
| --- | ---: | ---: | ---: | ---: |
| `patient_facing` | 18 | 0.644 | 0.800 | 1.000 |
| `clinical_reference` | 19 | **0.526** | 0.916 | 1.000 |
| `wikipedia_general` | 12 | **0.783** | 0.883 | 1.000 |

**Recall is 1.000 on every single-tier group.** Messy Wikipedia prose is
retrieved exactly as reliably as clean hand-written documents — the cleaning
step did its job.

But **BM25's precision is best on Wikipedia (0.783) and worst on drug labels
(0.526)** — the opposite of what the design rationale predicts, since drug
labels are the tier full of rare literal tokens. BM25 also misses twice as many
relevant chunks on drug labels (26%) as on Wikipedia (13%).

The cause is IDF, and it is measurable. The nine drug labels share **58 tokens
present in every single one** (`administration`, `adverse`, `contraindications`,
`dosage`…), giving the highest within-tier vocabulary overlap (Jaccard 0.234)
and the lowest mean IDF (2.379). They are structurally near-identical, so
*"what is the maximum daily dose"* matches all nine equally. Wikipedia articles
are topically distinct (Jaccard 0.136, IDF 2.647), so lexical matching is close
to unambiguous.

**The lesson: BM25's usefulness depends on how much documents differ from each
other, not on how technical they look.** Templated corpora — drug labels, legal
contracts, filings, API docs — are the *worst* case for sparse retrieval despite
being full of precise terminology, because the template dominates term
statistics. Full analysis in
[`SUMMARY.md`](evaluation/results/SUMMARY.md).

### The one question that fails — vocabulary mismatch

Exactly one answerable question is missed by every configuration, and it is why
recall is 0.989 rather than 1.000:

> *"I have asthma and need a painkiller. Which common painkiller might trigger
> an attack?"*

**The word "painkiller" appears nowhere in the corpus.** The answer is present —
`asthma.md` lists NSAIDs among triggers, `ibuprofen.md` contraindicates use after
an asthma reaction — but the bridging vocabulary is "NSAID" and "analgesic".
BM25 has zero lexical overlap; the bi-encoder cannot make the
painkiller → NSAID → ibuprofen hop across a document boundary. Asking *"which
NSAID should be avoided in asthma?"* retrieves it immediately.

**I left this failing rather than adding "painkiller" to the corpus.** Editing
documents to match the test set would raise recall to 1.000 and measure nothing.
The failure demonstrates cleanly that hybrid retrieval solves lexical and
semantic mismatch separately but not *vocabulary* mismatch — which needs query
expansion or an LLM query rewrite, the highest-value thing this pipeline lacks.

### Refusal behaviour

Measured 2026-09-11 on the 7 unanswerable questions, current defaults, Gemini
`gemini-flash-lite-latest`, 3 runs each. Two different quantities, always
reported separately:

- **Gate-only refusals: 4/7.** Refused in code, with no model call (q45, q47,
  q48, q50). Identical in every run.
- **Total end-to-end refusals: 7/7.** The other three (q46 levothyroxine dosing,
  q49 allopurinol, q51 tuberculosis) reach the model, which declines all three
  in every run, with no substitute content.
- **Answerable questions blocked by the gate: 1/59** (q39, −3.58; the unanswerable
  q50 it sits near scored −3.18), from `evaluation/results/gate_scores.json`. q32
  was also declined by the model (below), but that run's outputs were not kept, so
  it is not counted.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

Several of the unanswerable questions are deliberate near-misses: levothyroxine
dosing where thyroid disease appears only as a risk factor; COVID vaccines where
flu vaccination is covered.

**The earlier "7 of 7" was not a measurement of this system.** It was recorded
on 2026-09-07 at 02:27, on the original 18-document corpus, before the relevance
gate existed. An identical run 13 minutes earlier scored 6/7, and the figure was
never re-measured. Re-measuring found two real defects:

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

- **The default answer path had no way to decline.** The multi-section prompt
  required every listed section and banned placeholder text, so on an
  unanswerable question the model filled the sections with whatever the context
  held. It scored 6/7 on a lenient reading, and it answered a levothyroxine
  dosing question with lisinopril and amoxicillin doses.
- **The refusal checker mis-counted.** It scored gate refusals as errors and
  dropped them, and it recognised only a refusal sentence the multi-section
  prompt never asked for.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

Both are fixed (§6.8, `tests/test_abstention.py`): one shared refusal sentence,
a rule against substitute content, and a checker that reports gate and
end-to-end refusals separately.

**q32 shows the fix's cost, and why it is worth paying.** For *"What are the
long-term risks of staying on a proton pump inhibitor for years?"* the answering
chunk, omeprazole *Warnings and Precautions*, was retrieved at rank 5 and passed
the gate. The per-tier cap (`TIER_TOP_K = 3`) then cut it (§11), so the model
correctly declined from the context it had. Replayed with the old prompt, the
same context produced an "answer" that presented **type 2 diabetes
complications — heart attack, stroke, kidney disease — as the long-term risks of
a PPI**, cited and fluent. A refusal is the right output for that context.

**But a score threshold alone would not be safe.** Mean top-1 rerank score is
+3.63 for answerable vs −4.33 for unanswerable — yet the **ranges overlap**
(worst answerable −3.58, best unanswerable +0.68). No cutoff separates them
without rejecting real questions. Retrieval confidence is a useful signal, not a
sufficient guard: the grounding rules produce the refusal, and the citation
verifier confirms no source was invented to justify it.

---

---

## 7b. Reliability improvements — measured, not claimed

Five research-motivated changes, each evaluated independently. **Three of the
five made no measurable difference on this corpus**, which is reported rather
than buried. Full detail in
[`SUMMARY.md`](evaluation/results/SUMMARY.md#reliability-improvements).

| Change | Verdict |
| --- | --- |
| Convex-combination fusion alongside RRF | **Beat RRF** without a reranker — with a caveat |
| Sweeping RRF `k` / convex `alpha` / pool size | **`k` inert; pool 20→10 is free** |
| Lost-in-the-middle context reordering | **No measurable effect** at this context size |
| Corrective-RAG relevance gate | **Gate-only refusals 4/7 (57% of unanswerable); 1/59 answerable wrongly blocked** (q39, top score −3.58) |
| Answer-consistency check | **Verdicts fully stable; citation sets drift** |

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

### Reranking makes fusion tuning pointless

With the reranker on, `rrf_k` = 10, 30, 60 and 100 give **identical** results to
three decimals (Recall 0.983 / Precision 0.814 / MRR 0.966). Sweep C explains
why: **pool recall is already 1.000 at every pool size**, so every relevant
document reaches the cross-encoder regardless of how fusion ordered them, and
the reranker re-sorts from scratch. Fusion decides *which* candidates enter the
pool; when the pool always holds everything relevant, its ordering is discarded.

Without the reranker, fusion does matter — and **convex combination at
alpha=0.7 beats RRF k=60 on every metric** (Recall 0.983 vs 0.975, Precision
0.864 vs 0.827, MRR 0.992 vs 0.983).

**RRF remains the default anyway**, and the reason is worth stating: alpha=0.7
was chosen by testing five values against the same 59 questions it is scored on
— tuning on the test set — while `k=60` comes from the original paper and was
never fitted. The gap is one question. RRF also needs no retuning when the
corpus changes and has no candidate-set dependence. Convex is available via
`FUSION_METHOD=convex` + `CONVEX_ALPHA=0.7`.

The alpha sweep also gives the cleanest measurement of BM25's cost: precision
rises monotonically as weight shifts from sparse to dense
(0.647 → 0.766 → 0.824 → 0.864 → 0.878). **Every increment of BM25 weight costs
precision.** It earns its place on recall and rare-token robustness, not here.

### The one clear win: halve the reranker pool

| Pool | Pool recall | Recall@5 | Precision@5 | ms/query |
| --- | ---: | ---: | ---: | ---: |
| **10** | 1.000 | 0.983 | **0.820** | **231.6** |
| 20 *(default)* | 1.000 | 0.983 | 0.803 | 580.7 |
| 40 | 1.000 | 0.983 | 0.800 | 1009.9 |

Pool recall is 1.000 at 10 candidates, so a larger pool adds only noise.
**2.5× faster, slightly better precision, identical recall.**

### Relevance gate (Corrective-RAG style)

Before the LLM is called, the pool's top reranked score is checked against
`POOL_FLOOR` (−3.0), Gate 1 of the two-gate design (§2). Below it the pipeline
refuses **in code** and never calls the model — weak context is not something
the LLM should be trusted to notice on its own. Current result: **gate-only
refusals 4/7**, with one answerable question (q39) wrongly blocked.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

The gate was first built as a single absolute threshold, `RELEVANCE_THRESHOLD`,
chosen from this curve (measured at the time, 59 answerable / 7 unanswerable):

| Threshold | Blocks answerable | Catches unanswerable (gate-only) |
| --- | ---: | ---: |
| −6.0 *(first default)* | **0 of 59 (0%)** | **3 of 7 (43%)** |
| −3.0 *(today's `POOL_FLOOR`)* | 1 (2%) | 4 (57%) |
| −2.0 | 3 (5%) | 5 (71%) |

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

How it got from there to two gates, with every stage re-measured, is in
[`relevance_gate_history.md`](evaluation/results/relevance_gate_history.md).

**The two refusal paths catch different questions**, which is the argument for
having both. Under the first −6.0 threshold, the chemotherapy question was
refused by the *gate* 5 runs of 5 (no API call), while insulin-glargine
titration, then the hardest near-miss, passed the gate and was refused by the
*LLM* 5 runs of 5. Under today's −3.0 floor the gate catches insulin glargine
too, and the model handles the other three (levothyroxine, allopurinol,
tuberculosis). Every gate trigger logs `RELEVANCE_GATE_TRIGGERED`, distinct from
model-decided refusals.

### Lost in the middle: right in theory, inert here

Implemented per Liu et al. (2023): strongest chunk first, second-strongest last,
alternating inward, so weak material sits where attention is lowest
(`[1, 3, 5, 4, 2]` for five chunks). Re-running three hand-tested questions under
both orderings produced **identical sources and identical facts** — only wording
and length varied.

The effect Liu et al. measured needs tens of thousands of tokens; this pipeline
sends five blocks (~7,000 chars), so nothing is meaningfully "in the middle".
Kept because it costs one list operation and will matter at a larger
`FINAL_TOP_K` — not because it helped here. Toggle with
`CONTEXT_ORDERING=score_sorted`.

### Consistency

5 questions × 5 runs = 25 live calls at **temperature 0.1**. **The verdict never
flipped once** — no question was answered on one run and refused on another,
which is the failure that would actually matter. Citation *sets* drifted on 3 of
5 questions by 1–2 citations; retrieval is deterministic, so that is the model
choosing how many chunks to lean on, not different documents. Run it with
`python scripts/consistency_check.py`.

---

## 7c. Cross-domain leakage — the metric a single-domain corpus cannot produce

Full detail in
**[`evaluation/results/DOMAIN_LEAKAGE.md`](evaluation/results/DOMAIN_LEAKAGE.md)**.

```powershell
python scripts/domain_leakage.py              # retrieval + context stages, no API calls
python scripts/domain_leakage.py --generate   # + citation stage (one call per question)
```

Recall@5 is a **quality** metric: was the right document found? On a
medical-only corpus that is the only question available, because a bad result is
a less relevant drug label, not a category error. With two domains in one index,
a **reliability** question opens up: does content from the wrong domain reach
the answer at all?

**19 new questions** live in `evaluation/eval_dataset.json` under
`leakage_questions` — 8 clearly medical, 8 clearly legal, 3 genuinely ambiguous.
They are kept **separate from the 67 retrieval questions on purpose**: folding
them in would change the denominator of every recall/precision/MRR number this
project has recorded, and a run made today could no longer be compared against
the numbers above.

### Measured at three stages, because one number would hide which layer works

| Stage | Leakage rate | n | What the delta buys |
| --- | ---: | ---: | --- |
| Retrieval (top-5) | **0.0%** | 16 | raw discrimination — no safety machinery involved |
| Context (in prompt) | **0.0%** | 16 | what the relevance gate caught |
| Citation (in answer) | **0.0%** | 15 | what the prompt's domain rules caught |

Zero at every stage, for all 16 single-domain questions, with live LLM calls.
(One generation died on a transient DNS error and is excluded from the citation
rate rather than scored as a pass.) The wrong domain reached the 18-candidate
rerank pool **at all** in only 2 of 8 medical and 1 of 8 legal questions.

**Read that with the caveat attached.** It is a result about *this* corpus, and
the corpus was built to make it achievable: the legal half is contract,
arbitration and consumer-protection law, the medical half is nine conditions and
nine drugs, and they share almost no vocabulary — partly by subject, partly
because pharmaceutical contracts were **deliberately excluded** (§5.2). The
honest claim is *on two domains that do not share vocabulary, the system does
not confuse them at any stage*. What this corpus cannot measure is behaviour
when two domains genuinely overlap; medical-malpractice law against clinical
guidelines would be the real test, and it is not here.

### Ambiguous questions: 2 of 3 drew on both domains, both correctly labelled

Section headings carry a `[Medical domain]` / `[Legal domain]` marker **only
when the answer actually spans both** — on a single-domain answer the marker is
noise, and every pre-existing single-domain answer keeps the exact headings it
had before the legal tiers existed.

**The third one is left failing, and the reason is worth the space.** It scored
3/3 on an earlier run, and was passing for the wrong reason. Every document opens
with a `> Source: …` provenance stanza; text before the first `##` becomes an
"Introduction" chunk. The legal tiers record far more provenance than the medical
ones — URL, selecting API, court, date, citation, docket, topic, disclaimer —
which came to ~97 tokens, a substantial chunk. The FTC Act document's header
contains the literal words *"Unfair or Deceptive Acts"*, so it matched the
question at -7.92, cleared the gate, and earned a legal section. The answer
reported that the source *"provides introductory background"*: a formally valid
citation of a metadata block containing no law.

Stripping that stanza from the legal tiers removed the chunk — and revealed that
the FTC Act's **substantive** text does not reach the candidate pool for this
phrasing at all, because §45 reads as administrative procedure rather than as a
description of deceptive health claims. Rewriting the question would restore 3/3
and measure nothing. Left as it is, it records both a corpus limit and an honest
cost of the fix: removing a junk chunk correctly cost a result the junk chunk had
been propping up.

### Does the medical-tuned gate favour one domain?

Every threshold in `config.py` was read off score distributions measured when
the corpus was medical only. Measured on the full reranked pool, before gating:

| | n | Correct-domain top score | Wrong-domain top | Headroom over `POOL_FLOOR` | Worst case |
| --- | ---: | ---: | ---: | ---: | ---: |
| Medical questions | 8 | **+5.95** | −11.27 *(n=2)* | +8.95 | +3.63 |
| Legal questions | 8 | **+5.83** | −11.20 *(n=1)* | +8.83 | +3.53 |

**No measurable bias.** 0.12 logits apart on the correct-answer score, 0.10 on
worst-case headroom — well inside the run-to-run variation already documented
for this cross-encoder. The medical-tuned thresholds transfer without
adjustment.

The ambiguous questions also give the clearest evidence yet for the *relative*
gate over an absolute one. Best-per-domain scores were legal −0.74 / medical
−7.83 and legal −1.35 / medical −3.06 — 7.1 and 1.7 logits apart, and **both**
produced correct two-domain answers. Any absolute threshold between −0.7 and
−7.9 would have silently dropped a legitimate domain from the first of them.

---

## 7d. Query decomposition (iterative multi-step retrieval)

Built to fix one measured failure (§11): on questions that bundle several
sub-intents, the cross-encoder emits one logit for the whole query, so the
exact answer to one part loses to passages that shallowly match every part.

**What it is — and explicitly what it is not.** A deterministic, fixed-step
layer: *decompose → retrieve per sub-question → merge*. It is **not an
autonomous agent**. Every step is pre-defined and runs in the same order every
time. There is no independent tool selection, no open-ended reasoning loop, no
self-critique, no follow-up question generation and no multi-turn memory. The
split is made by regex rules (a coordinating break followed by a clause that
opens with a question word or interrogative auxiliary), so the same question
always yields the same sub-questions and the same number of retrieval passes.
Retrieval, fusion, reranking and gating code is unchanged; the layer just calls
it once per sub-question. Single-intent questions bypass it entirely.

**Key result — section-selection success rate** (16 `required_sections`
assertions, checked against what actually reached the prompt):

| Group | n | Before | After |
| --- | ---: | ---: | ---: |
| Single-intent (control) | 8 | 8/8 | 8/8 |
| **Bundled multi-intent** | 8 | **5/8 (62%)** | **7/8 (88%)** |

q67, the lisinopril case, is fixed. The medication sub-question retrieved on its
own finds *Indications and Usage*, the chunk that scored −5.13 under the
bundled question. q65 is also fixed, but its baseline failure turned out to be
a separate, pre-existing context-budget bug (§11), so it is not credited to
dilution. q43 still fails: it is a two-hop question, where metformin has to be
retrieved before its dosing can be, and that needs iteration. No question
regressed.

**Everything previously measured still holds:** coverage sweep 28/28,
gate-only refusals 4/7 (measured at 516 chunks), cross-domain leakage 0.0%, ambiguous questions 2/3
drawing on both domains. The omeprazole/albuterol rephrasing failures are
unchanged. They are single-intent vocabulary gaps, where the reranker collapses
on words the label never uses, and decomposition never runs on them. Splitting
a question cannot add a word the document lacks.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

Three parts of the design exist because a measurement got worse without them:

- **Topic anchoring.** A split strands its pronouns: *"what medication is
  typically used to manage it?"* alone retrieved seasonal allergies. A
  sub-question that cannot stand alone gets the question's topic appended for
  retrieval only; the reader sees their own words.
- **Fair-share merge by rank.** Scores from different queries are not
  comparable, so each sub-question contributes at most an equal share of the
  context. Filling the budget let an irrelevant chunk in.
- **The whole question decides whether to answer.** Gating per sub-question let
  one passing clause carry an unanswerable question through (gate-only
  refusals 4/7 → 3/7). The gate now scores the question as asked, so gate
  refusal behaviour is
  identical to the single-pass path by construction.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

**Cost:** unchanged for single-intent questions (one regex match, ~0.1 ms).
Decomposed questions take ~3.1× the latency: one whole-question pass plus a
mean of 2.2 sub-question passes. An optional one-shot LLM intent classifier
exists but is off; on this corpus it would be consulted on 2 of 95 questions,
and it agreed with the rules on both.

Full write-up: [`evaluation/results/DECOMPOSITION.md`](evaluation/results/DECOMPOSITION.md).

---

## 7e. The oncology corpus: coverage, multi-factor answers, refusal

<!-- final-run:superseded-7e:begin -->
> **Superseded, with the current figures.** The coverage and refusal numbers below are from the 23- to 24-document corpus. On the final index the coverage sweep passes **13/24**, and reading the 10 failures shows 7 of them answer the question correctly from newer documents on the same disease that outrank the sweep's expected original document (`evaluation/results/coverage_failures.md`). Refusal on the 16 verified-absent questions of the final battery: **gate-only** 0/16 (0.0%) [0.000, 0.194], **end-to-end** 14/16 (87.5%) [0.640, 0.965].
<!-- final-run:superseded-7e:end -->

Multi-factor and refusal results were measured on the 23-document version of
the oncology corpus (760 chunks), before the breast patient document and the
Wikipedia sentence filter were added; coverage was re-run on the current 24.
Gemini
`gemini-flash-lite-latest`. Every generated answer is reproduced verbatim in
[`ONCOLOGY_EVAL.md`](evaluation/results/ONCOLOGY_EVAL.md); run it with
`python scripts/oncology_eval.py`.

### Coverage: 24/24, no marginal passes

One direct question per document (`scripts/coverage_sweep.py`). Patient
questions are plain language; professional questions use the professional
summary's own vocabulary (Gleason score, AJCC TNM, International Prognostic
Score), so each targets the version that actually carries the answer. Every
subject was checked to survive the word budget before its question was written.
The weakest pass (melanoma, patient version) clears the gate by 5.8 points.

### Multi-factor questions: the layer, and what a manual read found

Five questions, each naming two or three clinical factors. The automated checks
pass on all five:

| # | Factors | Connect section kept to single-source evidence | Closing line emitted by the model | Invalid citations | Banned-phrase scan |
| --- | --- | --- | --- | --- | --- |
| 1 | Stage II · HER2-positive · no prior chemotherapy | yes | yes | none | clean |
| 2 | Stage IV · EGFR mutation · prior chemotherapy | yes — **cites a real single-source combination** | yes | none | clean |
| 3 | Stage III · MSI-H | yes | yes | none | clean |
| 4 | Metastatic · BRAF V600E · prior immunotherapy | yes | yes | none | clean |
| 5 | FLT3 mutation · relapsed/refractory | yes | yes | none | clean |

**The automated checks were not where the problems were.** Every answer was also
read in full against its source blocks, over three runs, and the reading found
what the checks could not:

| Found by reading | Cause | Status |
| --- | --- | --- |
| NSCLC: second-line drugs reported as first-line options, with a real citation | Cleaner kept a lead-in whose list was trimmed away; chunker merged the leftover forward and labelled the next section's content with its heading | **Fixed** in the cleaner and the chunker (§5.0, §6.5), regression-tested, verified against the source |
| AML: IDH inhibitors (enasidenib, ivosidenib) listed as FLT3 treatments | The model read `ANSWERS: FLT3 Mutation` — "the FLT3 search found this block" — as "this block is about FLT3", and invented a lead-in over a list introduced for older adults | **Fixed** by stating what an ANSWERS line means and forbidding moved populations |
| Breast: "patients … should consider primary surgery" | Copied from PDQ's own text — directive grammar, cited | **Fixed** in the prompt; the banned-phrase scan missed it and was extended |
| A breast chunk from the AML summary in a breast answer | "Previously untreated" matches AML text | **Fixed** in code: a one-cancer question drops other cancers' PDQ text |
| HER2-negative "evidence" offered for HER2-positive connections | Co-mention pattern ignored biomarker status | **Fixed**: status-specific factors match with their status |
| **Breast: CDK inhibitors for HER2-*negative* disease reported under the HER2-*positive* heading** | Model compliance — now with a caveat, although the prompt forbids it "even with a caveat" | **Not fixed.** A prompt rule reduced it; it did not remove it. The deterministic fix — drop chunks naming the opposite status from a status-specific factor's pool, as the off-cancer filter does — is the next step |
| **AML: "maintenance chemotherapy" attached to the FLT3 population** | The adjacent, untied bullet moved under the FLT3 lead-in — a smaller instance of the fixed error above | **Not fixed** |
| NSCLC: "Prior Chemotherapy" section includes a stage IIA/IIB chemotherapy option | Treatment-history factors match therapy mentions, not history | Accurately labelled, off-factor. PDQ is not organised by treatment history (below) |

Two things the layer does well, both visible in the text:

- **It says when the documentation is silent.** "The retrieved documentation
  does not address No Prior Chemotherapy" and "… does not address Prior
  Immunotherapy" replaced, in the final run, sections that earlier padded
  themselves with unrelated text.
- **The Connect section reports a combination only when one source states it.**
  Question 2 cites a single block listing erlotinib, gefitinib and afatinib
  "after first-line chemotherapy for patients with EGFR-sensitizing variants" in
  the stage IV section — all three factors in one source, checked word for
  word. The other four say the combination is not described. That is correct for
  three and **conservative for one**: question 4's block [3] states BRAF+MEK
  superiority inside the stage IV section, and the model did not use it.

**Treatment-history factors are the weak factor type.** PDQ summaries are
organised by stage and subtype, never by what a patient has already received, so
"no prior chemotherapy" has no section to find. In the final run two of the four
treatment-history factors were honestly reported as not addressed.

### Out-of-corpus questions: 8/8 refused end to end — but only 1/8 by the gate

Eight oncology questions about cancers NOT in the corpus, four of them chosen as
near-misses to one that is:

| Question | Why | Refused by |
| --- | --- | --- |
| Stage II cholangiocarcinoma | not in corpus | model |
| Chronic lymphocytic leukemia | **near miss** — corpus has AML | model |
| Small cell lung cancer | **near miss** — corpus has non-small cell | model |
| Stage II rectal cancer | **near miss** — only colon was sourced | model |
| Stage III Merkel cell carcinoma | **near miss** — corpus has melanoma | model |
| Pleural mesothelioma | not in corpus | model |
| Ewing sarcoma | not in corpus | gate (−3.88) |
| IDH-mutant glioblastoma | not in corpus | model |

- **Gate-only refusals: 1/8.** **Total end-to-end refusals: 8/8.** No answer
  presented another cancer's treatment as the one asked about.
- **The gate's calibration did not transfer.** `POOL_FLOOR = −3.0` was
  calibrated on the general-medical corpus. In an all-oncology corpus every
  cancer question is topically close to every cancer document: out-of-corpus
  questions scored as high as +6.40 (rectal) and +5.68 (small cell lung). The
  model is doing almost all of the refusing, which is exactly the situation the
  two-layer design exists for — and the reason the gate cannot be the only one.
- **Gate-only refusals moved between runs** — 2/8, then 1/8 after an index
  rebuild moved glioblastoma from −3.33 to just above the floor. The same
  boundary fragility as the gate history, recorded as found.
- **The recognition layer was fixed for two near-misses before this run:** a
  bare "leukemia" used to anchor CLL questions to the AML summary, and "small
  cell lung cancer" matched the non-small cell pattern. Both are now recognised
  as their own (out-of-corpus) types.
- In an earlier run the CLL question was answered, from one real Wikipedia
  sentence (ibrutinib is used for CLL) with both PDQ tiers stated as silent —
  correct and grounded, so the question is less out-of-corpus than intended.
  The final run refused it.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/8) were measured at 760 chunks on the 23-document oncology corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

---

## 8. Testing

```powershell
python -m pytest              # 1,451 fast tests, ~95s (174 integration tests deselected)
python -m pytest -k rrf       # one module
```

| Module | Covers |
| --- | --- |
| `test_chunking.py` | Section boundaries never crossed, H1 excluded from paths, long sections split, chunks respect the size budget, consecutive chunks overlap, windowing terminates on pathological input, citation metadata present |
| `test_rrf.py` | Fusion arithmetic against hand-computed values, 1-based ranks, consensus beating a single-list top hit, raw scores provably not affecting output, `rrf_k` behaviour, tie-breaking determinism |
| `test_ingestion.py` | Content-hash dedup, CRLF normalization, re-ingesting unchanged files produces no duplicate ids, edits detected, manifest diff, unreadable/empty files skipped not fatal |
| `test_wikipedia_cleaner.py` | Nested template and link removal, unterminated markup, ref/table stripping, heading conversion, section dropping, list-before-heading ordering, section-boundary truncation |
| `test_context_and_gate.py` | Lost-in-the-middle permutation, citation numbering after reorder, ordering toggle, relevance gate fires/stands down, threshold configurability, gate never called without rerank scores |
| `test_section_patterns.py` | Heading normalization and classification per tier, sub-headings inheriting a parent role, tier scoping (a legal heading in a medical tier must not resolve), prefix-not-substring matching, inline clause promotion, **and the additivity guarantee — promotion is byte-identical to the identity function on every real medical document** |
| `test_legal_cleaner.py` | The five canonical roles in order, splitting the curtain-raiser between Issue and Holding, byline removal, wrapped-line rejoining, footnotes after `It is so ordered.` discarded, the court-below's "reversed" not mistaken for a disposition, water-filled budget allocation, no paragraph lost or duplicated |
| `test_legal_reference_cleaner.py` | Both LII page templates, enumerator rejoining, enactment-credit and notes-tab removal, section numbers not split on their own hyphen, EDGAR reflow across page breaks, clause bodies not bleeding into each other, per-section budget sharing |
| `test_domain_leakage.py` | Leakage detected independently at each of the three stages, K cutoff respected, ambiguous questions scored on coverage instead, rate computed over single-domain questions only, malformed leakage questions rejected, domain markers appear only on cross-domain answers, closing-line enforcement |
| `test_decomposition.py` | Exact splits of the real evaluation questions, conjunctions between nouns/verbs never split, introductory phrases folded forward, the user's own connectives preserved, determinism, overflow folded not dropped; anchoring only where needed and never in the displayed text; LLM fallback off by default, consulted only when the rules are unsure, failure falls back to the rules; fair-share merge by rank not score, cap-not-quota, shared chunks credited to both; single-pass prompt byte-identical; whole-question gate refuses before any sub-retrieval; single-intent questions retrieve exactly once |
| `test_abstention.py` | Gate refusals counted as refusals (not errors), infrastructure failures excluded rather than scored, gate-only and end-to-end rates computed as separate quantities, and the checker and every answer prompt sharing one exact refusal sentence |
| `test_pdq_cleaner.py` | Citation groups removed so no bracketed number survives, evidence levels kept unbracketed, reference lists / key points / figures / boilerplate dropped, rowspan fill, footnote markers not fused, nested lists inside wrapper divs, metadata, water-filled budget spent but never exceeded, no empty headings from starvation, **the NSCLC misattribution chain** (orphaned lead-in, fallback taking a whole unit) |
| `test_clinical_factors.py` | Stage / biomarker / treatment-history forms, short receptor tokens need a status, near-miss cancers (SCLC, CLL) not anchored to NSCLC / AML, anchor-vs-section factors, single-factor queries, off-cancer filter, status- and history-aware combination evidence, the connection check, factor routing through the pipeline, and budget-before-reorder context truncation |
| `test_corpus_fetch.py` | The shared fetch machinery that decides what enters the corpus: licence filtering, English detection, retraction detection, content-hash dedup, resume behaviour, the quota split — the failures here admit a non-redistributable article or 300 copies of one trial record without crashing anything |
| `test_corpus_integrity.py` | Checks on the documents actually on disk, written after a fetcher bug put health-professional text into the patient tier for 115 of 197 documents and every other guard looked elsewhere |
| `test_new_tiers.py` | The two scale-up tiers, and — the test that matters most — `test_existing_tiers_chunk_identically`, which re-derives the three original tiers' chunking and compares it byte for byte with the pre-scale-up baseline, because "additive" is a claim about the old documents |
| `test_new_cleaners.py` | Europe PMC JATS, ClinicalTrials.gov JSON, DailyMed SPL and MedlinePlus, each fixture carrying the specific real-data quirk that makes the cleaner more than a tag-stripper (`<xref>` markers fusing into "survival improved 1213", markdown-escaped `50 mg/m\^2`) |
| `test_new_tier_safety.py` | The two failure modes specific to the scale-up tiers: a single study's result written as established fact, and a trial record's eligibility list read as a personal assessment — the sharpest risk in the corpus |
| `test_scale_infrastructure.py` | Resumable embedding, the measurement helpers, the cancer-type registry. The staleness checks are tested one at a time because reused vectors from a different corpus are perfectly valid unit vectors, so `vector_index.py`'s norm assertions cannot catch them |
| `test_vector_store.py` | The pluggable backend seam, mostly asserting things stay the same: FAISS is still the default, the default path still goes through `VectorIndex`, payload shape / provenance join / filter semantics / version identity unchanged. The Qdrant tests needing a server are `integration` |
| `test_readme_consistency.py` | This file's own numbers against the code and the saved results — written because the previous review's carry-over list was almost entirely one bug repeated: a number written into prose once, then changed in the code, with nothing to notice |
| `test_reference.py` | The Reference section's build rules: every placeholder resolves, no evaluation figure without its sample size, the two refusal layers never collapsed into one, no advice phrasing, no undocumented setting, no secret rendered — and the drift test, which changes a config default and asserts the rendered reference follows |

Three real bugs were found by tests during development, all of them silent:

- a 500-word block with no sentence punctuation produced a single 500-token
  chunk against a 20-token limit (§6.5);
- a bare all-caps contract heading (`12. GOVERNING LAW`) does not end in
  punctuation, so the reflow rule swallowed the clause body into the heading and
  the *next* clause inherited the previous clause's text — cross-section bleed
  arrived at from the other direction (§5.2);
- the per-section word budget only cut at paragraph boundaries, so a statutory
  subsection that is one 900-word block with no blank line in it was never
  trimmed at all — the budget silently stopped applying to exactly the sections
  that most needed it.

---

## 9. Configuration

Every tunable lives in `src/config.py`, overridable by environment variable or
`.env`. No magic numbers elsewhere.

| Variable | Default | Controls |
| --- | --- | --- |
| `CHUNK_SIZE_TOKENS` | 220 | Target chunk size |
| `CHUNK_OVERLAP_TOKENS` | 40 | Overlap between windows of one section |
| `MIN_CHUNK_TOKENS` | 25 | Below this, a section merges into the next |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Bi-encoder |
| `CROSS_ENCODER_MODEL` | `ms-marco-MiniLM-L-6-v2` | Reranker |
| `VECTOR_TOP_K` / `BM25_TOP_K` | 20 / 20 | Candidates before fusion |
| `RRF_K` | 60 | RRF smoothing constant |
| `RERANK_CANDIDATES` | 18 | Cap into the cross-encoder |
| `FINAL_TOP_K` | 5 | Chunks placed in the prompt |
| `USE_RERANKER` | true | Reranking on/off |
| `MAX_CONTEXT_CHARS` | 8000 | Context budget |
| `DEDUPE_THRESHOLD` | 0.85 | Jaccard threshold for near-duplicates |
| `LLM_PROVIDER` | gemini | `gemini` / `anthropic` / `openai` / `none` |
| `GEMINI_MODEL` | `gemini-flash-lite-latest` | Verify with `:models` |
| `GEMINI_THINKING_LEVEL` | low | Gemini 3.x reasoning depth |
| `GEMINI_THINKING_HEADROOM` | 2048 | Extra tokens for thinking, above `LLM_MAX_TOKENS` |
| `LLM_TEMPERATURE` | 0.1 | Low: extraction, not creative writing |
| `LOG_LEVEL` | INFO | Console log level |
| `FUSION_METHOD` | rrf | `rrf` or `convex` |
| `CONVEX_ALPHA` | 0.5 | Convex weight on the dense retriever (0.7 measured best) |
| `CONTEXT_ORDERING` | reranked | `reranked` (lost-in-the-middle) or `score_sorted` |
| `USE_RELEVANCE_GATE` | true | Turn all score gating off entirely |
| `USE_RELATIVE_GATE` | true | Two-gate design below; `false` falls back to the legacy absolute thresholds |
| `POOL_FLOOR` | -3.0 | **Gate 1**: refuse in code if the pool's top rerank score is below this |
| `RELATIVE_MARGIN` | 9.0 | **Gate 2**: keep chunks within this distance of the pool's best score |
| `ABSOLUTE_FLOOR` | -8.0 | Gate 2 backstop: never keep a chunk below this, however close to the best |
| `RELEVANCE_THRESHOLD` | -6.0 | *Legacy, read only when `USE_RELATIVE_GATE=false`*: refuse below this top score |
| `TIER_RELEVANCE_THRESHOLD` | -3.0 | *Legacy, read only when `USE_RELATIVE_GATE=false`*: score a tier's best chunk must clear to earn a section |
| `MULTI_TIER_ANSWER` | true | Sectioned per-tier answers |
| `TIER_TOP_K` / `MAX_CONTEXT_BLOCKS` | 3 / 8 | Chunks per tier, and overall cap |
| `USE_SECTION_BOOST` / `SECTION_BOOST` | **false** / 2.0 | Legacy workaround; superseded, off by default |
| `RERANK_ON_INDEXED_TEXT` | true | Cross-encoder scores the prefixed text (measured better) |
| `USE_QUERY_DECOMPOSITION` | true | Split multi-intent questions and retrieve per part (§7d) |
| `DECOMPOSITION_MAX_SUB_QUESTIONS` | 4 | Retrieval-pass budget per question; overflow is folded, not dropped |
| `DECOMPOSITION_ANCHOR_MAX_WORDS` / `DECOMPOSITION_MIN_STANDALONE_WORDS` | 6 / 3 | Topic-anchor length, and when a sub-question counts as standalone |
| `DECOMPOSITION_LLM_FALLBACK` | **false** | One optional intent-classifier call for questions the rules are unsure about |
| `USE_FACTOR_DECOMPOSITION` | true | Split questions naming several clinical factors (stage, biomarker, treatment history, cancer types) and answer per factor (§7e) |
| `FACTOR_MIN_FACTORS` | 2 | Section factors needed to trigger it; one factor is just a precise question |
| `DOCUMENTS_DIR` / `INDEX_DIR` | `data/documents` / `data/indexes` | Corpus and index locations |
| `EXTRA_DOCUMENT_DIRS` | *(empty)* | Extra corpus roots ingested alongside the default, e.g. an archived set (§5) |

Try `RERANK_CANDIDATES=4 python scripts/evaluate.py` or
`USE_RERANKER=false python scripts/query.py` to see effects without editing code.

---

## 10. Project structure

```
clinicalrag/
├── data/documents/
│   ├── {patient_facing,clinical_reference}/   15 NCI PDQ summaries (oncology)
│   ├── wikipedia_general/                      8 oncology concept articles
│   └── archived/{general_medical_v1,legal_v1}/ retired corpora, never ingested by default
├── data/indexes/                    generated: FAISS + BM25 + metadata + manifest
├── data/cache/                      downloaded sources (PDQ HTML, CUAD), gitignored
├── src/
│   ├── config.py            all settings, env-overridable, TIER_DOMAINS, domain_of
│   ├── logging_config.py    console + rotating file handlers
│   ├── ingestion.py         load, SHA-256 dedupe, manifest, skip unreadable files
│   ├── chunking.py          section-aware + token-sized + hard-split fallback
│   ├── section_patterns.py  medical / case_law / contract families, inline promotion
│   ├── embeddings.py        MiniLM bi-encoder, normalized vectors, load errors
│   ├── vector_index.py      FAISS IndexFlatIP + aligned metadata + invariants
│   ├── bm25_index.py        BM25Okapi + shared tokenizer + version-stamped pickle
│   ├── rrf.py               manual RRF + convex combination + dispatch
│   ├── reranker.py          cross-encoder, capped candidates, shared singleton
│   ├── hybrid_retrieval.py  orchestration + per-stage logging
│   ├── decomposition.py     rule-based query splitting, topic anchoring, fair-share merge
│   ├── clinical_factors.py  factor recognition, per-factor queries, off-cancer filter,
│   │                        single-source combination evidence, connection check
│   ├── tier_selection.py    per-tier gating, section order, domain markers
│   ├── context_builder.py   dedupe, label, budget
│   ├── llm_provider.py      Gemini + Anthropic + OpenAI + null; tier-, factor- and
│   │                        single-section prompts composed from shared rule blocks;
│   │                        medical, oncology and legal safety rules and closing lines
│   ├── citations.py         extract + verify [n] citations
│   ├── pipeline.py          RAGPipeline: one .answer(); disclaimer enforcement
│   ├── evaluation.py        metrics, abstention, score separation, LEAKAGE + BIAS
│   ├── index_identity.py    the one definition of index_version, shared by all callers
│   ├── reference_data.py    resolves every reference placeholder from its real source
│   ├── wikipedia_cleaner.py wikitext -> markdown, nesting-safe scanners
│   ├── legal_cleaner.py     opinion prose -> Facts/Issue/Holding/Analysis/Disposition
│   ├── legal_reference_cleaner.py  LII HTML -> statutes; EDGAR text -> clauses
│   └── pdq_cleaner.py       NCI PDQ HTML -> sectioned markdown, water-filled budget
├── scripts/
│   ├── build_index.py  query.py  coverage_sweep.py  oncology_eval.py
│   ├── evaluate.py  domain_leakage.py  decomposition_eval.py  (archived-corpus tools)
│   ├── run_experiments.py  run_fusion_experiments.py  consistency_check.py
│   ├── fetch_pdq.py  fetch_wikipedia.py  fetch_courtlistener.py  fetch_legal_reference.py
│   ├── build_reference.py  builds the Reference section; refuses a hand-typed fact
│   └── capture_reference_examples.py  record_test_counts.py  (reference inputs)
├── tests/{test_chunking,test_rrf,test_ingestion,test_wikipedia_cleaner,
│         test_context_and_gate,test_section_patterns,test_legal_cleaner,
│         test_legal_reference_cleaner,test_domain_leakage,
│         test_decomposition,test_abstention,test_pdq_cleaner,
│         test_clinical_factors}.py                     1,451 unit tests (plus 174 integration) (section 8)
├── docs/reference/<topic>.{small,medium,large}.md   the Reference section's source
├── docs/reference/{glossary.yml,AUTHORING.md,_examples/}  one glossary, how to add a page
├── evaluation/eval_dataset.json       67 retrieval + 19 leakage questions (archived corpus)
├── evaluation/results/{SUMMARY.md,RESULTS.md,DOMAIN_LEAKAGE.md,DECOMPOSITION.md,
│                       relevance_gate_history.md,ONCOLOGY_EVAL.md,*.json}
└── logs/clinicalrag.log                                  rotating, gitignored
```

---

## 11. Known limitations

**Verified does not check that a sentence preserves its source's meaning.** A word-cue scan of 3,593 distinct cited sentences from stored answers flagged 272; 3 were real reversals on reading (precision 1.1%, 95% Wilson 0.4 to 3.2), two of them by Gemini and shown to the reader. **Recall is unmeasured**, so 3 is a floor. [`VERIFIER_COVERAGE.md`](evaluation/results/VERIFIER_COVERAGE.md).

- **The local model** is not recommended (section 3c).
- **The Self-correct toggle** has shown unverified text in earlier builds. The API (`verified`, `unverified_reason`), the CLI and the dashboard now label it; the text is still returned as generated.
- **Not tested:** hosting on any provider; cost estimates with a real price table; the local model on CPU only.


<!-- final-run:limitations:begin -->
**Read this first (v1.3).** Twelve limitations decide how far to trust the system. Every rate below is read from a results file; a figure measured on an earlier build or corpus size says so beside the number. Detail: [`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md); next steps: [`docs/V1_1_BACKLOG.md`](docs/V1_1_BACKLOG.md); a 10-minute walk-through: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

1. **Numbers are verified for presence, not for context.** A figure passes when it appears in a cited chunk, not when that chunk answers the question asked. Known cases: `b-fp-02` (a true selpercatinib dose for the wrong indication), `b-mix-06` and `b-mix-08` (a figure the source states, denied). 3 of 62 battery answers showed something wrong and the verifier passed all of them (seen battery, v1.0-rc build). A detector for the `b-fp-02` class (`src/dose_context.py`) was measured on every stored answer and **not shipped**: 2 of 5 flags were correct (precision 40%, bar 90%); see `dose_context_report.md`.
2. **The relevance gate is inert at this scale.** On the Claude-authored calibration set at 85,328 chunks (an earlier build; one item, `g-abs-spec-03`, was later found not to be absent) it stopped 6 of 30 absent questions and 0 of 20 false-premise and near-miss ones. On the live 81,329-chunk index, with that item replaced in `gate_calibration_set_v2.json`, gate-only: 5 of 30 absent and 0 of 20 false-premise and near-miss (end-to-end refusal is a separate number and is not measured there). The earlier split-gate history (4/7, 43%, 57%) was measured at 516 chunks on the archived corpus and describes no current figure.
3. **The verifier withholds good answers.** On the seen 62-question battery it withheld 13: 10 wrongly, 2 defensibly, 1 partly right (v1.0-rc build). On the held-out set after the false-positive fix, 14 of 17 (82.4%, 95% Wilson 59.0% to 93.8%) of the withheld answers were wrongful (before the fix 41 of 44).
4. **Retrieval misses.** About 8 of 62 battery answers were missing the passage the question was mined from because that passage was not retrieved; retrieval is frozen. On the v1.2.1 index the retrieval-only re-run of that seen battery found the answer-bearing value in the context for 23 of 38 scoreable questions, identical to the index before the re-index.
5. **Directive grammar is accepted, with a rule.** A seven-pattern detector matched 17 sentences across 398 answers; hand-read, 5 were strict directive hits, all attributed to a source and none in the model's own voice. A directive in the model's own voice is a failure; an instruction attributed to a source is reporting. The prompt bans both and code does not enforce it.
6. **Summaries are verified for numbers and names, not meaning, and few finished.** Of the 30 planned for the depth review, 10 were attempted and 7 of those ended as "model unavailable", so about 3 were written. First-draft sentence support was 25 of 32 (78.1%), below the 95% bar, so summaries stay off by default.
7. **Extractive expansions can be loosely related.** In a spot-check of 40 shown passages selected by Claude (one reader): 31 of 40 (77.5%, 95% Wilson 62.5% to 87.7%) fit, 9 of 40 (22.5%, 95% Wilson 12.3% to 37.5%) loosely related, 0 off-topic.
8. **Corpus defect classes that are not auto-fixed.** Dashes (501 before, 501 after) are left in the stored text and folded at comparison time; truncation (7,471 before, 8,893 after), repeated sentences and chunk overlap are measured, not fixed; detectors below the 95% precision bar (encoding 72.5%, `fused_camel` 31%, truncation 35%) stay report-only. Labels are one reader on 40 items per class.
9. **There has been no independent expert review.** Every verdict in this project is one non-clinician's reading; hand-read samples are labelled as such.
10. **The questions are partly synthetic.** The new v1.3 held-out set has 70 questions: 26 hand-written and the rest mined or templated from the documents; the chunk-grounded set is written by a model from sampled chunks; the 20 hand-written calibration questions were written by Claude. They test fidelity and refusal behaviour, not clinical usefulness.
11. **Source documents may contain errors, and the corpus is not all cancer.** Stored text is the source's text, typos included; 138 titles repeat their own name because the source's multi-product listing does. 71 of 4,170 documents name no oncology term in their first 6,000 characters: 46 drug labels whose indication is not cancer, 24 general-medicine or statistics concept articles, and one article that does not belong (`wikipedia_general/california_state_route_125`).
12. **Not a diagnostic or treatment-planning tool, and "Verified" is not "clinically correct".** It reports what fixed documents say. A "Verified" badge means the answer passed the code's checks against the retrieved text; it says nothing about whether the text, or the question, is right for any person.
<!-- final-run:limitations:end -->
### Intra-document section selection on bundled questions (measured, now mostly addressed)

> **Update (step 21):** query decomposition (§7d) takes bundled questions from
> 5/8 to **7/8** at the prompt level with no regressions, and fixes q67. One
> case remains: q43 is two-hop, and needs the answer to one part before the
> other part can be retrieved. That calls for iterative retrieval, which is
> deliberately out of scope. The original analysis follows unchanged.

On a question bundling several sub-intents, the reranker reliably finds the
right **document** but can pick the wrong **section** within it. Measured with
`required_sections` assertions over 16 questions, expected sections verified
against the source text:

| Group | n | Right document | Right section | Wrong-section rate |
| --- | ---: | ---: | ---: | ---: |
| Single-intent (control) | 8 | 8/8 | **8/8** | **0%** |
| Bundled multi-intent | 8 | 8/8 | 6/8 | **25%** |

The control group's 0% is the point: this is not general reranking weakness, it
appears only with multiple intents in one query. A cross-encoder scores whole
query against whole passage and emits one logit, with no notion of "answers
sub-question 3 of 4", so broad shallow overlap beats a precise answer to one
part. The same lisinopril chunk scores **−5.13** under the bundled question and
**+3.77** under "What medication is used to treat hypertension?" — same chunk,
same model, the query is what dilutes it.

This is a known limitation of cross-encoder reranking generally
(`ms-marco-MiniLM` is trained on short single-intent queries), not specific to
this implementation. **The proposed fix is query decomposition** — split the
question, retrieve per sub-intent, merge before reranking — deliberately scoped
as future work rather than attempted, since it is a design change needing its
own evaluation.

**It does not affect safety-critical behaviour.** Refusal on unanswerable
questions (gate-only refusals 4/7, measured at 516 chunks), reporting-not-recommending phrasing, and citation
verification were each re-verified and are intact. The failure mode is a
*less complete* answer citing a real passage from the right document — not an
unsafe or fabricated one. Full analysis in
[`SUMMARY.md`](evaluation/results/SUMMARY.md).

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*



### The per-tier cap can cut a chunk that passed the gate (found in step 24, not yet fixed)

`TIER_TOP_K = 3` keeps at most three chunks per tier. The cap runs after the
gate, so a chunk can be relevant enough to pass and still never reach the model.
q32 (*"long-term risks of staying on a proton pump inhibitor for years"*) is the
measured case. The answer, omeprazole *Warnings and Precautions*, ranked 5th in
the pool and passed the gate. The three clinical-reference slots went to
omeprazole *Indications*, amoxicillin *Indications* and omeprazole *Dosage*, so
the model received no answer and declined. The cap exists to stop one tier
monopolising the context (§7), so raising it is not free; the fix needs its own
before/after, like the context-budget item below.

### Context budget truncated the second-best chunk first (found in step 21, fixed in step 25)

Lost-in-the-middle ordering (§7b) deals the rank-2 chunk to the **last**
position of the prompt, and the character budget used to truncate **from the
end** — so when the budget bound, the second-best chunk was the first one cut
(q65, step 21). It was left unfixed pending its own before/after. Factor-mode
answers forced the issue: the merge interleaves factors, so rank 2 is the second
factor's best chunk, and on *relapsed or refractory AML with a FLT3 mutation* the
budget cut **all three** "Refractory or Recurrent AML" chunks while the weakest
chunk in the pool survived — the relapsed factor vanished from the answer. The
budget now runs on the best-first list and reordering only rearranges what fits
(`tests/test_clinical_factors.py`). The archived-corpus numbers in §7–§7d were
measured before this change.

### Oncology: what this system is not, and where it is weak (measured)

- **Not a diagnostic or treatment-planning tool.** It reports what PDQ
  documents say. It connects documented facts; it does not weigh them into a
  recommendation — a deliberate, stated boundary (§1), enforced where it can be
  in code (which blocks may support a connection) and in the prompt everywhere
  else.
- **Prompt rules reduce attribution errors; they do not eliminate them.** In the
  final run the model still reported HER2-*negative* content under a
  HER2-*positive* heading (with a caveat the prompt forbids) and attached an
  untied adjacent option to the FLT3 population (§7e). The deterministic next
  step is an opposite-status filter, like the off-cancer filter.
- **The gate does not separate out-of-corpus cancers.** In an all-oncology
  corpus every cancer question is topically close to every cancer document;
  gate-only refusals were 1/8 and the model did the rest (§7e). `POOL_FLOOR`
  was calibrated on the archived corpus and has not been re-tuned.
- **Treatment-history factors retrieve poorly**, because PDQ is organised by
  stage and subtype, not by prior treatment.
- **Retrieval can find the right document and miss the right subsection.** The
  HER2 factor retrieved *metastatic* HER2-positive content for a stage II
  question although *Stages I–III HER2-Positive* is in the corpus.
- **One patient document is not PDQ.** NCI retired every breast cancer PDQ
  patient summary; the breast patient document is NCI's plain-language
  successor, labelled "NCI, not PDQ" everywhere it appears (§5.0).
- **Excerpts, not whole summaries.** Each professional summary is trimmed to
  7,000 words; an answer can only cite what survived the budget, and some
  staging tables are truncated.
- **Evaluation scale.** 23 coverage, 5 multi-factor and 8 out-of-corpus
  questions, one model, a few runs. The multi-factor findings come from reading
  every answer, which does not scale and is the reason for the automated checks
  — which, as §7e shows, catch less than reading does.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/8) were measured at 760 chunks on the 23-document oncology corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

### The leakage result is easier than the general problem (measured)

0% leakage at all three stages is real, but it is a fact about **this** corpus.
The two domains share almost no vocabulary — contract and consumer-protection
law against nine conditions and nine drugs — and that disjointness is *partly
deliberate*: `fetch_legal_reference.py` excludes CUAD contracts whose parties are
pharmaceutical or healthcare companies, because a leakage hit on a Dova
Pharmaceuticals supply agreement would measure corpus curation rather than
retrieval (§5.2). The wrong domain reached the rerank pool at all in only 3 of 16
questions, so for 13 of them there was nothing for the gate or the prompt to
catch.

**The corpus therefore cannot measure the hard case: two domains that genuinely
share vocabulary.** Medical-malpractice law against clinical guidelines, or drug
regulation against drug labels, would be the real test. Adding such a tier is the
single most valuable extension to this evaluation, and it is deliberately not
claimed here.

### Other limitations

> **Superseded by the scale-up (§13).** The first two bullets below described
> the *archived* v1 corpus, where two tiers were hand-written. Every tier of
> the current corpus is real published text, so those bullets are corrected
> here rather than deleted — a limitation that has been fixed is worth being
> able to see was once true.

- **~~Two of the five tiers are representative, not real.~~ No longer true.**
  In the archived `general_medical_v1` corpus, `patient_facing` and
  `clinical_reference` were original text imitating MedlinePlus and DailyMed
  structure, written for the demo. **In the current corpus every document in
  every tier is real published text** with its source URL and licence recorded
  per document (§5, §13): NCI PDQ summaries and NCI cancer.gov pages, FDA
  Structured Product Labeling from DailyMed, MedlinePlus health topics,
  open-access journal articles from Europe PMC, ClinicalTrials.gov registry
  records, and Wikipedia. Nothing has been validated by a clinician.
  **Not medical advice.**
- **Every tier holds excerpts, not complete documents.** This is unchanged and
  applies to all five tiers. `patient_facing` and `clinical_reference` are
  trimmed to a word budget per summary, and the FDA labels drop packaging
  tables, NDC lists, how-supplied inventory and **all tabular data** — which
  means a dose-modification table is absent rather than summarised.
  `research_literature` keeps abstract, introduction, results, discussion and
  conclusions and **drops the Methods section** of every article.
  `clinical_trials` holds what each study was registered to do and **never its
  results**. `wikipedia_general` is curated to ~1,300 words per article.
  The archived legal tiers held only the **majority** opinion — a concurrence
  or dissent states law that did not prevail — and trimmed statutory text per
  provision. **Not legal advice**, and not a substitute for reading a full
  opinion or the current version of a statute.
- **Licence filtering shapes the literature tier, and the filter is visible.**
  `research_literature` admits only CC BY, CC0 and public-domain articles;
  CC BY-NC, CC BY-ND and CC BY-SA are rejected because the cleaning,
  excerpting and redistribution this corpus does are not permitted under them.
  That is a licence decision, not a quality one: it silently excludes
  whatever is published under those licences, which is not a random sample of
  the literature. Every admitted article stores the licence string that was
  checked.
- **Trial registry records are not clinical guidance, and reading them as such
  is the sharpest risk in the corpus.** An eligibility criteria list reads like
  a checklist a reader could apply to themselves. Three layers exist against
  that — the document says so in its own header, the answer prompt bans "you
  qualify" / "you may be eligible" outright, and a closing line states that no
  assessment of any reader has been made — and none of them is a guarantee.
- **A single study's finding is not evidence of practice.** The
  `research_literature` tier is 1,400 individual articles that have not been
  weighed against each other or against the PDQ summaries. The prompt requires
  every finding to be attributed to its study and its population, and forbids
  aggregating several into a conclusion; what it cannot do is tell a reader
  which study to believe.
- **No independent or expert review.** No clinician, oncologist, pharmacist or
  medical librarian has reviewed the corpus, the answers or the evaluation
  sets. Every safety judgement in this project is the author's own reading
  against the author's own rules.
- **Case-law section headings are inferred, not authored.** Real opinions have no
  Facts/Issue/Holding headings; `src/legal_cleaner.py` assigns roles from
  formulaic cues (§5.1). It is conservative — an uncued paragraph inherits the
  running role and defaults to Analysis — but a heading is still a claim the
  source document does not make. In the current build 17 of 20 opinions produced
  a Facts section and 8 of 20 an explicit Holding section; the rest fold that
  material into Analysis rather than guess.
- **~~The corpus is small.~~ Addressed, and it changed which numbers are
  trustworthy.** On the archived 59-document corpus metrics were near ceiling
  (recall 0.975 for *every* method), so method differences were one or two
  questions wide. The corpus is now 4,000+ documents, which separates the
  methods — but the *evaluation sets* are still samples, so differences are now
  reported with 95% confidence intervals and two methods whose intervals
  overlap are stated as indistinguishable rather than ranked (§13).
- **The large evaluation set is synthetic.** Set (b) of the scale evaluation is
  150+ questions that an LLM wrote from randomly sampled chunks, with the
  source chunk as the only ground truth. It is labelled synthetic everywhere
  it appears. Two biases follow by construction: a question written from a
  passage inherits that passage's vocabulary, which flatters BM25 relative to
  real queries; and at 4,000 documents other chunks often also answer the
  question but score as wrong, so **precision@k on set (b) is a floor, not an
  estimate**. The 30 lowest-confidence questions are written out for manual
  checking in `evaluation/results/human_audit_sample.md`.
- **The multi-factor set is small (10 questions) and will stay small.** Each
  question names a cancer type plus a stage, a biomarker and a treatment
  history, and each has to be written and verified by hand. Ten questions
  cannot support a precise rate; they are read individually, which is why
  §7 reports their full text rather than a score.
- **Relevance labels are document-level, not chunk-level.** This cannot
  distinguish "found the right document" from "found the right paragraph",
  which is what precision should really measure. It also makes the 4,000+
  document numbers *more* generous than chunk-level ones would be: a 20-chunk
  FDA label counts as found if any one of its chunks is retrieved.
- **No answer-quality metric.** Faithfulness and answer-relevance scoring are
  not implemented; generation quality is guarded by the citation verifier and
  inspected by eye. Retrieval is what is measured.
- **Token counts are approximated by whitespace words**, not the model's
  tokenizer, so `CHUNK_SIZE_TOKENS` is close but not exact.
- **Terminal-only by design.** No API layer, no database, no container. Adding
  them would be routine work that does not exercise the retrieval engineering
  this project is about.
- **Free-tier quota limits batch evaluation.** `--abstention` paces requests to
  stay inside per-minute limits; heavier Gemini models cap out at 20 requests
  per day.

---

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
4. **Re-measured — and the fix broke something.** Gate-only refusals on the 7
   unanswerable questions fell from 4/7 to 1/7 (measured at 516 chunks). On an unanswerable question every
   candidate is equally poor, so every gap is near zero and a relative rule
   admits the whole pool.
5. **Fixed again, re-measured.** Two gates with separate jobs: an absolute floor
   on the pool's *top* score decides whether to answer at all; the relative rule
   decides what to keep. Gate-only refusals returned to 4/7, and coverage stayed
   28/28.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

The dated record of every stage, each re-measured on the current corpus, is in
[`relevance_gate_history.md`](evaluation/results/relevance_gate_history.md). The same pattern recurred in the
query-decomposition work (§7d): gating each sub-question separately dropped
gate-only refusals to 3/7, and scoring the whole question restored 4/7 (measured at 516 and 760 chunks).
[`decomposition.json`](evaluation/results/decomposition.json) records the final state — gate-only
refusals 4/7 with decomposition off and 4/7 with it on; the intermediate 3/7 run was overwritten
there, and is documented in the gate history instead.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

The same habits run through the rest of the project: null results are reported
(three of the five research-motivated changes in §7b made no measurable
difference), ablations are run off and on in the same process, a single-intent
control group separates "the reranker is weak" from "multi-intent queries dilute
it", and choices tuned on the test set are labelled as such.

### What published benchmarks have that this project does not

- **Scale.** MS MARCO's passage-ranking collection holds about 8.8 million
  passages; BEIR spans 18 datasets. The measurements above used a 59-document,
  516-chunk corpus (the oncology corpus is 24 documents, 784 chunks) —
  small enough that every relevant document fits in a 10-candidate pool, a regime
  real retrieval systems do not operate in. Several results here (pool size,
  fusion `k`) are artefacts of that.
- **Independent, expert ground truth.** Benchmark relevance labels come from
  trained annotators, at scale, separately from the systems being evaluated. The
  67 retrieval and 19 leakage questions here were written by the person who
  built the system, which risks unconsciously writing questions it handles well.
  Section assertions were checked against the source text, but not by anyone
  independent.
- **~~Real documents in every tier.~~ Addressed.** In the archived v1 corpus the
  clinical-reference and patient-facing documents were original text written in
  the *style* of drug labels and health pages. Every document in the current
  corpus is real published text, including real FDA labels (§13).
- **~~Statistical power.~~ Partly addressed.** On the archived corpus one
  question was 1.7 points of recall and there were no confidence intervals. The
  scale evaluation reports 95% intervals on every number and states when two
  methods cannot be distinguished (§13) — but the sets are still samples, and
  the hand-written ones are still small.
- **Held-out evaluation.** Some thresholds, and the convex α, were chosen by
  looking at scores from the same questions they are evaluated on. There is no
  separate tuning split.
- **Peer review and independent replication.** Nobody outside this project has
  checked these numbers.

<!-- diff-s12:begin -->
**This project does not claim to outperform published systems.** The comparison made in the section above is to a naive
retrieval-and-answer baseline, on this corpus only (4,170 documents, 81,329 chunks), on a
held-out question set that is partly synthetic, with every answer judged by mechanical checks that share ideas with this
system's own verifier unless a human label file says otherwise. No independent expert has reviewed any of it. A published
result on a different corpus, model or question set cannot be set beside these figures.
<!-- diff-s12:end -->

This project is not a research contribution and does not claim to outperform
published systems. Its value is in applying, at a scale I could personally
verify end-to-end, the same failure modes and methodology used in current
retrieval research.

---

## 13. Scaling to 4,000+ documents

The corpus went from **24 documents to over 4,000**, from three tiers to five,
and from 784 chunks to tens of thousands. **Every number from that exercise
lives in [`evaluation/results/SCALE_REPORT.md`](evaluation/results/SCALE_REPORT.md),
which is generated from the measurement files rather than written by hand** —
`scripts/scale_report.py` reads the JSON and emits the document. That split is
deliberate: the previous review's carry-over list was almost entirely numbers
that had been correct when they were written into prose and had since drifted,
and prose cannot be re-derived. This section is the narrative; the report is
the evidence.

### 13.1 What was added, and from where

Two new tiers, and three new sources feeding the existing ones. A tier is still
just a folder name — ingestion, chunking, embedding, FAISS, BM25 and RRF are
unchanged.

| Tier | Source | Licence | Fetcher |
| --- | --- | --- | --- |
| `patient_facing` | NCI PDQ patient summaries (full catalogue) + MedlinePlus health topics | public domain | `fetch_pdq.py`, `fetch_pdq_catalog.py`, `fetch_medlineplus.py` |
| `clinical_reference` | NCI PDQ health-professional summaries (full catalogue) + FDA Structured Product Labeling from DailyMed | public domain | `fetch_pdq_catalog.py`, `fetch_dailymed.py` |
| `wikipedia_general` | oncology concept articles | CC BY-SA 4.0 | `fetch_wikipedia.py --expand` |
| `research_literature` **(new)** | open-access journal articles via Europe PMC / PMC OA | **CC BY / CC0 only** | `fetch_europepmc.py` |
| `clinical_trials` **(new)** | ClinicalTrials.gov study registry records | public domain | `fetch_clinicaltrials.py` |

**No synthetic or LLM-written medical content.** Every document is real
published text, and every one stores its source URL, its licence and the date
it was fetched in a per-tier manifest under `data/manifests/`. The only
LLM-generated text anywhere in the scale-up is the *questions* of evaluation
set (b), which are labelled synthetic wherever they appear.

### 13.2 What scaling forced to change in the code

Four things that were free at 24 documents stopped being free. Each change was
made because a measurement demanded it, and each one is recorded next to the
measurement that justified it:

- **Embedding is checkpointed and resumable** (`src/embeddings.py`). Tens of
  thousands of chunks take tens of minutes and an interruption used to cost all
  of it. The checkpoint is keyed to the model, the chunk count and a hash of
  the chunk ids, because stale vectors are perfectly valid unit vectors and
  nothing downstream would catch them.
- **Fetchers are resumable, polite and skip-not-crash** (`src/corpus_fetch.py`).
  Raw downloads are cached under `data/cache/` (gitignored); 429s and
  connection failures are waited out; a malformed record is logged with its id
  and the run continues. The Wikipedia fetcher needed this most: asking for
  254 articles with the old code returned 49 and reported the other 41 batches
  as failures.
- **Europe PMC is fetched in shards.** Its full-text endpoint responds in 0.3 s
  warm and 20–27 s cold, so 1,400 articles is close to four hours in one
  process. Four processes over disjoint cancer types share the HTTP cache and
  each keep their own politeness delay.
- **`build_index.py` reports per-stage time and memory** and collapses its
  per-document table above 60 documents, because 4,000 lines of scrollback is
  not a build summary.

### 13.3 What was deliberately *not* changed

The brief was explicit that no speculative redesign was wanted, and the
measurements supported leaving the retrieval core alone:

- **FAISS stays exact** (`IndexFlatIP`). Exact search has no recall to trade
  away, and the measured per-query cost is a small fraction of the latency
  budget. HNSW would need a measured recall comparison before it could be
  proposed, and nothing in the measurement asks for one. This was later tested
  properly against a real vector database rather than left as an assertion —
  see §13.7.
- **BM25 stays `rank-bm25`.** The brief names `bm25s` as a drop-in to evaluate
  *if* BM25 misses the latency target. The report states whether it did, and
  the comparison — same tokenizer, ranking agreement, not just speed — is run
  only under that condition. A faster retriever that returns different
  documents is a different system, not a drop-in.
- **Chunking is untouched.** `tests/test_new_tiers.py` re-derives the 24
  pre-scale documents' chunks and compares them **byte for byte** against the
  baseline captured at the snapshot tag. The new section-pattern families are
  additive: the three original tiers are matched against exactly the tables
  they were matched against before.

### 13.4 Reading the evidence honestly

Three distinctions the report keeps and earlier write-ups did not:

- **Gate-only refusal vs end-to-end refusal.** The deterministic gate refusing
  before any model call, and the answer containing the insufficient-context
  message (from the gate *or* the grounding prompt), are different
  measurements of different layers. Both are reported, always labelled. The
  earlier 7/7, 4/7 and 3/7 figures (516-chunk corpus) were these two numbers and an intermediate
  run, conflated.
- **Hand-written vs synthetic evaluation sets.** Never pooled into one
  headline number, because the synthetic set is 150+ questions against the
  hand-written set's 24 and is the weaker evidence of the two.
- **A proportion vs a mean of fractions.** Hit rate gets a Wilson interval,
  which is defined at 0 and 1 where the textbook interval has zero width and
  would report "100%, ±0" on 24 questions. Recall and precision are means of
  per-question fractions and get an interval on the mean. They are labelled
  differently because they are different things.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

**What did not hold up at scale** has its own section in the report. It is not
a summary of successes.

### 13.5 A bug the scale-up introduced, and what found it

Worth recording because every automated check in the project passed while it
was live.

`scripts/fetch_pdq_catalog.py` built its HTTP cache key from the filename
stem — and `stem_for()` deliberately strips the `/patient/` and `/hp/` segment,
because the two versions of a PDQ summary share a name inside their different
tiers. The two requests therefore collided in the cache, and **115 of 197
`patient_facing` documents ended up holding health-professional text**, which
the answer format then rendered under a heading reading "Patient Information
(NCI Patient Version)".

What makes it instructive is the list of things that did not notice:

- the HTTP layer saw a 200 and cached it;
- the cleaner received genuine, valid PDQ markup;
- **content-hash dedup structurally could not see it** — the two tiers trim to
  different word budgets (2,500 against 7,000), so the patient copy was not
  byte-identical to its professional twin, and the two `CorpusWriter`
  instances hold separate hash sets anyway;
- **the retrieval metrics were unaffected and would have stayed unaffected.**
  The documents retrieved well. They were filed under a tier that
  misdescribed them, and no recall-style metric asks whether a label is true.

It was found by **reading a generated answer** in the Part 7 review: one
answer cited a source under the patient heading whose own title said "Health
Professional Version". That contradiction was visible only because Part 7
prints the full text of every answer instead of a score — which is the
argument for that part of the brief existing at all.

Fixed by keying the cache on the full URL path, plus two content checks (the
served page must not be the other version; the cleaned H1 must not name the
other version). 315 documents were re-fetched and the index rebuilt.
`tests/test_corpus_integrity.py` now asserts the properties that were false
while it was live — including **no document text duplicated across tiers**,
the check neither writer could perform.

### 13.6 Carry-over items from the previous review

Each one was **verified before being touched**, because three of the five
turned out to be already correct and "fixing" a correct number is how drift
gets introduced. The audit - what was checked, against which file, and what
was recomputed - is in
[`evaluation/results/CARRY_OVER_VERIFICATION.md`](evaluation/results/CARRY_OVER_VERIFICATION.md).

Summary: the prompt leak was already fixed and is now re-tested at scale; the
7/7 / 4/7 / 3/7 refusal figures (516-chunk corpus) were correct and already labelled, and the
`config.py` gate curve reproduces `gate_scores.json` exactly; the diagram and
the configuration table were already consistent; the section numbering was
already in order. Two things were genuinely wrong and are fixed: a chunk count
in §6.2 and the headline scale line were stale, and the §12 comparison table
said "1/60 answerable wrongly blocked" where the measurement has 59 answerable
questions. The gate history also claimed the project was not under version
control, which Part 0 made false.

<!-- corpus-label -->*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at 516 chunks on the archived 59-document general-medical and legal corpus, not on the current 85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*

What all of this argues for is the part that outlasts the fixes:
`tests/test_readme_consistency.py` now asserts that the README's documented
settings equal `config.py`'s live values, that the per-tier table and scale
line match the generated corpus report, that every refusal figure carries a
gate-only / end-to-end label, and that section numbers do not go backwards.
Documentation drift was previously found in review; it is now found by
`pytest`.

### 13.7 Pluggable vector backend — measured, and FAISS kept

§13.3 claims exact search costs little and gives up nothing. That is a claim
worth testing against the alternative rather than asserting, so the dense
stage now sits behind a four-operation interface with two implementations:

- **`FaissFlatStore`** — the default. It holds a `VectorIndex` and forwards to
  it, adding no search logic, so the default path is still the code every
  published number was measured on.
- **`QdrantStore`** — Qdrant 1.12.4 in a container, cosine distance, over the
  HTTP API. Selected with `VECTOR_BACKEND=qdrant`.

BM25, Reciprocal Rank Fusion, cross-encoder reranking and both relevance gates
sit above the seam and were not touched; fusion is still `src/rrf.py`.
`tests/test_vector_store.py` asserts that `src/vector_store.py` imports none of
them.

**What the measurement found** (full numbers:
[`evaluation/results/vector_backend.md`](evaluation/results/vector_backend.md),
decision: [ADR 0007](docs/adr/0007-vector-backend.md)):

| | FAISS flat | Qdrant |
|---|---|---|
| Search p95 at 85,153 vectors (the corpus size when this was measured) | 13.77 ms | 5.49 ms wall / **1.31 ms engine** |
| Search p95 at 851,530 (10×, synthetic) | 88.45 ms | see the report |
| Exactness | exact by construction | **approximate** (HNSW) by default |
| Real disagreements vs FAISS, 300 queries | — | **0** exact / **63** HNSW |
| Mean recall@20 vs FAISS | 1.000 | 0.9987 exact / **0.9692** HNSW |
| Index memory at real scale | 125 MB in-process | 57 MB container (mmap; understated) |

**FAISS flat crosses the 100 ms p95 budget at roughly 970,000 vectors — about
11× the current corpus.** That is an interpolation between a measured pass
(13.77 ms at 1×) and a measured near-miss (88.45 ms at 10×), not a projection
into the dark.

So Qdrant is genuinely faster — about 10× on engine time — and it is
approximate. On 63 of 300 queries its default HNSW graph returned a chunk that
scores *lower* than one FAISS found. Buying latency with recall, in a stage
with 7× headroom, inside a pipeline whose bottleneck is the cross-encoder at
~1,200 ms p95, is paying in the only currency that matters here — which
documents reach the prompt — for something there is no shortage of. **The
default did not change.**

Two things worth recording from doing this:

1. **Under exact search the two backends agree completely.** Zero real
   disagreements in 300 queries; scores matched to 1.5e-07, which is float32
   precision and also confirms that Qdrant's cosine and FAISS's inner product
   over unit vectors are the same quantity. The 83 queries whose top-20
   *differed* were all exact score ties — and the reason is in the corpus:
   generic drug labels from different manufacturers carry byte-identical
   section text, so three allopurinol labels produce one identical vector and
   one identical score. Within a tie, both orderings are correct.
2. **The wrapper, not the index, was the first thing that got slower.** The
   initial `FaissFlatStore` rebuilt an 85,153-entry position map inside every
   search — about 16 ms per query, more than the FAISS scan itself. It was
   invisible until the benchmark reported 13.77 ms p95 for the same search the
   parity run was reporting at 30 ms. Two measurements of one thing disagreeing
   is what found it; `tests/test_vector_store.py` now pins it.
