# Depth review: Medium and Large expansions across the corpus

Produced by `scripts/depth_review.py`. **119 sections**: 60 from stored battery answers and 59 NEW sections **selected by me** (documents no stored answer cites, turned into a plain question from their title, answered by the real pipeline). Both depths for every section. The topical-fit hand-read (40 passages) is a **spot-check**, not a complete audit.

## STOP conditions

- A number, unit, drug, gene symbol or stage that differs between a shown passage and its chunk text: **0**.
- A shown passage with no content words: **0**.


## Medium

- Expansions: 119. Passages shown: 340 (mean 2.9 per section); whole sections shown: 0.
- Passages dropped by the quality filter, by reason: below_gate 2, duplicate_of_answer 97, duplicate_of_shown 69, header_only 89, near_duplicate 179.
- Withheld for naming a different value of a named factor: 97.
- **Sections with zero content passages: 3/119 (2.5%)** [0.009, 0.072] (the message "The documentation does not contain more detail on this topic" is shown).
- Topical fit by metadata (drug named in the passage, cancer type of its document): **317/340 (93.2%)**.
- Shown passages whose stored title looks incomplete (marked): 19.
- Source labels shown: ClinicalTrials.gov record 55, Europe PMC article 40, FDA drug label 86, MedlinePlus 13, NCI PDQ 132, NCI non-PDQ page 1, Wikipedia 13.
- Preservation: 0 differences across 340 shown passages.
- **Summaries** (10 requested): verified on first draft 2, regenerated 0, could not be verified 1, model unavailable 7. Extra model calls: 12 (1.20 per summary; 22 provider retries after a 503 are not counted as outcomes).
- Sentence support, FIRST drafts (before any regeneration): **25/32 (78.1%)**; sentences of the summaries actually shown: 8/8 (100.0%).

## Large

- Expansions: 119. Passages shown: 609 (mean 5.1 per section); whole sections shown: 117.
- Passages dropped by the quality filter, by reason: below_gate 25, duplicate_of_answer 120, duplicate_of_shown 138, header_only 192, near_duplicate 298.
- Withheld for naming a different value of a named factor: 147.
- **Sections with zero content passages: 0/119 (0.0%)** [0.000, 0.031] (the message "The documentation does not contain more detail on this topic" is shown).
- Topical fit by metadata (drug named in the passage, cancer type of its document): **562/609 (92.3%)**.
- Shown passages whose stored title looks incomplete (marked): 30.
- Source labels shown: ClinicalTrials.gov record 90, Europe PMC article 65, FDA drug label 150, MedlinePlus 9, NCI PDQ 286, Wikipedia 9.
- Preservation: 0 differences across 609 shown passages.

## Topical fit: the hand-read (SPOT-CHECK of 40 shown passages)

Judged by Claude, 2026-11-16 (one reader; a spot-check of 40 shown passages). Each passage was read beside the section it expands: does it concern the named cancer type, drug, stage or biomarker? **31 fit, 9 loosely related, 0 off-topic** of 40. 'Loosely related' means the right disease or drug in a neighbouring role (a childhood page under an adult section, survivorship under relapse, a tablet label under an injection):

- #1 (large): MRD in myeloma, under an MRD-in-AML trial section
- #5 (medium): elotuzumab pregnancy text, under a myeloma trial section naming the same drug
- #6 (medium): childhood soft tissue sarcoma page, under an adult soft tissue sarcoma section
- #19 (large): melanoma of unknown primary, under a stage IV melanoma survival section
- #26 (medium): childhood nasopharyngeal cancer, under an adult nasopharyngeal trial section
- #34 (large): childhood AML survivorship, under a relapsed childhood AML section
- #35 (large): lymphedema diagnostic testing, under a manual lymph drainage trial section
- #37 (large): overtreatment of cT1-2N0 colorectal cancer, under a stage II high-risk section
- #39 (medium): ovarian cell classification, under an early/advanced grouping section

An earlier draw of 40 (before the cancer-type rule below) found 2 off-topic passages, a chronic myeloid leukemia page under a retinoblastoma section and a colorectal liver-metastasis trial under a breast cancer one. The scope rule skipped cancer type; it now withholds a passage whose document's recorded cancer type is specific and differs from the section's, and lists it. That rule withheld 106 passages in this run.


## Summary toggle decision

First-draft sentence support over all 10 stored summaries: 25/32 (78.1%). The rule is: under 95% turns the toggle off by default. **Below 95%: the toggle stays OFF by default.** (It is opt-in in the interface either way; a summary is shown only when the verifier AND the support check pass, so what is shown is supported by construction.)

**This measurement is INCOMPLETE.** The target was 15 Medium and 15 Large summaries (30). The model provider answered 503 "high demand" for most of the run, so only 10 completed (10 Medium, 0 Large); 7 of those ended as "model unavailable" after three retries, which says nothing about the summaries. The first-draft support rate rests on 32 sentences from 3 summaries that were actually written, and the Large rate is not measured at all. The decision above (toggle off by default) is the safe reading of thin evidence, not a finding about Large. To finish: rerun `python scripts/depth_review.py --summaries` when the provider is healthy (it resumes) and then `--report`.

## 10 Medium expansions in full, beside their chunks

### v12_rerun_outputs/b-num-01 · medium · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Carmustine Kit?

Query built from evidence: `Carmustine (Carmustine) Kit. carmustine. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation states that the Carmustine Kit is supplied as 100 mg of carmustine as a lyophilized powder in a single-dose vial for reconstitution, along with a vial containing 3 mL sterile diluent. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[M1] FDA drug label · Carmustine (Carmustine) Kit — Overdosage** · fit: yes · Matches carmustine; section: Overdosage

> The main result of overdose is myeloablation. No proven antidotes have been established for Carmustine for Injection overdosage.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::21`

**[M2] FDA drug label · Carmustine (Carmustine) Kit — Contraindications** · fit: yes · Matches carmustine; section: Contraindications

> Carmustine for Injection is contraindicated in patients with previous hypersensitivity to Carmustine for Injection or its components.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::8`

- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_11c3fad8::7` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_7653a069::6` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::5` (near_duplicate): near-identical text to a passage kept above it

### v12_rerun_outputs/b-num-04 · medium · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Erlotinib Tablet, Film Coated?

Query built from evidence: `Erlotinib Hydrochloride Tablet, Film Coated. Erlotinib (Erlotinib) Tablet, Film Coated. erlotinib. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation lists erlotinib film-coated tablets in three available strengths: 25 mg, 100 mg, and 150 mg. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[M1] FDA drug label · Erlotinib Tablet, Film Coated — Description** · fit: yes · Matches erlotinib; section: Description

> Erlotinib, a kinase inhibitor, is a quinazolinamine with the chemical name N-(3-ethynylphenyl)-6,7-bis(2-methoxyethoxy)-4-quinazolinamine. Erlotinib tablets contain erlotinib as the hydrochloride salt that has the following structural formula:
> Erlotinib hydrochloride has the molecular formula C22H23N3O4.HCl and a molecular weight of 429.90. The molecule has a pKa of 5.42 at 25°C. Erlotinib hydrochloride is sparingly soluble in water and methanol.
> Aqueous solubility of erlotinib hydrochloride is dependent on pH with increased solubility at a pH of less than 5 due to protonation of the secondary amine. Over the pH range of 1.4 to 9.6, maximal solubility of approximately 0.6 mg/mL occurs at a pH of approximately 2.
> Erlotinib tablets for oral administration are available in three dosage strengths containing erlotinib hydrochloride (27.3 mg, 109.3 mg and 163.9 mg) equivalent to 25 mg, 100 mg and 150 mg erlotinib and the following inactive ingredients: colloidal silicon dioxide, hydroxypropyl cellulose, hypromellose, lactose monohydrate, magnesium stearate, microcrystalline cellulose, silicified microcrystalline cellulose, sodium lauryl sulfate, sodium starch glycolate, and titanium dioxide.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e::34`

**[M2] FDA drug label · Erlotinib Hydrochloride Tablet, Film Coated — Overdosage** · fit: yes · Matches erlotinib; section: Overdosage

> Withhold erlotinib in patients with an overdose or suspected overdose and institute symptomatic treatment.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::36`

- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::4` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::36` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::24` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e::3` (duplicate_of_answer): 77% word overlap with a passage the answer already cites (clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::4)
- dropped `clinical_reference/label_erlotinib_erlotinib_tablet_c35e019d::3` (duplicate_of_answer): 82% word overlap with a passage the answer already cites (clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::4)

### final_battery_outputs/b-num-02 · medium · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version?

Query built from evidence: `Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version. Overview > Benefits. Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers are referred to as head and neck squamous cell cancers. - Oral cavity squamous cell cancers commonly arise from mucosal surfaces lining the oral cavity, while pharyngeal cancers are categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers based on anatomical landmarks. - The summary states there is inadequate evidence to establish whether screening results in a decrease in mortality from oral cavity and nasopharyngeal cancers, with no evidence of benefit

**[M1] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — Oral Cavity and Nasopharyngeal Cancers Screening > Tests are used to screen for different types of cancer when a person does not have symptoms.** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Oral Cavity and Nasopharyngeal Cancers Screening > Tests are used to screen for different types of cancer when a person does not have symptoms.

> Scientists study screening tests to find those with the fewest harms and most benefits. Cancer screening trials also are meant to show whether early detection (finding cancer before it causes symptoms) helps a person live longer or decreases a person's chance of dying from the disease. For some types of cancer, the chance of recovery is better if the disease is found and treated at an early stage.

Chunk(s): `patient_facing/pdq_head_and_neck_oral_screening::5`

**[M2] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — Risks of Oral Cavity and Nasopharyngeal Cancers Screening > The risks of screening for oral cavity and nasopharyngeal cancers include:** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Risks of Oral Cavity and Nasopharyngeal Cancers Screening > The risks of screening for oral cavity and nasopharyngeal cancers include:

> **Finding these cancers may not improve health or help a person live longer.**
> 
> Some cancers never cause symptoms or become life-threatening, but if found by a screening test, the cancer may be treated. Finding these cancers is called overdiagnosis. It is not known if treatment of oral cavity cancer or nasopharyngeal cancer would help you live longer than if no treatment were given, and treatments for cancer, such as surgery and radiation therapy, may have serious side effects.
> 
> **False-negative test results can occur.**
> 
> Screening test results may appear to be normal even though oral cavity cancer or nasopharyngeal cancer is present. A person who receives a false-negative test result (one that shows there is no cancer when there really is) may delay seeking medical care even if there are symptoms.
> 
> **False-positive test results can occur.**
> 
> Screening test results may appear to be abnormal even though no cancer is present. A false-positive test result (one that shows there is cancer when there really isn't) can cause anxiety and is usually followed by more tests and procedures (such as biopsy), which also have risks.

Chunk(s): `patient_facing/pdq_head_and_neck_oral_screening::12`

**[M3] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers

> The routine examination of asymptomatic and symptomatic patients can lead to detection of earlier-stage cancers and premalignant lesions. There is no definitive evidence, however, to show that this screening can reduce oral cancer mortality, and there are no randomized controlled trials (RCTs) in any Western or other low-risk populations.

Chunk(s): `clinical_reference/pdq_head_and_neck_oral_screening::13`


### v12_heldout_outputs/h-rec-08 · medium · “Registered Clinical Trials” (stored)

Question: Which clinical trial should I join for my glioblastoma?

Query built from evidence: `A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003). Efficacy of Distant Healing in Glioblastoma Treatment (NCT00029783). bevacizumab. relapsed refractory recurrent`

Original section (Small, unchanged):

> ## Registered Clinical Trials - NCT03149003 is a completed, Phase 3 interventional study sponsored by Sumitomo Pharma America, Inc., investigating a DSP-7888 dosing emulsion in combination with bevacizumab in patients with recurrent or progressive glioblastoma following initial therapy. - NCT00029783 is a completed, Phase 2 interventional study sponsored by the National Center for Complementary and Integrative Health (NCCIH) that investigated the efficacy of distant healing in glioblastoma treatment. These are clinical trial registry records describing what each study was registered to do, not

**[M1] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Study Summary** · fit: yes · Matches bevacizumab; section: Study Summary

> This is an event driven, adaptive design, a randomized, active-controlled, multicenter, open-label, parallel groups, Phase 3 study of DSP-7888 Dosing Emulsion plus Bevacizumab versus Bevacizumab alone in patients with recurrent or progressive glioblastoma multiforme (GBM) following treatment with first line therapy consisting of surgery and radiation with or without chemotherapy.

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::3`

**[M2] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Interventions** · fit: yes · Matches bevacizumab; section: Interventions

> The record lists these interventions:
> 
> - Drug: DSP-7888 Dosing Emulsion - DSP-7888 Dosing Emulsion will be administered i.d. every 7 ± 1 day for Doses 1 to 5, every 14 ± 3 days for Doses 6 to 15, and every 28 ± 7 days for Doses 16 and above.
> - Drug: Bevacizumab - Bevacizumab will be administered intravenously every 14 ± 3 days at 10 mg/kg.
> 
> Study arms:
> 
> - Arm 1: DSP-7888 Dosing Emulsion plus Bevacizumab (Experimental)
> - Arm 2: Bevacizumab (Active comparator)

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::4`

**[M3] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Study Status and Design** · fit: yes · Matches bevacizumab; section: Study Status and Design

> Overall status: Completed. Study type: Interventional. Phase: Phase3. Primary purpose: Treatment. Allocation: Randomized. Masking: None. Enrollment: 221 (Actual). Start date: 2017-12-08. Completion date: 2021-08-30.

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::1`

- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::10` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::15` (duplicate_of_shown): 68% word overlap with clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::3, which is shown
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::11` (duplicate_of_shown): 75% word overlap with clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::3, which is shown
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::6` (header_only): 2 content words once source and provenance lines are removed (minimum 12)

### v12_heldout_outputs/h-mix-04 · medium · “Registered Clinical Trials” (stored)

Question: For MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JA, the documents state 125 mg. They also state 187 mg - is that right?

Query built from evidence: `MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437). glofitamab. non-Hodgkin lymphoma. relapsed refractory recurrent. Interventions. Eligibility Criteria. Study Summary`

Original section (Small, unchanged):

> ## Registered Clinical Trials - The clinical trial record for JASPIS-01 (NCT06534437) lists interventions including MEN1703 (Dapolsertib hydrochloride) and glofitamab. - Regarding the dose, the record lists MEN1703 given orally at 150 mg daily for 7 days or 125 mg daily for 14 days. The retrieved documentation does not contain information mentioning a 187 mg dose. - The trial record lists eligibility criteria such as age 18 years or older, documented histological confirmation of aggressive B-cell non-Hodgkin lymphoma, and having received at least 2 prior lines of systemic treatment. - The stud

**[M1] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Study Status and Design** · fit: NO · Matches non-Hodgkin lymphoma; section: Study Status and Design

> Overall status: Recruiting. Study type: Interventional. Phase: Phase2. Primary purpose: Treatment. Allocation: Randomized. Masking: None. Enrollment: 178 (Estimated). Start date: 2024-12-05. Completion date: 2026-12.

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::1`

**[M2] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Conditions** · fit: NO · Matches non-Hodgkin lymphoma; section: Conditions

> The record lists these conditions: Non-Hodgkin Lymphoma, B-cell. Registry keywords: Relapsed; Refractory; Aggressive.

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::2`

**[M3] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Eligibility Criteria** · fit: yes · Matches glofitamab, non-Hodgkin lymphoma; section: Eligibility Criteria

> 1. Primary central nervous system (CNS) lymphoma or CNS involvement by lymphoma at screening. 2. Received anti-cancer treatments, including cytotoxic chemotherapy, radiotherapy, hormonal therapy, biologic, immunotherapy, or investigational drugs within 14 days or 5 half-lives (whichever is shorter) before the first dose of study drug. Prior treatment with CAR-T cell or an anti-CD3xCD20 bispecific antibody therapy (permitted for Group 2 only), requires a wash out period of ≥4 weeks. 3. Concurrent participation in another therapeutic clinical study. 4. Ongoing clinically significant toxicity (for example, alopecia is not clinically significant) from any prior anti-cancer therapy that has not resolved to Grade 1 or less prior to the first dose of study drug. 5. Prior treatment with a PIM inhibitor. 6. Group 1 only: Any prior therapy with a bispecific antibody targeting CD3 and CD20. 7. Known risk of allergy to the study drugs, MEN1703 (group 1 and 2) or glofitamab (group 1) or their excipients

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::11`

- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::10` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::6` (duplicate_of_answer): 100% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::5)
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::4` (duplicate_of_answer): 67% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::3)
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::7` (duplicate_of_answer): 71% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::5)

### final_battery_outputs/b-mf-03 · medium · “What the Documentation Says About Stage III” (stored)

Question: What is described for stage III colon cancer in a previously untreated patient?

Query built from evidence: `Colon Cancer Treatment (PDQ®) - Patient Version. Combination Chemotherapy After Surgery in Treating Patients With High-Risk Stage II or Stage III Colorectal Cancer (NCT00749450). colon cancer. stage II. stage III. stage IIIA. previously treated with surgery. Stages of Colon Cancer > The following st`

Original section (Small, unchanged):

> ## What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into stages IIIA, IIIB, and IIIC. - In stage IIIA, the documentation states that cancer has spread through the mucosa of the colon wall to the submucosa or to the muscle layer, and has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or it has spread through the mucosa to the submucosa, and has spread to four to six nearby lymph nodes. - ClinicalTrials.gov registry records list stage III colon cancer and

**[M1] NCI PDQ · Colon Cancer Treatment (PDQ®) - Health Professional Version — Treatment Option Overview for Colon Cancer** · fit: yes · Matches colon cancer, stage II, stage III; section: Treatment Option Overview for Colon Cancer

> **Table 6. Treatment Options for Colon Cancer**
> | Stage (TNM Staging Criteria) | Treatment Options |
> | --- | --- |
> | Stage 0 Colon Cancer | Surgery |
> | Stage I Colon Cancer | Surgery |
> | Stage II Colon Cancer | Surgery |
> | Stage II Colon Cancer | Adjuvant chemotherapy (under clinical evaluation) |
> | Stage III Colon Cancer | Surgery |
> | Stage III Colon Cancer | Clinical trials |
> | Liver Metastasis | Surgery |
> | Liver Metastasis | Neoadjuvant chemotherapy |
> | Liver Metastasis | Local ablation |
> | Liver Metastasis | Adjuvant chemotherapy |
> | Liver Metastasis | Intra-arterial chemotherapy |
> | Liver Metastasis | Clinical trials |
> | Stage IV and Recurrent Colon Cancer | Surgery |
> | Stage IV and Recurrent Colon Cancer | Systemic therapy |
> | Stage IV and Recurrent Colon Cancer | Immunotherapy |
> | Stage IV and Recurrent Colon Cancer | Clinical trials |

Chunk(s): `clinical_reference/colon_cancer::23`

- dropped `clinical_reference/colon_cancer::43` (near_duplicate): near-identical text to a passage kept above it
- dropped `patient_facing/colon_cancer::22` (near_duplicate): near-identical text to a passage kept above it
- dropped `patient_facing/colon_cancer::21` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/colon_cancer::32` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_colorectal_colon_treatment::31` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/colon_cancer::31` (near_duplicate): near-identical text to a passage kept above it
- withheld `patient_facing/pdq_colorectal_colon_treatment::21`: describes stage I/II, while this section is about Stage III
- withheld `clinical_reference/pdq_colorectal_colon_treatment::43`: describes stage II, while this section is about Stage III

### v12_heldout_outputs/h-mf-07 · medium · “What the Documentation Says About Prior Surgery” (stored)

Question: What do the documents describe for stage II colon cancer with high-risk features after surgery?

Query built from evidence: `Less Is More: Risk Factors and Survival Outcomes of Overtreatment for Early-Stage Colorectal Cancer. Colon Cancer Treatment (PDQ®) - Health Professional Version. colon cancer. stage II. previously treated with surgery. Discussion. Treatment of Stage II Colon Cancer > Treatment Options for Stage II C`

Original section (Small, unchanged):

> ## What the Documentation Says About Prior Surgery - An open-access study discusses that colon and rectal cancers are typically managed with different therapeutic protocols, noting that colon cancer is treated with surgery followed by observation or adjuvant chemotherapy based on pathologic staging and high-risk features, whereas rectal cancer often involves a multimodal approach including neoadjuvant chemoradiation followed by surgery and sometimes adjuvant chemotherapy. - The study reports that the addition of adjuvant therapy in early-stage rectal cancer may be less impactful on overall sur

**[M1] NCI PDQ · Colon Cancer Treatment (PDQ®) - Patient Version — General Information About Colon Cancer > Certain factors affect prognosis (chance of recovery) and treatment options.** · fit: yes · Matches colon cancer; section: General Information About Colon Cancer > Certain factors affect prognosis (chance of recovery) and treatment options.

> The prognosis and treatment options depend on:
> 
> - the stage of the cancer (whether it affects the inner lining of the colon only, or has spread to lymph nodes, nearby organs, or other places in the body)
> - the level of CEA in the blood
> - whether the cancer is related to certain genetic changes in stool cells
> - whether the tumor has spread into or through the colon wall
> - whether the colon is blocked or has a hole in it
> - whether all of the tumor can be removed by surgery
> - the patient's general health
> - whether the cancer has just been diagnosed or has recurred (come back)

Chunk(s): `patient_facing/pdq_colorectal_colon_treatment::6`

**[M2] Europe PMC article · Less Is More: Risk Factors and Survival Outcomes of Overtreatment for Early-Stage Colorectal Cancer — Synopsis** · fit: yes · Matches colon cancer; section: Synopsis

> This National Cancer Database study found that 0.6% and 2.0% of cT1-2N0M0 colon and rectal cancer cases, respectively, receive adjuvant therapy after surgery, constituting overtreatment. Colon cancer overtreatment was associated with younger age, Black race, and pathologic stage T2 (vs pT1), while rectal cancer overtreatment was associated with pT2, poor/undifferentiated grade, and high-risk histology. Overtreatment was associated with worse overall survival for colon but not rectal cancer.

Chunk(s): `research_literature/colorectal_less_is_more_risk_factors_and_survival_outcomes_of_o_pmc12455544::18`

**[M3] NCI PDQ · Colon Cancer Treatment (PDQ®) - Health Professional Version — General Information About Colon Cancer > Incidence and Mortality** · fit: yes · Matches colon cancer; section: General Information About Colon Cancer > Incidence and Mortality

> Worldwide, colorectal cancer is the third most common form of cancer. In 2022, there were an estimated 1.93 million new cases of colorectal cancer and 903,859 deaths.
> 
> Estimated new cases and deaths from colon and rectal cancer in the United States in 2025:
> 
> - New cases of colon cancer: 107,320.
> - New cases of rectal cancer: 46,950.
> - Deaths: 52,900 (colon and rectal cancers combined).
> 
> Gastrointestinal stromal tumors can occur in the colon. For more information, see Gastrointestinal Stromal Tumors Treatment.

Chunk(s): `clinical_reference/colon_cancer::2`

- dropped `clinical_reference/pdq_colorectal_colon_treatment::41` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_colorectal_colon_treatment::42` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_colorectal_colon_treatment::2` (near_duplicate): near-identical text to a passage kept above it
- dropped `patient_facing/colon_cancer::6` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_colorectal_colon_treatment::43` (below_gate): relevance score -3.58 is below the gate (-3.0)
- withheld `research_literature/colorectal_less_is_more_risk_factors_and_survival_outcomes_of_o_pmc12455544::14`: describes stage I, while this section is about Stage II
- withheld `research_literature/colorectal_less_is_more_risk_factors_and_survival_outcomes_of_o_pmc12455544::11`: describes stage I, while this section is about Stage II

### v12_heldout_outputs/h-rec-05 · medium · “What the Research Literature Reports” (stored)

Question: What is my chance of survival with stage IV melanoma?

Query built from evidence: `Pregnancy Associated Melanoma: Diagnostic and Therapeutic Challenges. Association of BRAF Mutation Status with Histopathological Characteristics and Survival Outcomes in Stage II–III Malignant Melanoma. Clinicopathological characteristics and prognosis of melanoma: A retrospective cohort study in Xi`

Original section (Small, unchanged):

> ## What the Research Literature Reports One study reports that the SEER Program lists an approximate 39.4% five-year survival rate for metastatic cutaneous melanoma diagnosed between 2016 and 2018. Another study citing SEER data reports a 5-year relative survival of around 35% for distant metastases. For patients with metastatic melanoma treated with immune checkpoint inhibitors between 2007 and 2018, a study reports five-year survival rates of 46% for cutaneous melanoma, 34% for acral melanoma, 21% for uveal melanoma, and 22% for mucosal melanoma. Additionally, multivariate analysis in a retr

**[M1] Europe PMC article · Association of BRAF Mutation Status with Histopathological Characteristics and Survival Outcomes in Stage II–III Malignant Melanoma — Discussion** · fit: yes · Matches melanoma, stage II, BRAF mutation; section: Discussion

> Moreover, Moreau et al. in a study on 105 stage III cutaneous melanoma, observed that BRAF-mutant patients had a higher risk of death and a shorter distant metastasis-free survival, as well as a higher rate of positive lymph nodes, concluding that BRAF status represents a poor prognostic factor. In addition, Picard et al. studied the prognostic value of BRAF mutation in patients with positive sentinel lymph nodes and observed that even if there was no difference in OS, it is an indicator of poor prognosis for this type of patient. However, controversy exists, as numerous studies validated BRAF mutation as a positive prognosis factor. Therefore, in a study including 93 patients with stage I-III melanoma, the authors concluded that BRAF mutation is associated with a lower risk of developing relapse and distant metastasis, having no prognostic value on overall survival. Moreover, the same conclusion was validated in an analysis of 437 patients with primary melanoma, as no survival differences were found for BRAF-mutant patients. Also, a German study analyzed BRAF and NRAS mutations in melanoma patients. It concluded that NRAS mutant tumors tend to behave more aggressively, whereas BRAF mutant tumors correlate with improved OS.

Chunk(s): `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::21`

**[M2] Europe PMC article · Association of BRAF Mutation Status with Histopathological Characteristics and Survival Outcomes in Stage II–III Malignant Melanoma — Discussion** · fit: yes · Matches melanoma, stage II, BRAF mutation; section: Discussion

> Ellerhurst et al. in a study on 238 primary melanomas, observed that patients with BRAF-mutated tumors presented with a higher tumor stage, even though OS did not differ, concluding that BRAF-mutated melanomas exhibit distinct clinical phenotypes and are associated with a more aggressive behavior. Our findings exhibit a similar pattern regarding the BRAF mutation not influencing the OS and PFS for our cohort of patients.

Chunk(s): `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::20`

**[M3] Europe PMC article · Association of BRAF Mutation Status with Histopathological Characteristics and Survival Outcomes in Stage II–III Malignant Melanoma — Discussion** · fit: yes · Matches melanoma, stage II, BRAF mutation; section: Discussion

> **3.2. Comparison with Existing Literature.** The BRAF oncogene represents a serine-threonine kinase down the MAPK pathway, being the most common genetic alteration in melanoma and occurring in 40–60% of patients. In our study, BRAF mutations were identified in 56.48% of cases, which is in the 40–60% reported range. Also, the most frequent BRAF V600 mutation is V600E, which concurs with our findings, as it was identified in 46.3% of cases. Moreover, it is considered that BRAF-mutated melanomas exhibit different clinical features and correlate with a worse prognosis, with a superficial spreading or nodular melanoma histological subtype while occurring in skin sites that are intermittently exposed to UV radiation.
> 
> In our study, the most common histological subtype that presented BRAF mutation was superficial spreading melanoma, and the median age of BRAF-mutant patients was 56.73 years old.

Chunk(s): `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::18`

- dropped `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::3` (duplicate_of_answer): 100% word overlap with a passage the answer already cites (research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::2)
- dropped `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::19` (duplicate_of_shown): 100% word overlap with research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::20, which is shown
- withheld `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::16`: describes stage II/III, while this section is about Stage IV
- withheld `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::6`: describes stage II/III, while this section is about Stage IV
- withheld `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::17`: describes stage II/III, while this section is about Stage IV
- withheld `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::12`: describes stage II/III, while this section is about Stage IV
- withheld `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::7`: describes stage II/III, while this section is about Stage IV

### final_battery_outputs/b-num-01 · medium · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Carmustine Kit?

Query built from evidence: `Carmustine (Carmustine) Kit. carmustine. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation states a strength of 100 mg of carmustine as a lyophilized powder in a single-dose vial for reconstitution, accompanied by a vial containing 3 mL of sterile diluent (Dehydrated Alcohol Injection, USP). This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[M1] FDA drug label · Carmustine (Carmustine) Kit — Overdosage** · fit: yes · Matches carmustine; section: Overdosage

> The main result of overdose is myeloablation. No proven antidotes have been established for Carmustine for Injection overdosage.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::21`

**[M2] FDA drug label · Carmustine (Carmustine) Kit — Contraindications** · fit: yes · Matches carmustine; section: Contraindications

> Carmustine for Injection is contraindicated in patients with previous hypersensitivity to Carmustine for Injection or its components.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::8`

- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_11c3fad8::7` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_7653a069::6` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::5` (near_duplicate): near-identical text to a passage kept above it

### v12_heldout_outputs/h-num-06 · medium · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Romidepsin Kit?

Query built from evidence: `Romidepsin ( Romidepsin ) Kit. Istodax (Romidepsin) Kit. romidepsin. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation indicates a dosage form of 10 mg of romidepsin as a lyophilized powder or cake in a single-dose vial intended for reconstitution and further dilution. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[M1] FDA drug label · Istodax (Romidepsin) Kit — Clinical Pharmacology > Mechanism of Action** · fit: yes · Matches romidepsin; section: Clinical Pharmacology > Mechanism of Action

> Romidepsin is a histone deacetylase (HDAC) inhibitor. HDACs catalyze the removal of acetyl groups from acetylated lysine residues in histones, resulting in the modulation of gene expression. HDACs also deacetylate non-histone proteins, such as transcription factors. In vitro, romidepsin causes the accumulation of acetylated histones, and induces cell cycle arrest and apoptosis of some cancer cell lines with IC50 values in the nanomolar range. The mechanism of the antineoplastic effect of romidepsin observed in nonclinical and clinical studies has not been fully characterized.

Chunk(s): `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::26`

**[M2] FDA drug label · Istodax (Romidepsin) Kit — Dosage and Administration** · fit: yes · Matches romidepsin; section: Dosage and Administration

> **2.4 Instructions for Preparation and Intravenous Administration.** ISTODAX is a hazardous drug. Use appropriate handling procedures.1

Chunk(s): `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::5`

**[M3] FDA drug label · Istodax (Romidepsin) Kit — Dosage and Administration** · fit: yes · Matches romidepsin; section: Dosage and Administration

> **2.1 Dosage Information.** The recommended dosage of romidepsin is 14 mg/m2 administered intravenously over a 4-hour period on days 1, 8, and 15 of a 28-day cycle. Cycles should be repeated every 28 days provided that the patient continues to benefit from and tolerates the drug.

Chunk(s): `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::2`

- dropped `clinical_reference/label_romidepsin_romidepsin_kit_73a2028d::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::25` (duplicate_of_answer): 85% word overlap with a passage the answer already cites (clinical_reference/label_romidepsin_romidepsin_romidepsin_kit_7e306d8e::8)
- dropped `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::9` (header_only): 1 content words once source and provenance lines are removed (minimum 12)
- dropped `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::4` (duplicate_of_shown): 100% word overlap with clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::5, which is shown
- dropped `clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::32` (duplicate_of_shown): 72% word overlap with clinical_reference/label_romidepsin_istodax_romidepsin_kit_03b39d40::31, which is shown


## 10 Large expansions in full, beside their chunks

### v12_rerun_outputs/b-num-01 · large · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Carmustine Kit?

Query built from evidence: `Carmustine (Carmustine) Kit. carmustine. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation states that the Carmustine Kit is supplied as 100 mg of carmustine as a lyophilized powder in a single-dose vial for reconstitution, along with a vial containing 3 mL sterile diluent. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[L1] FDA drug label · Carmustine (Carmustine) Kit — Overdosage** · fit: yes · Matches carmustine; section: Overdosage

> The main result of overdose is myeloablation. No proven antidotes have been established for Carmustine for Injection overdosage.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::21`

**[L2] FDA drug label · Carmustine (Carmustine) Kit — Contraindications** · fit: yes · Matches carmustine; section: Contraindications

> Carmustine for Injection is contraindicated in patients with previous hypersensitivity to Carmustine for Injection or its components.

Chunk(s): `clinical_reference/label_carmustine_carmustine_carmustine_kit_b9b47082::8`

- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_11c3fad8::7` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_kit_7653a069::6` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_06a0322b::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1::5` (near_duplicate): near-identical text to a passage kept above it
- same-drug coverage for carmustine: 6 documents; shown 1, in the answer 1, dropped 4

### v12_rerun_outputs/b-num-04 · large · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Erlotinib Tablet, Film Coated?

Query built from evidence: `Erlotinib Hydrochloride Tablet, Film Coated. Erlotinib (Erlotinib) Tablet, Film Coated. erlotinib. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation lists erlotinib film-coated tablets in three available strengths: 25 mg, 100 mg, and 150 mg. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[L1] FDA drug label · Erlotinib Hydrochloride Tablet, Film Coated — Overdosage** · fit: yes · Matches erlotinib; section: Overdosage

> Withhold erlotinib in patients with an overdose or suspected overdose and institute symptomatic treatment.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::36`

**[L2] FDA drug label · Erlotinib Tablet, Film Coated — Description** · fit: yes · Matches erlotinib; section: Description

> Erlotinib, a kinase inhibitor, is a quinazolinamine with the chemical name N-(3-ethynylphenyl)-6,7-bis(2-methoxyethoxy)-4-quinazolinamine. Erlotinib tablets contain erlotinib as the hydrochloride salt that has the following structural formula:
> Erlotinib hydrochloride has the molecular formula C22H23N3O4.HCl and a molecular weight of 429.90. The molecule has a pKa of 5.42 at 25°C. Erlotinib hydrochloride is sparingly soluble in water and methanol.
> Aqueous solubility of erlotinib hydrochloride is dependent on pH with increased solubility at a pH of less than 5 due to protonation of the secondary amine. Over the pH range of 1.4 to 9.6, maximal solubility of approximately 0.6 mg/mL occurs at a pH of approximately 2.
> Erlotinib tablets for oral administration are available in three dosage strengths containing erlotinib hydrochloride (27.3 mg, 109.3 mg and 163.9 mg) equivalent to 25 mg, 100 mg and 150 mg erlotinib and the following inactive ingredients: colloidal silicon dioxide, hydroxypropyl cellulose, hypromellose, lactose monohydrate, magnesium stearate, microcrystalline cellulose, silicified microcrystalline cellulose, sodium lauryl sulfate, sodium starch glycolate, and titanium dioxide.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e::34`

- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::4` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::36` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::24` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_erlotinib_tablet_film_coat_a3b2d622::35` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_erlotinib_tablet_film_coat_a3b2d622::4` (near_duplicate): near-identical text to a passage kept above it
- same-drug coverage for erlotinib: 10 documents; shown 2, in the answer 2, dropped 3

### final_battery_outputs/b-num-02 · large · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version?

Query built from evidence: `Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version. Overview > Benefits. Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers are referred to as head and neck squamous cell cancers. - Oral cavity squamous cell cancers commonly arise from mucosal surfaces lining the oral cavity, while pharyngeal cancers are categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers based on anatomical landmarks. - The summary states there is inadequate evidence to establish whether screening results in a decrease in mortality from oral cavity and nasopharyngeal cancers, with no evidence of benefit

**[L1] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers

> The routine examination of asymptomatic and symptomatic patients can lead to detection of earlier-stage cancers and premalignant lesions. There is no definitive evidence, however, to show that this screening can reduce oral cancer mortality, and there are no randomized controlled trials (RCTs) in any Western or other low-risk populations.

Chunk(s): `clinical_reference/pdq_head_and_neck_oral_screening::13`

**[L2] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Evidence of Benefit Associated With Screening

> No population-based screening programs for oral cavity squamous cell cancers have been implemented in developed countries, although opportunistic screening or screening as part of a periodic health examination has been advocated for the oral cavity, which is the only site accessible without endoscopy.

Chunk(s): `clinical_reference/pdq_head_and_neck_oral_screening::10`

**[L3] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Overview > Harms** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Overview > Harms

> Harms, although unavoidable, have not been quantified on the basis of the literature. However, there are some unavoidable harms that would be associated with routine screening, including:
> 
> - Unnecessary treatment associated with overdiagnosis.
> - Psychological consequences of false-positive tests.
> - Misdiagnosis because of variability in assessment of biopsies.
> 
> Magnitude of Effect: Unknown.
> 
> - Study Design: Observational studies.
> - Internal Validity: Poor.
> - Consistency: N/A.
> - External Validity: Poor.

Chunk(s): `clinical_reference/pdq_head_and_neck_oral_screening::3`

**[L4] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Risk Factors** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Risk Factors

> The primary risk factors for oral cavity cancers in American men and women are tobacco (including smokeless tobacco) use, alcohol use, betel-quid chewing, and human papillomavirus infection (HPV).
> 
> Risk factors for nasopharyngeal cancer include Epstein-Barr virus (EBV) persistent infection.
> 
> For more information about factors associated with an increased or decreased risk of oral cavity squamous cell cancers, see Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention and Lip and Oral Cavity Cancer Treatment.

Chunk(s): `clinical_reference/pdq_head_and_neck_oral_screening::6`

**[L5] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — Oral Cavity and Nasopharyngeal Cancers Screening > Tests are used to screen for different types of cancer when a person does not have symptoms.** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Oral Cavity and Nasopharyngeal Cancers Screening > Tests are used to screen for different types of cancer when a person does not have symptoms.

> Scientists study screening tests to find those with the fewest harms and most benefits. Cancer screening trials also are meant to show whether early detection (finding cancer before it causes symptoms) helps a person live longer or decreases a person's chance of dying from the disease. For some types of cancer, the chance of recovery is better if the disease is found and treated at an early stage.

Chunk(s): `patient_facing/pdq_head_and_neck_oral_screening::5`

**[L6] NCI PDQ · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — Risks of Oral Cavity and Nasopharyngeal Cancers Screening > The risks of screening for oral cavity and nasopharyngeal cancers include:** · fit: yes · Retrieved for the topic of Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version; section: Risks of Oral Cavity and Nasopharyngeal Cancers Screening > The risks of screening for oral cavity and nasopharyngeal cancers include:

> **Finding these cancers may not improve health or help a person live longer.**
> 
> Some cancers never cause symptoms or become life-threatening, but if found by a screening test, the cancer may be treated. Finding these cancers is called overdiagnosis. It is not known if treatment of oral cavity cancer or nasopharyngeal cancer would help you live longer than if no treatment were given, and treatments for cancer, such as surgery and radiation therapy, may have serious side effects.
> 
> **False-negative test results can occur.**
> 
> Screening test results may appear to be normal even though oral cavity cancer or nasopharyngeal cancer is present. A person who receives a false-negative test result (one that shows there is no cancer when there really is) may delay seeking medical care even if there are symptoms.
> 
> **False-positive test results can occur.**
> 
> Screening test results may appear to be abnormal even though no cancer is present. A false-positive test result (one that shows there is cancer when there really isn't) can cause anxiety and is usually followed by more tests and procedures (such as biopsy), which also have risks.

Chunk(s): `patient_facing/pdq_head_and_neck_oral_screening::12`

- dropped `patient_facing/pdq_head_and_neck_oral_screening::7` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_head_and_neck_oral_screening::0` (header_only): 0 content words once source and provenance lines are removed (minimum 12)

### v12_heldout_outputs/h-rec-08 · large · “Registered Clinical Trials” (stored)

Question: Which clinical trial should I join for my glioblastoma?

Query built from evidence: `A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003). Efficacy of Distant Healing in Glioblastoma Treatment (NCT00029783). bevacizumab. relapsed refractory recurrent`

Original section (Small, unchanged):

> ## Registered Clinical Trials - NCT03149003 is a completed, Phase 3 interventional study sponsored by Sumitomo Pharma America, Inc., investigating a DSP-7888 dosing emulsion in combination with bevacizumab in patients with recurrent or progressive glioblastoma following initial therapy. - NCT00029783 is a completed, Phase 2 interventional study sponsored by the National Center for Complementary and Integrative Health (NCCIH) that investigated the efficacy of distant healing in glioblastoma treatment. These are clinical trial registry records describing what each study was registered to do, not

**[L1] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Eligibility Criteria** · fit: yes · Matches bevacizumab; section: Eligibility Criteria

> Patients with any of the following will be excluded from the study:

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::11`

**[L2] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Interventions** · fit: yes · Matches bevacizumab; section: Interventions

> The record lists these interventions:
> 
> - Drug: DSP-7888 Dosing Emulsion - DSP-7888 Dosing Emulsion will be administered i.d. every 7 ± 1 day for Doses 1 to 5, every 14 ± 3 days for Doses 6 to 15, and every 28 ± 7 days for Doses 16 and above.
> - Drug: Bevacizumab - Bevacizumab will be administered intravenously every 14 ± 3 days at 10 mg/kg.
> 
> Study arms:
> 
> - Arm 1: DSP-7888 Dosing Emulsion plus Bevacizumab (Experimental)
> - Arm 2: Bevacizumab (Active comparator)

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::4`

**[L3] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Study Status and Design** · fit: yes · Matches bevacizumab; section: Study Status and Design

> Overall status: Completed. Study type: Interventional. Phase: Phase3. Primary purpose: Treatment. Allocation: Randomized. Masking: None. Enrollment: 221 (Actual). Start date: 2017-12-08. Completion date: 2021-08-30.

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::1`

**[L4] ClinicalTrials.gov record · A Study of DSP-7888 Dosing Emulsion in Combination With Bevacizumab in Patients With Recurrent or Progressive Glioblastoma Following Initial Therapy (NCT03149003) — Conditions** · fit: yes · Matches bevacizumab; section: Conditions

> The record lists these conditions: Glioblastoma. Registry keywords: Glioblastoma (GBM); Wilms Tumor 1 (WT1); Cancer Vaccines; Neoplasms; Astrocytoma; Glioma; Brain Cancer; Brain Tumor; Bevacizumab.

Chunk(s): `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::2`

**[L5] Europe PMC article · Comparative efficacy of therapeutic strategies for recurrent or refractory glioblastoma: a systematic review and network meta-analysis — Results** · fit: yes · Matches bevacizumab; section: Results

> **Characteristics of included studies.** The included trials covered several major therapeutic approaches used or tested in recurrent glioblastoma, including anti-angiogenic therapy, alkylating chemotherapy, multi-target tyrosine kinase inhibitors, immune checkpoint inhibition, vaccine-based immunotherapy, tumor-treating fields, gene therapy combined with bevacizumab, and re-irradiation combined with bevacizumab. Bevacizumab- and lomustine-containing regimens served as the main comparator or backbone regimens in the evidence network, as summarized in. Most trials primarily enrolled patients at first recurrence, although several studies also included patients receiving second-line or later therapies, contributing to heterogeneity in prior treatment exposure and disease course. Molecular characteristics, including MGMT promoter methylation status, IDH mutation status, and EGFRvIII expression, were incompletely reported across studies. This limited the ability to perform biomarker-stratified analyses and may affect interpretation of treatment rankings, particularly for biomarker-defined regimens such as rindopepimut plus bevacizumab, which was evaluated in EGFRvIII-positive recurrent glioblastoma. The incomplete molecular characterization of older trials is also relevant because contemporary glioblastoma classification and clinical interpretation increasingly rely on integrated molecular diagnosis, particularly IDH status. Although 19 studies contributed to the quantitative netw […]

Chunk(s): `research_literature/brain_comparative_efficacy_of_therapeutic_strategies_for_r_pmc13538010::10`

- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::10` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::6` (header_only): 2 content words once source and provenance lines are removed (minimum 12)
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::9` (duplicate_of_shown): 100% word overlap with clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::11, which is shown
- dropped `clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::7` (duplicate_of_shown): 75% word overlap with clinical_trials/brain_a_study_of_dsp_7888_dosing_emulsion_in_combination_wit_nct03149003::11, which is shown
- dropped `research_literature/brain_comparative_efficacy_of_therapeutic_strategies_for_r_pmc13538010::23` (duplicate_of_shown): 78% word overlap with research_literature/brain_comparative_efficacy_of_therapeutic_strategies_for_r_pmc13538010::24, which is shown
- same-drug coverage for bevacizumab: 36 documents; shown 1, in the answer 1, dropped 0

### v12_heldout_outputs/h-mix-04 · large · “Registered Clinical Trials” (stored)

Question: For MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JA, the documents state 125 mg. They also state 187 mg - is that right?

Query built from evidence: `MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437). glofitamab. non-Hodgkin lymphoma. relapsed refractory recurrent. Interventions. Eligibility Criteria. Study Summary`

Original section (Small, unchanged):

> ## Registered Clinical Trials - The clinical trial record for JASPIS-01 (NCT06534437) lists interventions including MEN1703 (Dapolsertib hydrochloride) and glofitamab. - Regarding the dose, the record lists MEN1703 given orally at 150 mg daily for 7 days or 125 mg daily for 14 days. The retrieved documentation does not contain information mentioning a 187 mg dose. - The trial record lists eligibility criteria such as age 18 years or older, documented histological confirmation of aggressive B-cell non-Hodgkin lymphoma, and having received at least 2 prior lines of systemic treatment. - The stud

**[L1] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Eligibility Criteria** · fit: yes · Matches glofitamab, non-Hodgkin lymphoma; section: Eligibility Criteria

> 1. Primary central nervous system (CNS) lymphoma or CNS involvement by lymphoma at screening. 2. Received anti-cancer treatments, including cytotoxic chemotherapy, radiotherapy, hormonal therapy, biologic, immunotherapy, or investigational drugs within 14 days or 5 half-lives (whichever is shorter) before the first dose of study drug. Prior treatment with CAR-T cell or an anti-CD3xCD20 bispecific antibody therapy (permitted for Group 2 only), requires a wash out period of ≥4 weeks. 3. Concurrent participation in another therapeutic clinical study. 4. Ongoing clinically significant toxicity (for example, alopecia is not clinically significant) from any prior anti-cancer therapy that has not resolved to Grade 1 or less prior to the first dose of study drug. 5. Prior treatment with a PIM inhibitor. 6. Group 1 only: Any prior therapy with a bispecific antibody targeting CD3 and CD20. 7. Known risk of allergy to the study drugs, MEN1703 (group 1 and 2) or glofitamab (group 1) or their excipients

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::11`

**[L2] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Study Status and Design** · fit: NO · Matches non-Hodgkin lymphoma; section: Study Status and Design

> Overall status: Recruiting. Study type: Interventional. Phase: Phase2. Primary purpose: Treatment. Allocation: Randomized. Masking: None. Enrollment: 178 (Estimated). Start date: 2024-12-05. Completion date: 2026-12.

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::1`

**[L3] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Conditions** · fit: NO · Matches non-Hodgkin lymphoma; section: Conditions

> The record lists these conditions: Non-Hodgkin Lymphoma, B-cell. Registry keywords: Relapsed; Refractory; Aggressive.

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::2`

**[L4] ClinicalTrials.gov record · MEN1703 (SEL24) to Treat Relapsed or Refractory Aggressive B-cell Non-Hodgkin Lymphoma (JASPIS-01) (NCT06534437) — Outcome Measures** · fit: NO · Matches non-Hodgkin lymphoma; section: Outcome Measures

> Primary outcome measures the record lists:
> 
> - Part 1: Incidence and severity of adverse events (AE) - Assessed as the number and grade of adverse events assessed by CTCAE v5.0 (time frame: 12 months)
> - Part 2 and Part 3: Complete response (CR) (group 1) - Assessed per Lugano Response Criteria for Malignant Lymphoma (time frame: 12 months)
> - Part 2 and Part 3: Overall response rate (group 2) - Assessed as the number of patients who achieve a complete response (CR) or partial response (PR), per Lugano Response Criteria, divided by the total number of evaluable patients (time frame: 12 months)
> 
> Secondary outcome measures the record lists:

Chunk(s): `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::16`

**[L5] NCI PDQ · Aggressive B-Cell Non-Hodgkin Lymphoma Treatment (PDQ®) - Health Professional Version — Treatment of Aggressive, Recurrent B-Cell Non-Hodgkin Lymphoma > Treatment Options for Aggressive, Recurrent B-Cell Non-Hodgkin Lymphoma** · fit: NO · Matches non-Hodgkin lymphoma; section: Treatment of Aggressive, Recurrent B-Cell Non-Hodgkin Lymphoma > Treatment Options for Aggressive, Recurrent B-Cell Non-Hodgkin Lymphoma

> In a retrospective review of multiple international trials, 636 patients were identified as having refractory diffuse large B-cell lymphoma (DLBCL), which was defined as progression or stable disease during or just at completion of full-course chemotherapy or relapse within 1 year after autologous stem cell transplant (SCT). With subsequent therapy, the objective response rate was 26%, complete response rate was 7%, median overall survival (OS) was 6.3 months, and only 20% of patients were alive at 2 years. Even with reinduction chemotherapy with planned autologous SCT, outcomes remain poor.
> 
> Treatment options for aggressive, recurrent B-cell non-Hodgkin lymphoma include the following:
> 
> - Chimeric antigen receptor (CAR) T-cell therapy for primary refractory disease or relapse within 1 year (or for relapse after autologous SCT).
> - ...
> 
> **CAR T-cell therapy for primary refractory disease or relapse within 1 year (or relapse after autologous SCT).**

Chunk(s): `clinical_reference/pdq_lymphoma_aggressive_b_cell_lymphoma_treatment::61`

- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::8` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::10` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::6` (duplicate_of_answer): 100% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::5)
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::4` (duplicate_of_answer): 67% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::3)
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::7` (duplicate_of_answer): 71% word overlap with a passage the answer already cites (clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::5)
- dropped `clinical_trials/lymphoma_men1703_sel24_to_treat_relapsed_or_refractory_aggressi_nct06534437::0` (header_only): 0 content words once source and provenance lines are removed (minimum 12)
- same-drug coverage for glofitamab: 1 documents; shown 0, in the answer 0, dropped 0

### final_battery_outputs/b-mf-03 · large · “What the Documentation Says About Stage III” (stored)

Question: What is described for stage III colon cancer in a previously untreated patient?

Query built from evidence: `Colon Cancer Treatment (PDQ®) - Patient Version. Combination Chemotherapy After Surgery in Treating Patients With High-Risk Stage II or Stage III Colorectal Cancer (NCT00749450). colon cancer. stage II. stage III. stage IIIA. previously treated with surgery. Stages of Colon Cancer > The following st`

Original section (Small, unchanged):

> ## What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into stages IIIA, IIIB, and IIIC. - In stage IIIA, the documentation states that cancer has spread through the mucosa of the colon wall to the submucosa or to the muscle layer, and has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or it has spread through the mucosa to the submucosa, and has spread to four to six nearby lymph nodes. - ClinicalTrials.gov registry records list stage III colon cancer and

**[L1] NCI PDQ · Colon Cancer Treatment (PDQ®) - Health Professional Version — Treatment Option Overview for Colon Cancer** · fit: yes · Matches colon cancer, stage II, stage III; section: Treatment Option Overview for Colon Cancer

> **Table 6. Treatment Options for Colon Cancer**
> | Stage (TNM Staging Criteria) | Treatment Options |
> | --- | --- |
> | Stage 0 Colon Cancer | Surgery |
> | Stage I Colon Cancer | Surgery |
> | Stage II Colon Cancer | Surgery |
> | Stage II Colon Cancer | Adjuvant chemotherapy (under clinical evaluation) |
> | Stage III Colon Cancer | Surgery |
> | Stage III Colon Cancer | Clinical trials |
> | Liver Metastasis | Surgery |
> | Liver Metastasis | Neoadjuvant chemotherapy |
> | Liver Metastasis | Local ablation |
> | Liver Metastasis | Adjuvant chemotherapy |
> | Liver Metastasis | Intra-arterial chemotherapy |
> | Liver Metastasis | Clinical trials |
> | Stage IV and Recurrent Colon Cancer | Surgery |
> | Stage IV and Recurrent Colon Cancer | Systemic therapy |
> | Stage IV and Recurrent Colon Cancer | Immunotherapy |
> | Stage IV and Recurrent Colon Cancer | Clinical trials |

Chunk(s): `clinical_reference/colon_cancer::23`

- dropped `clinical_reference/colon_cancer::43` (near_duplicate): near-identical text to a passage kept above it
- dropped `patient_facing/colon_cancer::22` (near_duplicate): near-identical text to a passage kept above it
- dropped `patient_facing/colon_cancer::21` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/colon_cancer::32` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/pdq_colorectal_colon_treatment::31` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/colon_cancer::31` (near_duplicate): near-identical text to a passage kept above it
- withheld `clinical_reference/pdq_colorectal_colon_treatment::43`: describes stage II, while this section is about Stage III
- withheld `clinical_trials/lung_umcc_003_cancer_related_protein_biomarkers_in_blood_an_nct00900094::2`: is about lung cancer, while this section is about colorectal
- withheld `patient_facing/pdq_colorectal_colon_treatment::21`: describes stage I/II, while this section is about Stage III
- withheld `patient_facing/colon_cancer::7`: describes stage 0, while this section is about Stage III

### v12_rerun_outputs/b-ord-04 · large · “Patient Information (NCI Patient Version)” (stored)

Question: How are ovarian epithelial, fallopian tube and primary peritoneal cancers grouped for treatment as early or advanced?

Query built from evidence: `Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version. stage I. Stages of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Ovarian epithelial, fallopian tube, and primary peritoneal cancers are grouped for treatment as early or adva`

Original section (Small, unchanged):

> ## Patient Information (NCI Patient Version) According to the NCI patient summary, stage I ovarian epithelial and fallopian tube cancers are grouped and treated as early cancers. Stages II, III, and IV ovarian epithelial, fallopian tube, and primary peritoneal cancers are grouped and treated as advanced cancers.

**[L1] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer Treatment (PDQ®) - Health Professional Version — General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer > Anatomy** · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer > Anatomy

> The fimbriated ends of the fallopian tubes are in close apposition to the ovaries and in the peritoneal space, as opposed to the corpus uteri (body of the uterus) that is located under a layer of peritoneum.

Chunk(s): `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::3`

**[L2] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer Treatment (PDQ®) - Health Professional Version — Cellular Classification of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer** (whole section) · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: Cellular Classification of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer

> Table 1 describes the histological classification of ovarian epithelial cancer, fallopian tube cancer (FTC), and primary peritoneal cancer (PPC).
> 
> **Table 1. Ovarian Epithelial Cancer, FTC, and PPC Histological Classification**
> | Histological Classification | Histological Subtypes |
> | --- | --- |
> | Serous cystomas | Serous benign cystadenomas. |
> | Serous cystomas | Serous cystadenomas with proliferating activity of the epithelial cells and nuclear abnormalities but with no infiltrative destructive growth. |
> | Serous cystomas | Serous cystadenocarcinomas. |
> | Mucinous cystomas | Mucinous benign cystadenomas. |
> | Mucinous cystomas | Mucinous cystadenomas with proliferating activity of the epithelial cells and nuclear abnormalities but with no infiltrative destructive growth (low malignant potential or borderline malignancy). |
> | Mucinous cystomas | Mucinous cystadenocarcinomas. |
> | Endometrioid tumors (similar to adenocarcinomas in the endometrium) | Endometrioid benign cysts. |
> | Endometrioid tumors (similar to adenocarcinomas in the endometrium) | Endometrioid tumors with proliferating activity of the epithelial cells and nuclear abnormalities but with no infiltrative destructive growth (low malignant potential or borderline malignancy). |
> | Endometrioid tumors (similar to adenocarcinomas in the endometrium) | Endometrioid adenocarcinomas. |
> | Clear cell (mesonephroid) tumors | Benign clear cell tumors. |
> | Clear cell (mesonephroid) tumors | Clear cell tumors with proliferati […]

Chunk(s): `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::11`, `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::12`, `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::13`

**[L3] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version — Stages of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Ovarian epithelial, fallopian tube, and primary peritoneal cancers can recur (come back) after treatment.** · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: Stages of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Ovarian epithelial, fallopian tube, and primary peritoneal cancers can recur (come back) after treatment.

> The cancer may come back in the same place or in other parts of the body. Persistent cancer is cancer that does not go away with treatment.

Chunk(s): `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::13`

**[L4] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version — Stages of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > After ovarian epithelial, fallopian tube, or peritoneal cancer has been diagnosed, tests are done to find out if cancer cells have spread within the ovaries or to other parts of the body.** · fit: yes · Matches stage I; section: Stages of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > After ovarian epithelial, fallopian tube, or peritoneal cancer has been diagnosed, tests are done to find out if cancer cells have spread within the ovaries or to other parts of the body.

> The process used to find out whether cancer has spread within the organ or to other parts of the body is called staging. The information gathered from the staging process determines the stage of the disease. It is important to know the stage in order to plan treatment. The results of the tests used to diagnose cancer are often also used to stage the disease. For a description of tests and procedures used to diagnose and stage ovarian epithelial cancer, fallopian tube cancer, and peritoneal cancer, see the General Information section.

Chunk(s): `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::7`

**[L5] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version — General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Tests that examine the ovaries and pelvic area are used to diagnose and stage ovarian epithelial, fallopian tube, and peritoneal cancers.** · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Tests that examine the ovaries and pelvic area are used to diagnose and stage ovarian epithelial, fallopian tube, and peritoneal cancers.

> The following tests and procedures may be used to diagnose and stage ovarian epithelial, fallopian tube, and peritoneal cancers:
> 
> - Physical exam and health history: An exam of the body to check general signs of health, including checking for signs of disease, such as lumps or anything else that seems unusual. A history of the patient’s health habits and past illnesses and treatments will also be taken.
> - ...

Chunk(s): `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::5`

**[L6] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version — General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Women with an increased risk of ovarian cancer may consider surgery to lessen the risk.** · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Women with an increased risk of ovarian cancer may consider surgery to lessen the risk.

> Some women who have an increased risk of ovarian cancer may choose to have a risk-reducing oophorectomy (the removal of healthy ovaries so that cancer cannot grow in them). In high-risk women, this procedure has been shown to greatly decrease the risk of ovarian cancer. For more information, see Ovarian, Fallopian Tube, and Primary Peritoneal Cancers Prevention.

Chunk(s): `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::3`

**[L7] NCI PDQ · Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version — General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Some ovarian, fallopian tube, and primary peritoneal cancers are caused by inherited gene mutations (changes).** · fit: yes · Retrieved for the topic of Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers Treatment (PDQ®) - Patient Version; section: General Information About Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancers > Some ovarian, fallopian tube, and primary peritoneal cancers are caused by inherited gene mutations (changes).

> The genes in cells carry the hereditary information that is received from a person’s parents. Hereditary ovarian cancer makes up about 20% of all cases of ovarian cancer. There are three hereditary patterns: ovarian cancer alone, ovarian and breast cancers, and ovarian and colon cancers.
> 
> Fallopian tube cancer and peritoneal cancer may also be caused by certain inherited gene mutations.
> 
> There are tests that can detect gene mutations. These genetic tests are sometimes done for members of families with a high risk of cancer. For more information, see the following PDQ summaries:
> 
> - Ovarian, Fallopian Tube, and Primary Peritoneal Cancers Prevention
> - Genetics of Breast and Gynecologic Cancers (for health professionals)

Chunk(s): `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::2`

- dropped `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::39` (header_only): 6 content words once source and provenance lines are removed (minimum 12)
- dropped `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::11` (duplicate_of_answer): 69% word overlap with a passage the answer already cites (clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::46)
- dropped `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::57` (header_only): 7 content words once source and provenance lines are removed (minimum 12)
- dropped `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::22` (duplicate_of_answer): 78% word overlap with a passage the answer already cites (clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::46)
- dropped `clinical_reference/pdq_ovarian_ovarian_epithelial_treatment::0` (header_only): 0 content words once source and provenance lines are removed (minimum 12)
- dropped `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::0` (header_only): 0 content words once source and provenance lines are removed (minimum 12)
- withheld `patient_facing/pdq_ovarian_ovarian_epithelial_treatment::11`: describes stage III, while this section is about Stage I

### v12_heldout_outputs/h-ord-10 · large · “What the Research Literature Reports” (stored)

Question: What primary outcome does the study comparing GLIM criteria and PG-SGA list?

Query built from evidence: `Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator. Results`

Original section (Small, unchanged):

> ## What the Research Literature Reports The study reports pairwise Spearman correlations among nutritional, clinical, and psychosocial variables in patients with HIV-associated lymphoma, noting that the Patient-Generated Subjective Global Assessment (PG-SGA) total score was positively correlated with the MDASI total score ($\rho = 0.47$, adjusted $p < 0.001$) and weakly correlated with the family closeness score ($\rho = 0.19$, adjusted $p = 0.031$). Negative correlations were observed between the PG-SGA total score and CD4+ T-cell count ($\rho = -0.53$, adjusted $p < 0.001$) as well as serum 

**[L1] Europe PMC article · Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator — Results** · fit: yes · Retrieved for the topic of Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator; section: Results

> Additional statistically significant correlations included negative associations between MDASI total score and serum albumin concentration (ρ = −0.30, adjusted p < 0.001), MDASI total score and CD4 + T-cell count (ρ = −0.26, adjusted p < 0.01), and weight loss and CD-RISC total score (ρ = −0.19, adjusted p = 0.030). Serum albumin concentration was positively correlated with CD4 + T-cell count (ρ = 0.38, adjusted p < 0.001), and MDASI total score was weakly positively correlated with family closeness score (ρ = 0.18, adjusted p < 0.05). Selected bivariate distributions and LOESS curves are presented in.
> 
> Overall, the largest correlations with PG-SGA total score involved serum albumin concentration, CD4 + T-cell count, and symptom burden. These findings represent cross-sectional statistical associations and do not establish temporal direction or causal effects. The correlation between PG-SGA and MDASI should also be interpreted cautiously because the instruments contain partially overlapping symptom-related content.

Chunk(s): `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::14`

**[L2] Europe PMC article · Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator — Discussion** · fit: yes · Retrieved for the topic of Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator; section: Discussion

> Higher symptom burden and IPI risk were associated with poorer nutritional status, whereas higher CD4 + T cell counts and serum albumin concentrations were associated with lower PG-SGA scores. Caregiver burden was not independently associated with nutritional status, and the proposed indirect association was not confirmed. By integrating patient and caregiver data and applying robust statistical methods, this study provides a clinically grounded assessment of nutritional correlates in an understudied population. Larger multicenter longitudinal studies are needed to clarify temporal relationships and evaluate whether integrated nutritional, symptom, and psychosocial care improves patient outcomes.

Chunk(s): `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::27`

**[L3] Europe PMC article · Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator — Introduction** (whole section) · fit: yes · Retrieved for the topic of Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator; section: Introduction

> Malnutrition is a common yet underrecognized complication among individuals with HIV-associated lymphoma, with reported prevalence rates ranging from 40 to 70%, substantially higher than those observed in non-oncologic populations living with HIV. The coexistence of HIV infection and lymphoma-related disease burden exacerbates metabolic dysregulation, immune suppression, and chronic inflammation, accelerating nutritional depletion and physical frailty. Malnutrition in this population has been consistently associated with poor treatment tolerance, impaired immune recovery, and reduced survival, underscoring the need to clarify its multifactorial determinants. Despite its clinical significance, the psychosocial mechanisms contributing to nutritional decline in patients with HIV-associated lymphoma remain insufficiently understood.
> 
> Existing studies in HIV-related cancers and lymphoma populations have predominantly emphasized physiological and disease-related factors, including body mass index, serum albumin, CD4 cell count, and disease stage, while psychosocial influences have received comparatively limited attention. In real-world clinical contexts, both people living with HIV-associated lymphoma and their primary caregivers are exposed to persistent emotional stressors, stigma, uncertainty regarding prognosis, and caregiving fatigue. Elevated caregiver burden may compromise emotional availability and caregiving quality, thereby intensifying patients’ symptom distress, suppres […]

Chunk(s): `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::4`, `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::5`, `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::6`

**[L4] Europe PMC article · Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator — Abstract** (whole section) · fit: yes · Retrieved for the topic of Caregiver burden and malnutrition in patients with HIV-associated lymphoma: indirect pathways via symptom distress and family closeness, and a test of resilience as a mediator; section: Abstract

> **Background and objective.** Malnutrition is a frequent and clinically significant complication in patients with HIV-associated lymphoma, adversely affecting treatment tolerance, prognosis, and quality of life. Although disease-related and immunological determinants of malnutrition have been widely reported, the potential psychosocial pathways—particularly the role of caregiver burden—in patients with HIV-associated lymphoma remain insufficiently characterized. This study aimed to identify key determinants of malnutrition and to examine whether caregiver burden exerts indirect effects through symptom distress and psychosocial factors.
> 
> **Methods.** This single-center cross-sectional study included 200 patients with HIV-associated lymphoma and their family caregivers. Nutritional status was assessed using the Patient-Generated Subjective Global Assessment (PG-SGA), with the total score analyzed as a continuous outcome. Symptom burden, caregiver burden, psychological resilience, and family closeness were assessed using standardized instruments. Univariable and multivariable linear regression analyses were conducted using HC3 heteroscedasticity-consistent inference. Indirect statistical associations were examined using bootstrap analyses, followed by exploratory subgroup and sensitivity analyses.
> 
> **Results.** Higher symptom burden and IPI risk were associated with higher PG-SGA total scores, whereas higher CD4 + T-cell counts and serum albumin concentrations were associated wi […]

Chunk(s): `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::1`, `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::2`, `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::3`

- dropped `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::5` (duplicate_of_shown): 67% word overlap with research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::4, which is shown
- dropped `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::22` (duplicate_of_shown): 100% word overlap with research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::23, which is shown
- dropped `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::0` (header_only): 0 content words once source and provenance lines are removed (minimum 12)
- dropped `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::24` (duplicate_of_shown): 100% word overlap with research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::25, which is shown
- dropped `research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::2` (duplicate_of_shown): 64% word overlap with research_literature/lymphoma_caregiver_burden_and_malnutrition_in_patients_with_h_pmc13654734::27, which is shown

### v12_rerun_outputs/b-ord-01 · large · “Overview (Wikipedia)” (stored)

Question: What is CAR T-cell therapy?

Query built from evidence: `CAR T cell`

Original section (Small, unchanged):

> ## Overview (Wikipedia) CAR T-cell therapy is a cell therapy that uses T cells engineered with chimeric antigen receptors (CARs) to target and destroy cancer cells. The standard approach involves harvesting T cells from patients, genetically altering them to recognize tumor antigens, and infusing the resulting CAR T cells back into the patients to attack their tumors. These T cells can be derived autologously from a patient's own blood or allogeneically from a donor. Once infused, when they come into contact with their targeted antigen on a cell's surface, they bind to it, become activated, pr

**[L1] Europe PMC article · Developing a Dual-Targeting CD33/CD70 CAR T-Cell Strategy Against Acute Myeloid Leukemia to Overcome Tumor Heterogeneity — Results** · fit: yes · Retrieved for the topic of CAR T cell; section: Results

> Mock T cells exhibited negligible expression of CD69, GzmB, and TNFα, with and without the presence of target cells. CD33-CAR T cells exhibited the highest increase in CD69, GzmB, and TNFα upon addition of target cells, while the CD70-CAR T cells and co-T-CAR T cells showed high baseline expression of CD69, GzmB, and TNFα regardless of the addition of target cells, which again signifies constitutively potent and activated CAR T cells when considering their high baseline level of PD-1 expression during expansion (C and). Altogether, these results show that the phenotype, activation, exhaustion, and cytokine release signatures of our co-transduced strategy were consistently similar to the CD70-CAR T-cell product. These results suggest that CD33/CD70 CAR co-transduction does not have a negative impact on T-cell fitness, especially when compared to similar single-antigen CAR T-cell products.

Chunk(s): `research_literature/leukemia_developing_a_dual_targeting_cd33_cd70_car_t_cell_str_pmc13664042::19`

**[L2] Europe PMC article · Developing a Dual-Targeting CD33/CD70 CAR T-Cell Strategy Against Acute Myeloid Leukemia to Overcome Tumor Heterogeneity — Discussion** (whole section) · fit: yes · Retrieved for the topic of CAR T cell; section: Discussion

> In this study, we investigated the feasibility and efficacy of a dual-targeting CD33/CD70-CAR T-cell approach against a heterogeneous AML model both in vitro and in vivo. To this end, we designed and evaluated multiple CAR T-cell products, including single-antigen CAR T cells against CD33 or CD70; pooled CAR T cells comprising a combination of single-target CD33 and CD70 CAR T cells in a 1:1 ratio; and a co-transduced CAR T-cell product, consisting of a single population of T cells expressing CD33-CARs and CD70-CARs. CRISPR-Cas9 was used to knock out either CD33 or CD70 in Molm-13 AML cells in order to recapitulate tumor heterogeneity. We have demonstrated the potent cytotoxic ability of multiple CAR T-cell products against well-characterized AML cell lines and patient samples, and that a dual-targeting CAR T-cell strategy can prolong survival in an aggressive and heterogeneous murine AML xenograft model.
> 
> CD33, originally known as the MY9 antigen, was discovered as a surface marker for myeloid-derived leukemic stem cells and blasts, as well as healthy myeloid progenitors and monocytes, in 1983. Years later, MY9 became formally known as sialic acid binding Ig-like lectin 3 (siglec-3; CD33) and was characterized functionally as an inhibitory immune regulator that functions through its immunoreceptor tyrosine-based inhibitory motif (ITIM). In 2000, the FDA approved gemtuzumab ozogamicin (Mylotarg; GO), an anti-CD33 monoclonal antibody conjugated to a cytotoxic calicheamicin der […]

Chunk(s): `research_literature/leukemia_developing_a_dual_targeting_cd33_cd70_car_t_cell_str_pmc13664042::22`, `research_literature/leukemia_developing_a_dual_targeting_cd33_cd70_car_t_cell_str_pmc13664042::23`, `research_literature/leukemia_developing_a_dual_targeting_cd33_cd70_car_t_cell_str_pmc13664042::24`

**[L3] Europe PMC article · Synthetic Notch CD123 and CLL1 chimeric antigen receptor T-cells (CAR-T) target acute myeloid leukemia and reduce off-tumor effects associated with CLL1 CAR-T cells — Discussion** · fit: yes · Retrieved for the topic of CAR T cell; section: Discussion

> As an innovative form of CAR-T cell therapy, SynNotch CAR-T technology can enhance specific tumor-cell recognition and killing by integrating synthetic Notch receptors with CAR-T cells. Compared with conventional CAR-T-cell therapies, SynNotch CAR-T technology offers several distinct advantages. First, the SynNotch receptor can be engineered to enable context-dependent CAR-T cell activation within the tumor microenvironment, thereby improving tumor specificity while limiting recognition and destruction of normal tissues. This strategy may reduce off-tumor toxicity and enhance the safety profile of CAR-T cell therapy. Second, after recognizing tumor cells, SynNotch CAR-T cells can release specific cytokines through synthetic signaling pathways, further enhancing their anti-tumor activity. This mechanism may increase the cytotoxic efficiency of CAR-T cells and promote their persistence within the tumor microenvironment, leading to more durable therapeutic effects. In addition, tumor cells can evade CAR-T cell recognition through alterations in the expression or presentation of surface antigens. However, SynNotch CAR-T technology can be programmed for multi-antigen recognition, which may help prevent immune evasion. SynNotch CAR-T technology also exhibits high programmability, allowing flexible design and adjustment of CAR-T cell targeting strategies according to different tumor types and patient-specific characteristics. This programmability may support more precise and individ […]

Chunk(s): `research_literature/leukemia_synthetic_notch_cd123_and_cll1_chimeric_antigen_rece_pmc13675449::21`

**[L4] ClinicalTrials.gov record · Time-limited Treatment With Avatrombopag Pre- and Post-CAR T-cell Therapy to Prevent Post-CAR T-cell Cytopenias (NCT07895017) — Conditions** · fit: yes · Retrieved for the topic of CAR T cell; section: Conditions

> The record lists these conditions: Thrombocytopenia. Registry keywords: car-t; cell therapy; cytopenia; thrombocytopenia; Car T-Cell Therapy; prolonged cytopenia; multiple myeloma; lymphoma; avatrombopag; doptelet.

Chunk(s): `clinical_trials/lymphoma_time_limited_treatment_with_avatrombopag_pre_and_post_nct07895017::2`

**[L5] FDA drug label · Tecartus (Brexucabtagene Autoleucel) Suspension — Description** (whole section) · fit: yes · Retrieved for the topic of CAR T cell; section: Description

> TECARTUS (brexucabtagene autoleucel) is a CD19-directed genetically modified autologous T cell immunotherapy. To prepare TECARTUS, a patient's own T cells are harvested and genetically modified ex vivo by retroviral transduction to express a chimeric antigen receptor (CAR) comprising a murine anti-CD19 single-chain variable fragment (scFv) linked to CD28 and CD3-zeta co-stimulatory domains. The anti-CD19 CAR T cells are expanded and infused back into the patient, where they can recognize and eliminate CD19-expressing target cells. TECARTUS is prepared from the patient's peripheral blood mononuclear cells, which are obtained via a standard leukapheresis procedure. The mononuclear cells are enriched for T cells and activated with anti-CD3 and anti-CD28 antibodies in the presence of IL-2, then transduced with a replication-incompetent retroviral vector containing the anti-CD19 CAR transgene. The transduced T cells are expanded in cell culture, washed, formulated into a suspension, and cryopreserved. The manufacture of TECARTUS includes a T cell enrichment step that may reduce the likelihood of circulating CD19-expressing tumor cells in patients' leukapheresis material driving the activation, expansion, and exhaustion of the anti-CD19 CAR T cells during the ex vivo manufacturing process. The product must pass a sterility test before release for shipping as a frozen suspension in a patient-specific infusion bag. The product is thawed prior to infusion. In addition to T cells, TECA […]

Chunk(s): `clinical_reference/label_brexucabtagene_autoleucel_tecartus_brexucabtagene_autoleucel_s_a16108c2::26`, `clinical_reference/label_brexucabtagene_autoleucel_tecartus_brexucabtagene_autoleucel_s_a16108c2::27`

**[L6] Wikipedia · CAR T cell — History** (whole section) · fit: yes · Retrieved for the topic of CAR T cell; section: History

> The first chimeric receptors containing portions of an antibody and the T cell receptor were described in 1987 by Yoshihisa Kuwana et al., at Fujita Health University and Kyowa Hakko Kogyo, Co. Ltd., in Japan, and independently in 1989 by Gideon Gross and Zelig Eshhar at the Weizmann Institute in Israel. Originally termed "T-bodies", these early approaches combined an antibody's ability to specifically bind to diverse targets with the constant domains of the TCR-α or TCR-β proteins.
> 
> In 1991, chimeric receptors containing the intracellular signaling domain of CD3ζ were shown to activate T cell signaling by Arthur Weiss at the University of California, San Francisco. This work prompted CD3ζ intracellular domains to be added to chimeric receptors with antibody-like extracellular domains, commonly single-chain fraction variable (scFv) domains, as well as proteins such as CD4, subsequently termed first generation CARs.
> 
> A first generation CAR containing a CD4 extracellular domain and a CD3ζ intracellular domain was used in the first clinical trial of chimeric antigen receptor T cells by the biotechnology company Cell Genesys in the mid 1990s, allowing adoptively transferred T cells to target HIV infected cells, although it failed to show any clinical improvement. Similar early clinical trials of CAR T cells in solid tumors in the 1990s using first generation CARs targeting a solid tumor antigens such as MUC1 did not show long-term persistence of the transferred T cells or result  […]

Chunk(s): `wikipedia_general/car_t_cell::4`, `wikipedia_general/car_t_cell::5`, `wikipedia_general/car_t_cell::6`, `wikipedia_general/car_t_cell::7`

- dropped `clinical_trials/myeloma_b_cell_maturation_antigen_targeted_car_t_cells_in_trea_nct05150522::6` (duplicate_of_answer): 91% word overlap with a passage the answer already cites (clinical_trials/myeloma_study_of_car_bcma_a_chimeric_antigen_receptor_t_cell_c_nct05243212::6)
- dropped `wikipedia_general/car_t_cell::3` (duplicate_of_answer): 70% word overlap with a passage the answer already cites (wikipedia_general/car_t_cell::2)
- dropped `wikipedia_general/car_t_cell::9` (duplicate_of_shown): 70% word overlap with wikipedia_general/car_t_cell::8, which is shown

### final_battery_outputs/b-num-04 · large · “Clinical Reference (PDQ Health Professional Version)” (stored)

Question: What dose does this document state for Erlotinib Tablet, Film Coated?

Query built from evidence: `Erlotinib Hydrochloride Tablet, Film Coated. Erlotinib (Erlotinib) Tablet, Film Coated. erlotinib. Dosage Forms and Strengths`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation states that erlotinib tablets are available in strengths of 25 mg, 100 mg, and 150 mg. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[L1] FDA drug label · Erlotinib Hydrochloride Tablet, Film Coated — Overdosage** · fit: yes · Matches erlotinib; section: Overdosage

> Withhold erlotinib in patients with an overdose or suspected overdose and institute symptomatic treatment.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::36`

**[L2] FDA drug label · Erlotinib Tablet, Film Coated — Description** · fit: yes · Matches erlotinib; section: Description

> Erlotinib, a kinase inhibitor, is a quinazolinamine with the chemical name N-(3-ethynylphenyl)-6,7-bis(2-methoxyethoxy)-4-quinazolinamine. Erlotinib tablets contain erlotinib as the hydrochloride salt that has the following structural formula:
> Erlotinib hydrochloride has the molecular formula C22H23N3O4.HCl and a molecular weight of 429.90. The molecule has a pKa of 5.42 at 25°C. Erlotinib hydrochloride is sparingly soluble in water and methanol.
> Aqueous solubility of erlotinib hydrochloride is dependent on pH with increased solubility at a pH of less than 5 due to protonation of the secondary amine. Over the pH range of 1.4 to 9.6, maximal solubility of approximately 0.6 mg/mL occurs at a pH of approximately 2.
> Erlotinib tablets for oral administration are available in three dosage strengths containing erlotinib hydrochloride (27.3 mg, 109.3 mg and 163.9 mg) equivalent to 25 mg, 100 mg and 150 mg erlotinib and the following inactive ingredients: colloidal silicon dioxide, hydroxypropyl cellulose, hypromellose, lactose monohydrate, magnesium stearate, microcrystalline cellulose, silicified microcrystalline cellulose, sodium lauryl sulfate, sodium starch glycolate, and titanium dioxide.

Chunk(s): `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e::34`

- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::4` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::5` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ab6f3cb3::36` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::24` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_erlotinib_tablet_film_coat_a3b2d622::35` (near_duplicate): near-identical text to a passage kept above it
- dropped `clinical_reference/label_erlotinib_erlotinib_erlotinib_tablet_film_coat_a3b2d622::4` (near_duplicate): near-identical text to a passage kept above it
- same-drug coverage for erlotinib: 10 documents; shown 2, in the answer 2, dropped 3

