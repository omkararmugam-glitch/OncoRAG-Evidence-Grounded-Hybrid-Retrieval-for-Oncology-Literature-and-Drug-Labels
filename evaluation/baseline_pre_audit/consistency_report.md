# Answer Consistency Report

Generated: 2026-09-07T16:04:09.571594+00:00

- Model: `gemini-flash-lite-latest` (provider: gemini)
- **Temperature: 0.1** - the setting most directly responsible for run-to-run variation
- Runs per question: 5
- Context ordering: `reranked`
- Relevance threshold: -6.0

Retrieval is deterministic - the same query over the same index returns the same chunks every time. So any variation below comes from the language model, not the retriever.

## Headline

**Every question returned the same verdict in all 5 runs.** The answerable / insufficient-information decision never flipped.

**3 of 7 questions cited a different set of sources on at least one run.**

**Every question produced the same sections_included in every run.** Multi-tier sectioning did not introduce new run-to-run variation.

## Question by question

### `q20` — At what eGFR is metformin contraindicated?

Expected: **answerable**

- Verdict: **ANSWERED** in all 5 runs.
- Sections: **clinical_reference** in all 5 runs.
- Sources: identical in all 5 runs.

### `q52` — What is herd immunity and how does it protect a population?

Expected: **answerable**

- Verdict: **ANSWERED** in all 5 runs.
- Sections: **wikipedia_general** in all 5 runs.
- Sources: identical in all 5 runs.

### `q38` — Which medicines are first-line for treating high blood pressure and how are they dosed?

Expected: **answerable**

- Verdict: **ANSWERED** in all 5 runs.
- Sections: **wikipedia_general|patient_facing|clinical_reference** in all 5 runs.
- Sources: **returned different sources in 2 distinct combinations across 5 runs.**
    - run 1: clinical_reference/lisinopril, patient_facing/hypertension, wikipedia_general/cardiovascular_disease
    - run 2: clinical_reference/lisinopril, patient_facing/hypertension, wikipedia_general/cardiovascular_disease
    - run 3: clinical_reference/lisinopril, patient_facing/hypertension, wikipedia_general/cardiovascular_disease
    - run 4: clinical_reference/lisinopril, patient_facing/hypertension, wikipedia_general/cardiovascular_disease
    - run 5: clinical_reference/lisinopril, patient_facing/hypertension, wikipedia_general/cardiovascular_disease

### `q47` — What is the recommended chemotherapy regimen for stage 2 breast cancer?

Expected: **UNANSWERABLE**

- Verdict: **REFUSED (relevance gate)** in all 5 runs.
- Sections: **(none)** in all 5 runs.
- Sources: identical in all 5 runs.

### `q50` — How is insulin glargine titrated in type 1 diabetes?

Expected: **UNANSWERABLE**

- Verdict: **REFUSED (relevance gate)** in all 5 runs.
- Sections: **(none)** in all 5 runs.
- Sources: identical in all 5 runs.

### `m1` — What is exercise good for, how does it help type 2 diabetes, and what does the metformin label say?

Expected: **answerable**

- Verdict: **ANSWERED** in all 5 runs.
- Sections: **wikipedia_general|patient_facing|clinical_reference** in all 5 runs.
- Sources: **returned different sources in 3 distinct combinations across 5 runs.**
    - run 1: clinical_reference/metformin_hydrochloride, patient_facing/type_2_diabetes, wikipedia_general/exercise
    - run 2: clinical_reference/metformin_hydrochloride, patient_facing/type_2_diabetes, wikipedia_general/exercise
    - run 3: clinical_reference/metformin_hydrochloride, patient_facing/type_2_diabetes, wikipedia_general/exercise
    - run 4: clinical_reference/metformin_hydrochloride, patient_facing/type_2_diabetes, wikipedia_general/exercise
    - run 5: clinical_reference/metformin_hydrochloride, patient_facing/type_2_diabetes, wikipedia_general/exercise

### `m2` — How is anxiety treated and what does the sertraline label say about starting and stopping it?

Expected: **answerable**

- Verdict: **ANSWERED** in all 5 runs.
- Sections: **patient_facing|clinical_reference** in all 5 runs.
- Sources: **returned different sources in 2 distinct combinations across 5 runs.**
    - run 1: clinical_reference/sertraline, patient_facing/anxiety_disorders
    - run 2: clinical_reference/sertraline, patient_facing/anxiety_disorders
    - run 3: clinical_reference/sertraline, patient_facing/anxiety_disorders
    - run 4: clinical_reference/sertraline, patient_facing/anxiety_disorders
    - run 5: clinical_reference/sertraline, patient_facing/anxiety_disorders

## Reading this

At temperature 0.1 the model is close to greedy decoding, so stability here is expected and a flip would be a genuine warning sign. Raising temperature would make the verdict and the cited set drift; this is an extraction task, not a creative one, so a low temperature is the right default.

Citation *sets* can differ slightly even when the verdict is stable and the answer is correct: the retrieved chunks are identical every run, but the model chooses how many of them to lean on. A changed verdict is serious; one extra or missing citation on the same documents is not.
