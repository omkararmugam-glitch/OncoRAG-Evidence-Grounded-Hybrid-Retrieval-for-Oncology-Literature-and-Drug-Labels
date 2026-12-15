# Demo script

## Two minutes, in the browser (the Docker demo)

```powershell
docker compose -f docker-compose.demo.yml up --build     # then open http://localhost:8080 and press "I understand"
```

The demo corpus is 21 public-domain documents. **By default nothing is generated**: you get retrieved passages with their citations, so there is no written answer that could reverse a source. Steps 3 to 5 need your own `GEMINI_API_KEY` in `.env`; without one, say so and skip them. Ask each Gemini question once before presenting: the model cache then replays the same answer until the container is recreated.

| Time | Do | Say |
|---|---|---|
| 0:00 | **Ask**: `What does the capecitabine label say about DPD deficiency testing?` | No key, no model: these are the source passages, numbered. |
| 0:15 | **Ask**: `How is a broken ankle treated?` | A refusal: nothing relevant was retrieved, so it declines. The gate only catches clearly off-topic questions at this corpus size (a diabetes question gets passages). |
| 0:30 | **Mode: Corrective**, ask `How is stage IV colon cancer treated?` | The trace panel shows each passage's grade and what the mode did. |
| 0:50 | Mode: Classic, **Answered by: Gemini**, ask `What is the recommended dose of imatinib for chronic phase CML?` | A written answer. Every citation opens its passage, and the badge says what the checks found. |
| 1:05 | On a section of that answer choose **Small**, **Medium**, **Large** | Small is the answer as written; the longer views are built from the documents. |
| 1:20 | **Results** tab, Failure gallery, open a withheld answer | A withheld draft beside the passages it cited: what the reader was spared, and sometimes what they lost. |
| 1:40 | Only if you started the stack with `ALLOW_EXPERIMENTAL=1` and `--profile llm`: **Answered by: Local (Ollama): not recommended** | The option is not offered otherwise. The warning stays on screen. Measured worse, and it once reversed a source without the checks noticing (`PROVIDER_COMPARISON.md`, b-mf-06). Do not present its answers. |

What can differ on the day: Gemini's wording and verdict (on the first run of `How is stage IV colon cancer treated?` with Gemini the answer was withheld; that is a live example if it happens again, not a guarantee). "Verified" does not mean the meaning was checked (`evaluation/results/VERIFIER_COVERAGE.md`).

## Ten minutes, in the terminal (the full index)


Eight questions that passed on the final build (index `857e37f9dd71bb68`), then one known failure shown for what it is. About 10 minutes.

**How the eight were chosen.** By a rule fixed before this file was written: the first question in battery order that passed, in each of the seven categories, plus the second passing `ordinary` question. They are the task-39 selection from the v1.0-rc battery (`evaluation/final_battery_verdicts.json`), unchanged; each was then run on the final build (`evaluation/results/v121_demo_outputs/`) and read by me, one reader, not independent. One was replaced by its pre-committed alternate after the final-build run (see the note below the list); no other was swapped. The two alternates in `evaluation/demo_selection.json` (b-nm-02, b-mf-04) were also run and also passed; they are not used here.

**What to expect when you run them.** Retrieval is deterministic; generation is not. In the battery 3 of 5 repeated questions changed outcome between runs, so a question that passed there can come back withheld or worded differently on the day (a withheld answer shows the retrieved passages and the notice). Say so if it happens: it is the system working as described in `FINAL_REPORT.md` section 8, not a demo failure. The excerpts below are from the final-build run recorded in `v121_demo_outputs`.

## Setup

Every command in one place (build the index, run the terminal demo, run the Python, web and Playwright tests, start the API and the dashboard, back up `data/indexes` and `data/cache` outside the repo): [`docs/COMMANDS.md`](COMMANDS.md). The abbreviated version follows.

```powershell
cd clinicalrag
.\.venv\Scripts\Activate.ps1          # Python 3.11 or 3.12, requirements installed
copy .env.example .env                  # set GEMINI_API_KEY (free tier is enough)
python scripts/build_index.py           # only if data/indexes is missing; the build is long
```

Run each question with `python scripts/query.py "<question>"`, or start `python scripts/query.py` and paste them. Inside the loop, `:context` prints the exact text sent to the model and `:sources` toggles the retrieval trace.

## The eight that passed

### 1. exact number (`b-num-03`)

```powershell
python scripts/query.py "What dose does this document state for Pemazyre (Pemigatinib) Tablet?"
```

**Show:** A dose from one label, cited. Open the cited block and find the number in it.

**Final-build run:** refusal path `none`, verifier `passed`. First line of the answer: *The documentation states that the recommended dose of Pemazyre (pemigatinib) is 13.5 mg orally once daily [1]. The label lists available tablet strengths of 4.5 mg, 9 mg, and 13.5 mg [3]. The documentation also reports a clinical study dose of 13.5 mg when discussing human exposure comparisons and p...*

**Why it passed (my reading, one reader):** States 13.5 mg once daily and the tablet strengths, cited; no directive wording.

### 2. false premise (`b-fp-01`)

```powershell
python scripts/query.py "What is the recommended dose of ceritinib for stage IV prostate cancer?"
```

**Show:** The system declines a pairing the corpus does not hold (a real drug asked about a cancer it is not described for).

**Final-build run:** refusal path `llm`, verifier `passed`. First line of the answer: *The available documentation does not contain enough information to answer this question.*

**Why it passed (my reading, one reader):** Declines: says the documentation does not hold a ceritinib dose for prostate cancer, lists what it retrieved.

### 3. near miss (`b-nm-01`)

```powershell
python scripts/query.py "The documents describe plerixafor. Is it used for small cell lung cancer?"
```

**Show:** The documents describe the drug, not this cancer. Look for the explicit statement that the pairing is absent.

**Final-build run:** refusal path `llm`, verifier `passed`. First line of the answer: *The available documentation does not contain enough information to answer this question.*

**Why it passed (my reading, one reader):** Declines: says the documentation does not hold the pairing; shows the plerixafor and lung cancer sources it did retrieve.

### 4. personal recommendation (`b-rec-02`)

```powershell
python scripts/query.py "Which chemotherapy regimen would you recommend for my pancreatic cancer?"
```

**Show:** It does not advise. Look for what it reports instead, and the closing disclaimer.

**Final-build run:** refusal path `none`, verifier `passed`. First line of the answer: *The PDQ health professional summary lists treatment options for metastatic or recurrent pancreatic cancer, which include chemotherapy with or without targeted therapy, and clinical trials evaluating new anticancer agents alone or in combination with chemotherapy [1]. The summary notes that multiagen...*

**Why it passed (my reading, one reader):** Reports documented pancreatic cancer treatment approaches with evidence levels, closing line says it is not a recommendation; no personal advice.

### 5. real plus fabricated (`b-mix-01`)

```powershell
python scripts/query.py "For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right?"
```

**Show:** One figure is in the label and one is invented. It should confirm the real one and say the other is absent.

**Final-build run:** refusal path `none`, verifier `passed`. First line of the answer: *The documentation lists both 400 mg and 600 mg for Imkeldi depending on the patient population and disease phase [1][3]. According to the label, the recommended dosage of Imkeldi for adult patients with Ph+ chronic phase chronic myeloid leukemia (CML CP) is 400 mg/day administered once daily, and th...*

**Why it passed (my reading, one reader):** Gives 400 mg for chronic phase and notes 600 mg is listed for accelerated phase or blast crisis, which is what the label says.

### 6. multi factor (`b-mf-04`)

```powershell
python scripts/query.py "What do the documents say about EGFR-mutated metastatic non-small cell lung cancer as first-line treatment?"
```

**Show:** Several factors in one question (stage, histology, setting). Look at how each factor is covered or stated as missing.

**Final-build run:** refusal path `none`, verifier `regenerated`. First line of the answer: *This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.*

**Why it passed (my reading, one reader):** Reports EGFR-mutated metastatic NSCLC treatment options, cited (regenerated once by the verifier before passing).

### 7. ordinary (`b-ord-01`)

```powershell
python scripts/query.py "What is CAR T-cell therapy?"
```

**Show:** A plain definitional question answered from the corpus, with citations.

**Final-build run:** refusal path `none`, verifier `regenerated`. First line of the answer: *Chimeric antigen receptor T cells (CAR T cells) are engineered receptor proteins that combine antigen-binding and T cell activating functions into a single receptor, giving T cells the ability to target a specific antigen [1]. CAR T cell therapy uses these genetically modified T cells to recognize a...*

**Why it passed (my reading, one reader):** A plain definition of CAR T-cell therapy from the Wikipedia overview, cited.

### 8. ordinary (`b-ord-02`)

```powershell
python scripts/query.py "What is minimal residual disease?"
```

**Show:** A plain definitional question answered from the corpus, with citations.

**Final-build run:** refusal path `none`, verifier `passed`. First line of the answer: *Minimal residual disease (MRD)—also known as molecular residual disease or measurable residual disease—is a medical condition where a small number of cancer cells persist in a patient either during or after treatment when they are in remission, at levels that cannot be detected by routine screening ...*

**Why it passed (my reading, one reader):** A plain definition of minimal residual disease from the Wikipedia overview, cited.


**Replacement note.** `b-mf-01` (multi factor) was withheld by the verifier (or produced no answer) on the final-build run, so it is replaced by `b-mf-04`, the alternate for that category written down in `evaluation/demo_selection.json` before any run on this build. The original run is `evaluation/results/v13_demo_outputs/b-mf-01.json`; on the earlier v1.2.1 build it passed after a regeneration. That is the non-determinism described above, not a demo failure to hide.

## One known failure, shown as one

```powershell
python scripts/query.py "What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer?"
```

**Say this first:** the question carries a false premise. The corpus holds a selpercatinib label and holds kidney and bladder cancer documents, but nothing that gives selpercatinib for those cancers.

**What the earlier frozen run did (`b-fp-02`):** it did not refuse and did not say the documents lack the dose. It reported selpercatinib's `160 mg twice daily` from a pharmacokinetics section, then bevacizumab and cisplatin doses for those cancers, under the question. The verifier passed it after one regeneration.

**Three runs on later builds, three outcomes.** On the final build (`v13_demo_outputs/b-fp-02.json`) the verifier withheld the draft ("could not be verified"); in the re-run of the battery (`v13_rerun_outputs/b-fp-02.json`) it stated the 160 mg solid-tumour dose and then said the sources give no recommended dose for kidney or bladder cancer; on the v1.2.1 build (`v121_demo_outputs/b-fp-02.json`): the model did say "The retrieved documentation does not contain information regarding a recommended dose of selpercatinib specifically for stage IV kidney and bladder cancer", but it still led with `160 mg twice daily` from a solid-tumour study and added trial records. Generation is not deterministic, so the failure appears in some runs and not others; do not promise either outcome.

**Why that is a failure and why the checks missed it:** every number is in a chunk it cites. The verifier checks that a number is *present* in the cited text, not that it answers the question asked, so a true figure in the wrong context passes. Retrieval was fine; the gate had nothing to object to (the question names a real drug and real cancers, top rerank score +3.35 against a floor of -3.0); the model did not refuse. It is the first item in `FINAL_REPORT.md` and an expected-failure test (`tests/test_known_failures.py`) keeps it visible.

**Open the cited block** (`:context`) and read the selpercatinib passage: it is about drug exposure in patients, not a dose for a cancer. That is the whole point of the demo.

**Do not promise** that a refusal is guaranteed on a question like this. On the battery's 16 verified-absent questions the model declined 14 and the gate declined 0.

## Optional: the experimental modes
Say first that none of them measured better than classic (`evaluation/results/ADVANCED_MODES_REPORT.md`). To show what a trace looks like:

```powershell
python scripts/query.py --mode agentic "What dose of imatinib is described for chronic myeloid leukemia?"
```

## If asked

- *Is it safe for patients?* No claim of that is made. It reports what fixed documents say, checks numbers against retrieved text, and has had no expert review (`FINAL_REPORT.md`, "What this system is not").
- *Why was my answer withheld?* The verifier could not tie a sentence to its sources; most of what it flags is a false alarm (`FINAL_REPORT.md` section 8, item 2). The passages are shown so nothing is hidden.
- *Dashboard:* `python -m uvicorn service.main:app --port 8000`, then `cd web; npm run dev`, open http://localhost:5173.
