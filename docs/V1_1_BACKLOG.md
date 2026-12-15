# v1.1 backlog

Everything here was found while signing off v1.0 and **nothing here is applied in v1.0**. Each item says what was seen, the evidence file, the proposed change, and how it should be verified before it ships. Order is by what reaches a reader, not by effort.

The freeze rule carries over: no change to stored source text without a documented decision; no threshold, top-k or reranker tuning without a pre-registered measurement; every correction recorded.

## 1. Verifier context check for doses and figures

**Seen.** `b-fp-02` (selpercatinib for kidney and bladder cancer): the answer reports selpercatinib's `160 mg twice daily` from a pharmacokinetics section as if it answered the question. Every number is in a chunk it cites, so the verifier passes it. Numbers are verified for **presence**, not for **context**. Same family: `b-mix-06` and `b-mix-08` stated that a document does not give a figure it does give, because the passage was not retrieved. 3 of 62 battery answers (4.8%) showed something wrong, all of this kind. A known-failure test (`tests/test_known_failures.py`) keeps `b-fp-02` visible.

**Proposal.** (a) For a dose or rate in a sentence, require that the cited block names the same drug as the sentence and, where the question names a condition, that the block's section or document names that condition or states a general indication. (b) For a *denial* ("the documents do not state X"), search the whole index for X inside the question's subject document(s), not only the retrieved blocks, and fail the denial if found.

**Verify.** Replay over every stored answer (about 400) with hand-labelled true positives as the regression guard, as for the quantity fix: findings added must be hand-read, and 0 of the labelled true positives may be lost. Expect new false positives; report them.

## 2. Verifier: denial and scope handling

**Seen.** The Task 36 denial fix covers the numeric check, the miscited-citation forgiveness and the support check. It does not cover the scope check or the entity check. `DENIAL_RE` needs the negation next to the verb, so "does not **specifically** address stage II" is not a denial, and `b-rec-01` is withheld for a sentence that discloses a gap. `b-mf-06` is withheld because organ names (`lung`, `ovary`) in a list of where colon cancer spreads are read as cancer types. 6 of 10 wrongful withholdings in the battery are still blocked by today's verifier.

**Proposal.** Allow an adverb between the negation and the verb; apply the denial excuse to entity and scope findings in a denial sentence; treat organ-of-spread lists as non-cancer-type.

**Verify.** Same replay, same guard. The scope check also catches real padding (`b-mf-02`, `b-rec-05`), so measure how many of those it keeps.

## 3. Comparison-only dash normalisation in the verifier

**Seen.** The model writes `days 1–3`, `18–75 years`, `ECOG 0–2` with an en dash; the stored sources read `day 1-3`, `18-75`, `0-2` with a hyphen. Checked at character level in `b-mix-03` and `b-ord-08`. Also `2 weeks` against `2 week intervals`.

**Proposal.** In the verifier's matcher only, fold `–`, `—` and `−` (U+2013, U+2014, U+2212) to `-` on **both** sides when comparing a quantity or range. Never alter the stored text, never alter the answer. Pin the opposite cases as tests: `18–75` must not match `18-57`, `1–3` must not match `13`, and a minus sign must not turn `-5` into `5`.

**Verify.** Replay as above; the expected effect is fewer `numeric` findings on correct drafts and no loss of a labelled true positive.

## 4. Cleaner: the superscript spacing defect, with a re-index

**Seen.** DailyMed labels lose the raised digit of `mg/m²`: stored text reads `mg/m 2` (950 occurrences in 92 files) and, where the next word is glued, `mg/m 2orally` (357). The raw SPL XML has whitespace before `<sup>2</sup>`; the cleaner keeps the whitespace and drops the tag. Details and the proposed rule: `evaluation/results/spelling_artifacts.md`.

**Proposal.** In `src/dailymed_cleaner.py`, for a `<sup>` or `<sub>` whose whole text is digits, `+` or `-`: drop the preceding whitespace when it follows a letter or digit, and insert one space after it when its tail starts with a letter. Then re-run the fidelity audit, re-chunk the 92 labels and rebuild the index.

**Not part of this item: mojibake.** The Task 39 audit (`evaluation/results/mojibake_audit.json`) found essentially none. Across 85,328 chunks and 4,231 documents there is no `Â²`, no `â€™` and no other single-byte-decoding damage. The only replacement characters are four U+FFFD in one label (`label_futibatinib_lytgobi_..._0b1332a1`, `total bilirubin >1 to 1.5???? ULN`), and the raw DailyMed XML for that label contains the same four, so the stored text is faithful to a defect in the publisher's file. An earlier note in this project that stored text carried `mg/mÂ²` was wrong: it was an artefact of how a Windows console decoded UTF-8 and has been removed. Leave the futibatinib characters alone (they would be a correction to source text); consider flagging that label.

**Verify.** The fidelity audit (every digit and unit preserved); a before/after count of `mg/m 2` patterns (950 to 0); retrieval regression on the 32 pre-scale questions with the stop threshold unchanged; the verifier replay must not lose a true positive.

## 5. Glossary: 14 terms used in the Reference and undefined

**Seen.** `evaluation/results/glossary_undefined_terms.md` has the full chunk text for each. A glossary entry may state only what a corpus document states.

| Term | Corpus support | Best candidate chunk |
|---|---|---|
| measurable residual disease | defines | `wikipedia_general/minimal_residual_disease::0` |
| CD3 | defines | `clinical_reference/pdq_myeloma_myeloma_treatment::54` |
| CD45 | defines | `research_literature/brain_generation_of_heterotypic_primary_human_spheroids_fr_pmc13256787::14` |
| AUC0 | defines | `clinical_reference/label_afatinib_gilotrif_afatinib_tablet_film_coated_fd638e5e::33` |
| ECOG performance status | partial (grade 1 only) | `research_literature/liver_tislelizumab_induced_psoriasis_in_a_patient_with_hep_pmc13635833::5` |
| CD8 | partial | `research_literature/brain_identifying_a_csmd3_microglial_subpopulation_that_dr_pmc13383698::23` |
| CD34 | partial | `clinical_reference/pdq_childhood_cancers_pediatric_genomics::45` |
| RP2D | expansion only | `clinical_trials/brain_9_ing_41_in_pediatric_patients_with_refractory_maligna_nct04239092::3` |
| CDK4 | expansion only | `clinical_reference/label_abemaciclib_verzenio_abemaciclib_tablet_be4bc0de::22` |
| IDH1 | expansion only | `clinical_reference/label_ivosidenib_tibsovo_ivosidenib_tablet_film_coate_65d254c0::2` |
| IgG1 | expansion only | `clinical_reference/label_glofitamab_columvi_glofitamab_concentrate_colum_3516e753::28` |
| double-blind | none | no defining chunk |
| contraindication | none | no defining chunk |
| p-value | none | no defining chunk |

**Proposal.** Add the four that define; add the three partial ones only with a sentence that says what the source says and no more; leave "expansion only" as the expansion; the three with no defining chunk stay out unless a corpus document is added. Every entry cites its chunk.

## 6. Directive phrasing

**Seen** (`evaluation/results/directive_detector_review.md`). A seven-pattern detector matched 17 sentences in 398 stored answers a reader received. Hand-read beside their sources: **5 strict hits across the 398 answers (in 4 answers); precision of the detector's hits 5/17 = 29.4%, interval 0.133 to 0.531**, all five attributed to a source and none in the model's own voice; 5 a label's own dosing or handling instruction; 7 trial criteria, statistics or definitions. **13 of the 17 hits copy a clause from a cited source.** Restricted to the `should` patterns, strict precision was 50% (0.237 to 0.763). `must` and `need to` were 0 of 7 strict. **Recall is unmeasured.** `bevacizumab is recommended at a dosage of ...` matches no pattern.

**Accepted rule for v1.0.** A directive in the model's own voice is a failure. An instruction attributed to a source is reporting. The system prompt is stricter than that rule (it bans both); code enforces neither; the gap is pinned by `test_no_directive_grammar_in_answer_prose_rec_01`.

**Proposal.** (a) Hand-read all 398 answers for directive phrasings the seven patterns miss and report recall. (b) Measure, offline, whether a second draft changes the wording when 13 of 17 hits are copies of a source sentence; if it usually does not, a regenerate trigger spends a call for nothing. (c) Only then, a detector restricted to the `should` patterns that may trigger regenerate-once and nothing else: never withhold, never edit.

## 7. The relevance gate is inert at this scale

**Seen.** On the Claude-authored calibration set (`gate_calibration_set.json`, 30 absent and 40 answerable; no earlier question or document), the gate refused 6 of 30 absent questions and **0 of 20** false-premise and near-miss ones; the score distributions of absent and answerable questions overlap (highest absent 10.56, lowest answerable 2.7; with the earlier 241 answerable questions the lowest is -1.577). No single floor separates them. The floor stayed at -3.0.

**Proposal.** Do not tune the floor. If the gate is to do real work on drug-and-cancer pairings, that is a new check (does any chunk pair the named drug with the named condition?) and is a feature, which needs its own pre-registered measurement on an author-written set. Replace the Claude-authored calibration set with one the author writes, and drop `g-abs-spec-03`, whose subject the corpus does hold (rituximab labels carry a rheumatoid-arthritis regimen).

## 8. Retrieval misses, the withheld rate, model over-refusal

- **Retrieval misses.** About 8 of 62 battery answers were shown, wrong in nothing, and missing the mined target because the sentence holding it was not retrieved; 2 more were declined by the model for the same reason. Retrieval is frozen; a v1.1 investigation belongs in a separate, pre-registered measurement.
- **Withheld rate.** 13 of 62 battery questions (21.0%) were withheld by the verifier; 10 of those 13 were wrongful (76.9%, interval 0.497 to 0.918), 2 defensible, 1 correct. 4 of the 10 are fixed by the post-battery verifier changes.
- **Over-refusal.** The model declined 3 of 40 answerable calibration questions (7.5%), and the verifier withheld 3 more. Refusals are the model's, a tendency and not a guarantee.

## 8b. Dose in the wrong context (measured in task 48, not shipped)

**Seen** (`evaluation/results/dose_context_report.md`). A detector (`src/dose_context.py`) flags a dose whose cited chunk does not concern the indication the question names. Replayed over every stored answer it flagged 5 sentences: 2 true positives (both `b-fp-02`), 3 false positives, precision 2 of 5 (40%, 95% Wilson 11.8% to 76.9%) against the 90% bar. 0 of 40 passed sentences read as wrong-context. Not wired into the verifier.

**Proposal.** Resolve the indication from document metadata (the label's own indications section and the manifest cancer type) rather than from the 350-character window around the number, and require the question to name a drug-and-condition pairing; then re-measure on a set that contains enough wrong-context doses (the stored answers hold one) before wiring it in.

## 9. Not attempted

- A clinician review of any answer.
- A different generation model, or any measurement of how much of the above is Gemini-specific.
- Re-asking the questions the post-battery verifier fixes through the full battery (two were re-asked; the battery score of 36/62 is the release candidate's).

## 10. A contradiction check: verified does not mean the meaning was kept

**Seen** (`evaluation/results/VERIFIER_COVERAGE.md`). The verifier compares names, numbers, entities, quotes and citation numbers, not meaning. A word-cue scan of 3,593 distinct cited sentences flagged 272; **3 were reversals on reading** (1.1%, interval 0.4 to 3.2): one by the local model (`b-mf-06`, a KRAS statement) and two by Gemini, both shown to the reader. Recall is unmeasured.

**Proposal.** An NLI model (premise: the cited sentence or block; hypothesis: the answer sentence) that may trigger regenerate-once on `contradiction`, measured offline first; never edit, and withhold only once its precision is known.

**Data needed to evaluate it.** (a) Positives: a few hundred answer and source pairs with a reversed or re-scoped meaning. Three real ones exist, so most must be hand-written by editing real source sentences (negation, before/after, primary/secondary, swapped population), each checked by a second reader. (b) Negatives: faithful paraphrases from stored answers, including the 269 flags read as not reversals, which are hard negatives. (c) A split by source document, thresholds chosen on one half only. (d) A clinician's labels on a sample: one non-clinician reader is the weak point of every label here. (e) Latency on CPU per answer, about one pair per cited sentence.
