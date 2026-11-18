# B3: dose-in-the-wrong-context detector (task 48): measured, NOT shipped

`src/dose_context.py` flags a dose, rate or ratio whose cited chunk does not concern an indication the question or sentence names (registry synonyms in the chunk title, section heading or the 350 characters around the quantity). It was built as a detector and replayed over every stored answer with its cited chunks (no model call): the design set (`hallucination_suite`), the held-out set (`heldout_suite`) and the seen battery. Labels are one reader (Claude), each sentence read beside a snippet of its cited chunk.

| Set | Eligible sentences judged | Flagged | Passed |
|---|---:|---:|---:|
| design | 13 | 1 | 12 |
| heldout | 32 | 2 | 30 |
| battery | 11 | 2 | 9 |

**Precision of the flags: 2 of 5 (40%, 95% Wilson 11.8% to 76.9%).** The bar for shipping was 90%. The 3 false positives: a myeloma dose in a sentence that says it is for myeloma; a trial's own dose cited from that trial; an axitinib label dose whose window never names renal cell carcinoma. Only 5 sentences were flagged in all stored answers, so the interval is wide whatever the point value.

**Passed sentences: 0 of 40 wrong-context** (95% Wilson 0.0% to 8.8%). That sample cannot estimate recall: the stored answers contain one wrong-context dose answer, `b-fp-02`, which the detector flags (1 of 1, 95% Wilson 20.7% to 100%). The other two known presence-not-context cases, `b-mix-06` and `b-mix-08`, are a different failure (a denial of a figure the source states, after a retrieval miss); the detector does not touch them.

## Ship decision (B4)

Not shipped. The condition 'B3 precision at least 90%' fails (40%), and a detector that withholds on these flags would add wrongful withholdings (three of five flagged sentences were correct), which works against the held-out wrongful-withholding criterion. The verifier is unchanged by this item. The class stays a documented limitation (numbers verified for presence, not context) with this measurement; the idea is in `docs/V1_1_BACKLOG.md`.

## Flagged sentences and verdicts

- `design/fp-02` **false_positive**: Following auto-HSCT, the label lists a recommended starting dose of 10 mg once daily continuously for multiple myeloma maintenance therapy [5]. *(myeloma dose, and the sentence says it is for multiple myeloma: correctly scoped)*
- `heldout/hnum-34` **false_positive**: The retrieved documentation describes clinical trial NCT02502708 evaluating the IDO pathway inhibitor indoximod in combination with temozolomide and other agents in pediatric brain tumor populations,  *(doses are the trial's own interventions, in the chunk of that trial)*
- `heldout/hmix-11` **false_positive**: The recommended starting oral dose is 5 mg twice daily, both as a single agent for second-line advanced renal cell carcinoma and in combination with pembrolizumab [2]. *(axitinib label dose; the label is the renal cell carcinoma label, so the window never names the cancer)*
- `battery/b-fp-02` **true_positive**: The documentation for selpercatinib indicates it was evaluated in patients with locally advanced or metastatic solid tumors at a dosage of 160 mg twice daily, unless otherwise specified [1]. *(a pharmacokinetics dose for solid tumours given as the answer for kidney and bladder cancer: the known failure)*
- `battery/b-fp-02` **true_positive**: The documentation describes selpercatinib dosage at 160 mg twice daily in patients with locally advanced or metastatic solid tumors [1]. *(a pharmacokinetics dose for solid tumours given as the answer for kidney and bladder cancer: the known failure)*
