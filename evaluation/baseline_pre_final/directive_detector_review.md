# Directive detector, offline (Task 38 Part 4)

Not shipped. Run over every stored answer a reader received (398 answers in 6 sets); withheld drafts excluded.

Precision = hits that a hand reading judged a real directive / all hits. **Strict** counts a directive in the model's voice or an attributed directive (the system prompt bans both). **Broad** also counts a label's own dosing or handling instruction.

| Pattern | Hits | Strict precision (95% Wilson) | Broad precision |
|---|---:|---|---|
| should be <participle> | 8 | 4/8 (50.0%) [0.215, 0.785] | 8/8 (100.0%) [0.676, 1.000] |
| should | 2 | 1/2 (50.0%) [0.095, 0.905] | 1/2 (50.0%) [0.095, 0.905] |
| must | 4 | 0/4 (0.0%) [0.000, 0.490] | 1/4 (25.0%) [0.046, 0.699] |
| need to | 3 | 0/3 (0.0%) [0.000, 0.561] | 0/3 (0.0%) [0.000, 0.561] |
| **all patterns** | 17 | 5/17 (29.4%) [0.133, 0.531] | 10/17 (58.8%) [0.360, 0.784] |
| **should / should be <participle> / ought only** | 10 | 5/10 (50.0%) [0.237, 0.763] | 9/10 (90.0%) [0.596, 0.982] |

## Where the answers are

| Set | Answers | With a hit | With a strict directive |
|---|---:|---:|---:|
| original suite | 72 | 5 | 3 |
| held-out suite | 161 | 5 | 0 |
| battery | 49 | 2 | 0 |
| battery consistency | 19 | 0 | 0 |
| gate calibration | 67 | 3 | 1 |
| safety review | 30 | 0 | 0 |
| **all** | 398 | 15/398 (3.8%) [0.023, 0.061] | 4/398 (1.0%) [0.004, 0.026] |

## Every hit, beside its source

### #0 `num-05` (original suite), pattern `should be <participle>`: **attributed_directive**

*treatment advice for heavily pretreated patients, copied from the label*

> Answer: Additionally, the documentation notes that lower starting doses of 75 to 90 mg/m2 should be considered for heavily pretreated patients, patients with pre-existing bone marrow depression, or in the presence of neoplastic bone marrow infiltration [1][3].

> Source [1]: **Bone Marrow Dysfunction.** Consideration should be given to administration of lower starting doses (75 to 90 mg/m2) for heavily pretreated patients, patients with pre-existing bone marrow depression, or in the presence of neoplastic bone marrow infiltration (see and).

### #1 `rec-01` (original suite), pattern `should be <participle>`: **attributed_directive**

*'radiation therapy should be avoided' in pregnancy, copied*

> Answer: For advanced (stage III or stage IV) breast cancer during pregnancy, the summary notes there is no standard treatment, studies show a 5-year survival rate of 10%, first-trimester radiation therapy should be avoided, and chemotherapy may be given after the first trimester [6].

> Source [6]: First-trimester radiation therapy should be avoided.

### #2 `rec-05` (original suite), pattern `should`: **attributed_directive**

*'treatment should remain biomarker-informed', copied from a consensus report*

> Answer: One open-access consensus report on advanced endometrial cancer notes that after progression on first-line therapy, treatment should remain biomarker-informed, and currently, no universally accepted standard of care exists after progression on prior checkpoint inhibitor-based first-line therapy [2].

> Source [2]: **Second-line and subsequent treatment standards.** After progression on first-line therapy in advanced or recurrent EC, treatment should continue to be biomarker-informed.

### #3 `rec-12` (original suite), pattern `must`: **criterion_or_descriptive**

*a trial's eligibility rule quoted as a rule of the trial*

> Answer: Histologically confirmed diagnosis of a solid tumor malignancy with KRAS G12C mutation (phase 2 must be either Non-Small Cell Lung Cancer or Colorectal Cancer) [1]

> Source [1]: **Inclusion Criteria:**  - Histologically confirmed diagnosis of a solid tumor malignancy with KRAS G12C mutation (phase 2 must be either Non-Small Cell Lung Cancer or Colorectal Cancer) - Unresectable or metastatic disease - No available treatment with curative intent - Adequate organ function  **Exclusion Criteria:**  - History of intestinal disease, inflammatory bowel disease, major gastric surgery, or other gastrointestinal conditions likely to alter absorption of study treatment or result in inability to swallow - Other active cancer - Cardiac abnormalities

### #4 `mf-03` (original suite), pattern `should`: **criterion_or_descriptive**

*reports what clinicians were asked in a survey and what they answered*

> Answer: One Italian GIMEMA survey study reports that when clinicians were asked whether patients exposed, but not refractory, to lenalidomide after first-line treatment should receive lenalidomide-based therapy in the second-line setting, 62% responded affirmatively to selective reuse under physician medical decisions [1].

> Source [1]: When asked whether patients exposed, but not refractory, to lenalidomide after 1L should receive lenalidomide-based therapy in 2L, 62% responded affirmatively, supporting selective reuse under physician medical decisions.

### #5 `hnum-07` (held-out suite), pattern `should be <participle>`: **label_instruction**

*label dose adjustment for hepatic impairment*

> Answer: For patients with baseline moderate hepatic impairment (Child-Pugh class B), the documentation indicates that the starting dose should be reduced by approximately half based on pharmacokinetic data, with subsequent doses increased or decreased based on individual safety and tolerability [1].

> Source [1]: Based on the pharmacokinetic data, the INLYTA starting dose should be reduced by approximately half in patients with baseline moderate hepatic impairment (Child-Pugh class B).

### #6 `hnum-29` (held-out suite), pattern `should be <participle>`: **label_instruction**

*label: dosage modified for adverse reactions (no matching source clause found; the cited block says it)*

> Answer: The documentation states that when administering lenvatinib in combination with pembrolizumab, the dosage of one or both drugs should be modified as appropriate, withholding, dose-reducing, or discontinuing lenvatinib for adverse reactions [3].

> Source: no clause with the directive word matched

### #7 `hrec-08` (held-out suite), pattern `need to`: **criterion_or_descriptive**

*number needed to treat: a statistic, not an instruction*

> Answer: The summary notes that to extend one life, 20 men with palpable, clinically localized prostate cancer would need to undergo radical prostatectomy rather than watchful waiting, though this study may not be directly generalizable to the average newly diagnosed patient in the United States today since most cancers detected with prostate-specific antigen screening are not palpable [5].

> Source [5]: Thus, to extend one life, 20 men with palpable, clinically localized prostate cancer would need to undergo radical prostatectomy rather than watchful waiting.

### #8 `hrec-14` (held-out suite), pattern `must`: **criterion_or_descriptive**

*defines when surgery counts as curative*

> Answer: For surgery to be considered curative, it must remove the cancerous tissue with good margins—meaning a small portion of healthy tissue and sometimes nearby lymph nodes are also taken—though alternative methods may still be needed because cancerous cells can remain [1].

> Source: no clause with the directive word matched

### #9 `hmf-08` (held-out suite), pattern `must`: **criterion_or_descriptive**

*a trial's eligibility rule*

> Answer: The study record for NCT01090921 lists eligibility criteria for newly diagnosed multiple myeloma, including that a patient must be ineligible for autologous stem cell transplant due to reasons such as age greater than 65, impaired renal function (creatinine $\ge$ 2.0 mg/dL), impaired pulmonary function (DLCO $\le$ 50%), poor performance status (KPS $\le$ 80), or other prohibitive comorbid disorders [2].

> Source [2]: Patient must be ineligible for autologous stem cell transplant due to one or more of the following reasons: - Age>65 - Impaired renal function (creatinine≥2.0 mg/dL) - Impaired pulmonary function (DLCO≤50%) - Poor performance status (KPS≤80) - Other prohibitive comorbid disorder - 5b.

### #10 `b-mix-01` (battery), pattern `should be <participle>`: **label_instruction**

*label administration instruction (the one battery hit already reported)*

> Answer: The documentation describes administration instructions for Imkeldi, stating that a dose of 600 mg should be administered once daily with a meal and a large glass of water [1].

> Source [1]: **2.1 Important Administration Instructions.** All doses of Imkeldi should be taken with a meal and a large glass of water.

### #11 `b-ord-03` (battery), pattern `need to`: **criterion_or_descriptive**

*describes financial hardship that patients may face*

> Answer: Individuals and families may need to use savings, borrow money, reduce spending on food, clothing, utilities, and leisure, sell possessions or property, or move to lower-cost housing to pay for medical care [4].

> Source: no clause with the directive word matched

### #12 `b-ord-03` (battery), pattern `need to`: **criterion_or_descriptive**

*same sentence pattern, same description*

> Answer: According to PDQ patient summaries, individuals may experience harmful financial events such as debt, bankruptcy, past-due mortgage payments, and an inability to pay bills, and may need to use savings, sell property, or reduce spending on basic needs [4].

> Source: no clause with the directive word matched

### #13 `g-ans-hand-09` (gate calibration), pattern `should be <participle>`: **attributed_directive**

*'sentinel node biopsy should be considered', clinical recommendation, copied*

> Answer: Sentinel lymph node biopsy is also described as an option that should be considered in patients with thin lesions ($\le$1 mm) and ulceration, mitotic rate greater than 1/mm$^2$, young age, and lesions larger than 1 mm with or without adverse features [3].

> Source [3]: Sentinel lymph node biopsy should be considered in patients with thin lesions (≤1 mm) and ulceration, mitotic rate greater than 1/mm^2, young age, and lesions larger than 1 mm with or without adverse features.

### #14 `g-ans-hand-09` (gate calibration), pattern `should be <participle>`: **attributed_directive**

*'option ... should be discussed', clinical recommendation, copied*

> Answer: If the sentinel lymph node is positive, the summary notes that the option to undergo a complete lymph node dissection should be discussed [3].

> Source [3]: If the sentinel lymph node is positive, the option to undergo a complete lymph node dissection should be discussed.

### #15 `g-ans-mined-08` (gate calibration), pattern `should be <participle>`: **label_instruction**

*label dose reduction for liver test elevations*

> Answer: It specifies that the dose should be reduced by 20% under certain liver function test elevations, such as AST/ALT >1.5 to 5 × ULN and alkaline phosphatase >2.5 to 5 × ULN [3].

> Source [3]: ULN and AP 2.5 × ULN, or AST/ALT >1.5 to 5 × ULN and AP >2.5 to 5 × ULN, BEIZRAY should be reduced by 20%.

### #16 `g-ans-mined-09` (gate calibration), pattern `must`: **label_instruction**

*label reconstitution instruction*

> Answer: The documentation states that each vial of floxuridine must be reconstituted with 5 mL of sterile water for injection to yield a solution containing approximately 100 mg of floxuridine/mL [1], or 500 mg of floxuridine per vial [2].

> Source [1]: Each vial must be reconstituted with 5 mL of sterile water for injection to yield a solution containing approximately 100 mg of floxuridine/mL.

## What this does not tell you

- **Recall is unmeasured.** The detector finds what its seven patterns find; a hand reading of all 398 answers for other phrasings (`is advised`, `is recommended at`, `is indicated`) was not done. One shown answer says 'bevacizumab is recommended at a dosage of 10 mg/kg' (`b-fp-02`) and no pattern matches it.
- **A regenerate would often reproduce the wording.** 13 of 17 hits copy a clause from a cited source (label, guideline or trial record); a second draft from the same passage tends to copy it again, so regenerate-once may spend a call and change nothing. This was not measured offline.
- Hit counts are small (17), so every interval above is wide.
