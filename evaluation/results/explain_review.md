# Depth control: hand review of summaries and topical fit

Read by the author of this change (not an independent clinician). Source data: `explain_report.md` (20 expansions in full), a retrieval-only rerun of all 30 expansions, and fresh drafts for the five summaries that did not appear. Retrieval was not tuned.

## Summaries: 20 requested

15 passed, 4 failed, 1 provider unavailable. Each of the 15 was read sentence by sentence beside its passages; where a sentence's best match was weak, the full passage was read.

**No changed or dropped number, unit, drug name, gene symbol or stage was found in any of the 15.** Every sentence is supported by a passage it cites. Meaning problems in summaries that passed the verifier:

| Summary | Problem |
|---|---|
| b-mix-01 Large | "Adults experiencing certain liver or non-hematologic side effects may continue treatment at a reduced daily dose, such as 600 mg to 400 mg or 400 mg to 300 mg [3]." The label ties the reduced-dose restart to raised bilirubin or liver transaminases after dosing has been withheld until they recover; for other severe non-hematologic reactions it says only "resumed as appropriate". The summary widens the condition and omits "withheld until" (**context change on dose numbers**). Its first sentence also folds "all doses" and "doses of 400 mg or 600 mg" together. |
| b-num-02 Large | Reports kappa 0.59, 0.39 and 0.75 without the source's qualifiers ("only fair to good", "poor", "better ... but still not in the excellent range"). The numbers are right; the judgement attached to them is dropped. |
| b-mix-04 Medium | Last sentence says doses up to 25 mg "had no significant effect on certain circulating levels"; the chunk is cut off after "circulating levels of", so "certain" hides a gap. |
| b-mf-03 Medium | Last sentence, "in stage IIIC, cancer has spread [2]", is empty: the chunk ends before the IIIC criteria. Not wrong, not informative. |
| b-mf-03 Large (fresh draft) | "through the mucosa or submucosa or muscle layer" slightly garbles "through the mucosa to the submucosa or to the muscle layer". |
| b-nm-06 Large | Correct sentence by sentence, but it sets plerixafor's indication beside CLL trial records for other drugs. A reader could take that as an answer to "is plerixafor used for CLL". |

Also noted: b-fp-02 (fresh Large draft) writes "bevacizumab is recommended at a dosage of 10 mg/kg", reusing the label's phrase "recommended dosage" in the system's voice (backlog item 6, directive phrasing). The summary answers a false-premise question with other drugs' doses (backlog item 1).

## The 5 summaries that did not appear

Fresh drafts for the same passages (the original drafts were not stored):

| Section | Original | Fresh draft | Was the failure right? |
|---|---|---|---|
| b-fp-02 Medium | failed | model replied with its "does not contain more detail" sentence | **A correct refusal**, reported as "could not be verified". The passages hold no kidney/bladder dose. |
| b-num-02 Medium | failed | same refusal sentence | **A correct refusal.** The passages (patient version) hold no percentage. |
| b-fp-02 Large | failed, 2 calls | draft 1 blocked on entity `stage IV` inside a denial sentence ("does not contain more detail on ... stage IV ..."); draft 2 passed | **A verifier false positive** of the known kind (backlog item 2: denial sentences). |
| b-mf-03 Large | failed on `entity`, 2 calls | passed on the first draft | Not reproduced; probably a verifier finding on a stage or organ token. Cannot be confirmed without the original draft. |
| b-mf-05 Medium | unavailable | passed, accurate | A transient provider error. |

So of the 4 failures, 2 were correct refusals that the UI words as "could not be verified", 1 was a denial-sentence false positive, and 1 is unconfirmed. No failure hid a bad summary.

## Topical fit: 194 passages in 30 expansions

Judged from document titles, section headings and automatic checks for the drug, cancer type and stage named in the question and section; passages quoted above were read in full. Categories: **A** concerns the named drug, cancer, stage or document; **B** same area but a different drug, subtype or document; **C** a different cancer type.

| | Passages | A | B | C |
|---|---:|---:|---:|---:|
| Medium | 53 | 52 | 1 | 0 |
| Large | 141 | 108 | 32 | 1 |
| Total | 194 | 160 (82%) | 33 (17%) | 1 |

Where B and C come from:

- **b-fp-02 Large (8 of 10 B):** the question names selpercatinib; the other passages are bevacizumab, cisplatin, gemcitabine and thiotepa dosing. Bevacizumab and cisplatin were named in the original section; gemcitabine and thiotepa were not.
- **b-ord-02 Large (7 B):** "What is minimal residual disease?" gets colorectal ctDNA articles and an AML trial under a general definition question.
- **b-ord-06 Large (1 C, 3 B):** a gastric cancer staging passage appears under stage II colon cancer; three colorectal articles are not stage II specific.
- **b-num-05 Large (3 B), b-mix-07 Large (3 B):** other products of the same drug family (bevacizumab biosimilars) and other CML drugs (imatinib, dasatinib) under a section about Lytenava and bosutinib.
- **b-mf-07 Large (3 B):** NPM1-focused and general precision-targeting reviews under a FLT3 question.
- **b-mf-05 Large (2 B):** two trials in newly diagnosed myeloma under a relapsed-myeloma section. The scope rule did not withhold them: it reads chunk text, and these chunks name "newly diagnosed" only in the document title.
- **b-num-02 Large (2 B):** a "Prevention" document under a "Screening" section. **b-nm-06 Large (1 B):** a references list.

Scope rule behaviour: it withheld stage 0 and stage IV passages under stage III and stage II colon sections (correct). It also withheld one MRD passage for "describes initial treatment, while this section is about Prior Treatment", where "prior treatment" came from incidental wording in the section text (a likely over-withhold, 3 passages across b-ord-02).

## What this means

Medium is on topic. Large trades precision for breadth: about one passage in six is loosely related, which the Limitations pages now say. The summary checks catch changed values and unsupported claims; they do not catch a widened condition or a dropped qualifier.
