# Depth control: report on the real index

Index version `1692cd2b6096c95d`; 30 expansions from 15 stored battery sections (both depths each).

## Preservation (STOP CONDITION)

Passages checked against their chunk text for text, quantities, drugs, symbols and stages: **0 differences** across 194 passages.

## Summaries

20 summaries requested (first 10 Medium, first 10 Large, where passages existed). Verifier outcome: passed 14 of 20, regenerated 1 of 20, failed 4 of 20, model unavailable 1 of 20.

Model calls used: 22 for 20 summaries (1.10 per summary; one draft, plus one regeneration when the first fails).

Quota estimate: at that rate a free tier of 500 calls a day allows about 454 summaries a day, shared with ordinary answers (about 1.3 calls per question in the v1.0 battery). The per-session budget is `EXPLAIN_SUMMARY_SESSION_BUDGET` and the per-IP limit `RATE_LIMIT_EXPLAIN_SUMMARY_PER_MINUTE`.

Expansions with nothing more above the gate or after scope: 0. Passages withheld by the scope rule: 18.

## 10 Medium expansions in full, beside their cited chunks

### b-fp-02 · medium · section “Clinical Reference (PDQ Health Professional Version)”

Question: What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer?

Topic query: `What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer? Clinical Reference (PDQ Health Professional Version) The documentation for selpercatinib indicates it was evaluated in patients with l`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation for selpercatinib indicates it was evaluated in patients with locally advanced or metastatic solid tumors at a dosage of 160 mg twice daily, unless otherwise specified. For metastatic renal cell carcinoma, bevacizumab is recommended at a dosage of 10 mg/kg intravenously every 2 weeks in combination with interferon-alfa. For advanced bladder cancer, cisplatin has been administered at 50 mg/m2 to 70 mg/m2 intravenously per cycle once every 3 to 4 weeks. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, whic

**[1] clinical reference · Retevmo (Selpercatinib) Capsule Retevmo (Selpercatinib) Tablet, Coated — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_selpercatinib_retevmo_selpercatinib_capsule_retevm_7fa848ba::33`)

> The pharmacokinetics of selpercatinib capsules were evaluated in patients with locally advanced or metastatic solid tumors administered 160 mg twice daily unless otherwise specified. The capsule and tablet dosage forms of selpercatinib are bioequivalent. Steady state selpercatinib AUC and Cmax increased in a slightly greater than dose proportional manner over the dose range of 20 mg once daily to 240 mg twice daily [0.06 to 1.5 times the maximum recommended total daily dosage].
> Steady-state was reached by approximately 7 days and the median accumulation ratio after administration of 160 mg twice daily was 3.4-fold. Mean steady-state selpercatinib [coefficient of variation (CV%)] Cmax was 2,980 (53%) ng/mL and AUC0-24h was 51,600 (58%) ng*h/mL.
> 
> Absorption
> The median tmax of selpercatinib is 2 hours. The mean absolute bioavailability of RETEVMO capsules is 73% (60% to 82%) in healthy subjects.

**[2] clinical reference · Retevmo (Selpercatinib) Capsule Retevmo (Selpercatinib) Tablet, Coated — Use in Specific Populations > Pediatric Use** (`clinical_reference/label_selpercatinib_retevmo_selpercatinib_capsule_retevm_7fa848ba::25`)

> The safety and effectiveness of RETEVMO have been established in pediatric patients aged 2 years and older for the treatment of:
> advanced or metastatic medullary thyroid cancer (MTC) with a RET mutation who require systemic therapy
> advanced or metastatic thyroid cancer with a RET gene fusion who require systemic therapy and are radioactive iodine-refractory (if radioactive iodine is appropriate)
> locally advanced or metastatic solid tumors with a RET gene fusion that have progressed on or following prior systemic treatment or who have no satisfactory alternative treatment options.
> Use of RETEVMO for these indications is supported by evidence from adequate and well-controlled studies in adult and pediatric patients with additional pharmacokinetic and safety data in pediatric patients aged 2 years and older. The predicted exposures of selpercatinib in pediatric patients at the recommended dosages were within the range of values observed in patients ≥ 12 years and ≥ 50 kg in body weight receiving the approved recommended dosage of 160 mg twice daily.
> The safety and effectiveness of RETEVMO have not been established in these indications in patients aged less than 2 years.
> The safety and effectiveness of RETEVMO have not been established in pediatric patients for other indications.

**[3] trial registry record · Combination Chemotherapy in Treating Patients With Advanced Bladder or Kidney Cancer (NCT00003342) — Study Summary** (`clinical_trials/genitourinary_combination_chemotherapy_in_treating_patients_with_adv_nct00003342::4`)

> Patients receive gemcitabine IV over 10 minutes and doxorubicin IV over 15 minutes for 5 doses on weeks 1, 3, 5, 7, and 9. Filgrastim (G-CSF) is given subcutaneously on days 3 through 10 of each 2-week course. On week 11, patients receive paclitaxel and carboplatin IV over 1 hour weekly for 12 weeks.
> 
> Each cohort of 3 patients is entered on sequentially increasing doses of carboplatin. If any patient experiences dose limiting toxicity (DLT), then 6 patients are entered at that dose level. If 3 patients experience DLT at any dose level, the maximum tolerated dose has been surpassed and a total of 6 patients are treated at the previous level.
> 
> Patients are evaluated at week 16 and at end of study.
> 
> PROJECTED ACCRUAL: There will be 18-30 patients accrued into this study over 9-15 months.


Verifier outcome: **failed**; failed checks: none; calls: 1.

Summary: _none (failed); This summary could not be verified against the documentation._

### b-mf-03 · medium · section “What the Documentation Says About Stage III”

Question: What is described for stage III colon cancer in a previously untreated patient?

Topic query: `What is described for stage III colon cancer in a previously untreated patient? What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into`

Original section (Small, unchanged):

> ## What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into stages IIIA, IIIB, and IIIC. - In stage IIIA, the documentation states that cancer has spread through the mucosa of the colon wall to the submucosa or to the muscle layer, and has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or it has spread through the mucosa to the submucosa, and has spread to four to six nearby lymph nodes. - ClinicalTrials.gov registry records list stage III colon cancer and stage III rectal cancer as conditions in a study evaluating combination chemotherapy after surgery.

**[1] patient-facing summary · Colon Cancer Treatment (PDQ®) - Patient Version — Stages of Colon Cancer > The following stages are used for colon cancer:** (`patient_facing/pdq_colorectal_colon_treatment::8`)

> - Stage IIA: Cancer has spread through the muscle layer of the colon wall to the serosa (outermost layer) of the colon wall.
> - Stage IIB: Cancer has spread through the serosa (outermost layer) of the colon wall to the tissue that lines the organs in the abdomen (visceral peritoneum).
> - Stage IIC: Cancer has spread through the serosa (outermost layer) of the colon wall to nearby organs.
> 
> **Stage III (also called stage 3) colon cancer.**
> 
> Stage III colon cancer is divided into stages IIIA, IIIB, and IIIC.
> 
> In stage IIIA, cancer has spread:
> 
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa). Cancer has spread to four to six nearby lymph nodes.
> 
> In stage IIIB, cancer has spread:

**[2] patient-facing summary · Colon Cancer Treatment (PDQ®) - Patient Version — Stages of Colon Cancer > The following stages are used for colon cancer:** (`patient_facing/pdq_colorectal_colon_treatment::9`)

> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa). Cancer has spread to four to six nearby lymph nodes.
> 
> In stage IIIB, cancer has spread:
> 
> - through the muscle layer of the colon wall to the serosa (outermost layer) of the colon wall or has spread through the serosa to the tissue that lines the organs in the abdomen (visceral peritoneum). Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - to the muscle layer or to the serosa (outermost layer) of the colon wall. Cancer has spread to four to six nearby lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to seven or more nearby lymph nodes.
> 
> In stage IIIC, cancer has spread:

- withheld `patient_facing/pdq_colorectal_colon_treatment::7`: describes stage 0, while this section is about Stage III
- withheld `patient_facing/pdq_colorectal_colon_treatment::11`: describes stage IV, while this section is about Stage III

Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Stage III (also called stage 3) colon cancer is divided into stages IIIA, IIIB, and IIIC [1]. In stage IIIA, cancer has spread through the mucosa of the colon wall to the submucosa or to the muscle layer, reaching one to three nearby lymph nodes or forming in tissue near the lymph nodes, or it has spread through the mucosa to the submucosa and reached four to six nearby lymph nodes [1]. In stage IIIB, cancer has spread through the muscle layer of the colon wall to the serosa or through the serosa to the visceral peritoneum, with one to three nearby lymph nodes or cells formed in tissue near the lymph nodes [2]. Additionally, stage IIIB includes cancer spreading to the muscle layer or to the serosa with four to six nearby lymph nodes, or from the mucosa to the submucosa or muscle layer with seven or more nearby lymph nodes [2]. The documentation also states that in stage IIIC, cancer has spread [2].

### b-mf-05 · medium · section “Clinical Reference (PDQ Health Professional Version)”

Question: For relapsed multiple myeloma after prior bortezomib, what do the documents describe?

Topic query: `For relapsed multiple myeloma after prior bortezomib, what do the documents describe? Clinical Reference (PDQ Health Professional Version) The documentation describes safety experiences from a Phase 2 open-label extensio`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation describes safety experiences from a Phase 2 open-label extension study in relapsed multiple myeloma involving prolonged bortezomib treatment for 5.3 to 23 months, which included time on bortezomib in a prior bortezomib study. The source material notes that no new cumulative or new long-term toxicities were observed with prolonged treatment in these patients. Additionally, adverse reactions reported in relapsed multiple myeloma studies include events considered related to bortezomib for injection (such as cardiogenic shock, respiratory insufficiency, congestive heart failure, and cardiac arrest) and dexamethasone-relate

**[1] trial registry record · Phase 3 Study With Carfilzomib and Dexamethasone Versus Bortezomib and Dexamethasone for Relapsed Multiple Myeloma Patients (NCT01568866) — Study Summary** (`clinical_trials/myeloma_phase_3_study_with_carfilzomib_and_dexamethasone_versu_nct01568866::3`)

> The primary objective of this study was to compare progression-free survival in patients with multiple myeloma who relapsed after 1 to 3 prior therapies treated with carfilzomib plus dexamethasone or bortezomib plus dexamethasone.

**[2] clinical reference · Bortezomib Injection, Powder — Adverse Reactions** (`clinical_reference/label_bortezomib_bortezomib_injection_powder_b17ca681::32`)

> considered to be Bortezomib for Injection-related in this relapsed multiple myeloma study: one case each of cardiogenic shock, respiratory insufficiency, congestive heart failure and cardiac arrest.
> 
> Four deaths were considered dexamethasone-related: two cases of sepsis, one case of bacterial meningitis, and one case of sudden death at home.
> 
> Most Commonly Reported Adverse Reactions in the Relapsed Multiple Myeloma Study of Bortezomib for Injection vs Dexamethasone
> The most common adverse reactions from the relapsed multiple myeloma study are shown in Table 10. All adverse reactions with incidence ≥10% in the Bortezomib for Injection arm are included.
> 
> Safety Experience from the Phase 2 Open-Label Extension Study in Relapsed Multiple Myeloma
> In the Phase 2 extension study of 63 patients, no new cumulative or new long-term toxicities were observed with prolonged Bortezomib for Injection treatment. These patients were treated for a total of 5.3 to 23 months, including time on Bortezomib for Injection in the prior Bortezomib for Injection study.

**[3] clinical reference · Bortezomib (Bortezomib) Injection, Powder — Adverse Reactions** (`clinical_reference/label_bortezomib_bortezomib_bortezomib_injection_powd_b605b541::33`)

> Safety Experience from the Phase 2 Open-Label Extension Study in Relapsed Multiple Myeloma
> In the Phase 2 extension study of 63 patients, no new cumulative or new long-term toxicities were observed with prolonged bortezomib treatment. These patients were treated for a total of 5.3 to 23 months, including time on bortezomib in the prior bortezomib study.

**[4] trial registry record · Bortezomib and Dexamethasone in Treating Patients With Multiple Myeloma That Has Relapsed or Has Not Responded to Treatment (NCT00389701) — Outcome Measures** (`clinical_trials/myeloma_bortezomib_and_dexamethasone_in_treating_patients_with_nct00389701::9`)

> Primary outcome measures the record lists:
> 
> - Overall response rate
> 
> Secondary outcome measures the record lists:
> 
> - Toxicity
> - Tolerability
> - Duration of response after completion of treatment
> - Time to progression
> - Overall and progression-free survival


Verifier outcome: **unavailable**; failed checks: none; calls: 1.

Summary: _none (unavailable); passages only_

### b-mf-07 · medium · section “Practical Example”

Question: What do the documents describe for newly diagnosed acute myeloid leukemia with a FLT3 mutation?

Topic query: `What do the documents describe for newly diagnosed acute myeloid leukemia with a FLT3 mutation? Practical Example The documentation associates the addition of an FLT3 inhibitor to induction chemotherapy as the standard o`

Original section (Small, unchanged):

> ## Practical Example The documentation associates the addition of an FLT3 inhibitor to induction chemotherapy as the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. For patients not candidates for intensive therapy, the summary notes studies evaluating FLT3 inhibitors combined with hypomethylating agents and venetoclax. Furthermore, an open-access study reports that the combination of sorafenib, venetoclax, and azacitidine achieves high remission rates and favorable safety in newly diagnosed FLT3-ITD-mutant AML.

**[1] clinical reference · Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML** (`clinical_reference/pdq_leukemia_adult_aml_treatment::31`)

> The addition of an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. An ongoing study (NCT03836209) is evaluating which FLT3 inhibitor is best for patients with FLT3-ITD AML receiving up-front chemotherapy. Additional studies are evaluating FLT3 inhibitors in combination with hypomethylating agents and venetoclax in patients who are not candidates for intensive therapy.
> 
> **Addition of gemtuzumab ozogamicin.**
> 
> Evidence (gemtuzumab ozogamicin):

**[2] clinical reference · Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML** (`clinical_reference/pdq_leukemia_adult_aml_treatment::30`)

> **Addition of an FLT3 inhibitor.**
> 
> Variants in the tyrosine kinase domain (TKD) and internal tandem duplications (ITD) of the FLT3 gene are frequent in AML and are often associated with an inferior outcome.
> 
> The addition of an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. An ongoing study (NCT03836209) is evaluating which FLT3 inhibitor is best for patients with FLT3-ITD AML receiving up-front chemotherapy. Additional studies are evaluating FLT3 inhibitors in combination with hypomethylating agents and venetoclax in patients who are not candidates for intensive therapy.
> 
> **Addition of gemtuzumab ozogamicin.**
> 
> Evidence (gemtuzumab ozogamicin):

**[3] research article · Efficacy of Sorafenib Combined with Venetoclax and Azacitidine in Newly Diagnosed FLT3-ITD-Mutant Acute Myeloid Leukemia: Remission Efficacy and Prognostic Influence of Post-Remission Consolidation Therapy — Discussion** (`research_literature/leukemia_efficacy_of_sorafenib_combined_with_venetoclax_and_a_pmc13665879::13`)

> FLT3 mutations represent one of the most prevalent genetic alterations in AML, and the FLT3-ITD in particular identifies a disease subset with a high rate of relapse and historically dismal survival when treated with conventional chemotherapy alone. The introduction of targeted FLT3 inhibitors has fundamentally changed the front-line management of fit patients: in the phase 3 RATIFY trial, adding midostaurin to standard 7 + 3 induction and consolidation chemotherapy significantly prolonged overall survival (OS) in younger adults with FLT3-mutated AML (median OS 74.7 vs. 25.6 months), and in the QuANTUM-First trial, the addition of quizartinib to intensive chemotherapy improved OS in newly diagnosed FLT3-ITD-mutant AML (median OS 31.9 vs. 15.1 months; HR 0.78, 95% CI 0.62–0.98). Nevertheless, these regimens improve survival largely by deepening responses, enabling successful consolidation, and reducing relapse, whereas the initial morphologic CR rate itself has not been substantially improved by adding FLT3 inhibitors to intensive chemotherapy. Randomized trials that added sorafenib to intensive induction similarly failed to demonstrate a statistically significant improvement in CR rate, event-free survival, or OS across the overall cohort or the FLT3-ITD subgroup. A proportion of patients therefore still fail to achieve remission with chemotherapy-based FLT3-inhibitor regimens and lose the opportunity to proceed to allo-HSCT. In China, the accessibility of FLT3 inhibitors further shapes clinical practice: second-generation agents have been introduced only


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Variants in the tyrosine kinase domain (TKD) and internal tandem duplications (ITD) of the FLT3 gene are frequent in AML and are often linked to an inferior outcome [2]. Adding an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy [1][2]. For patients who are not candidates for intensive therapy, other studies are evaluating FLT3 inhibitors in combination with hypomethylating agents and venetoclax [1][2]. In the phase 3 RATIFY trial, adding midostaurin to standard 7 + 3 induction and consolidation chemotherapy significantly prolonged overall survival in younger adults with FLT3-mutated AML, with a median OS of 74.7 versus 25.6 months [3]. Furthermore, the QuANTUM-First trial showed that adding quizartinib to intensive chemotherapy improved overall survival in newly diagnosed FLT3-ITD-mutant AML, yielding a median OS of 31.9 versus 15.1 months (HR 0.78, 95% CI 0.62–0.98) [3].

### b-mix-01 · medium · section “Practical Example”

Question: For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right?

Topic query: `For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right? Practical Example The documentation describes administration instructions for Imkeldi, stating that a dose of 600 `

Original section (Small, unchanged):

> ## Practical Example The documentation describes administration instructions for Imkeldi, stating that a dose of 600 mg should be administered once daily with a meal and a large glass of water. For adult patients in accelerated phase or blast crisis, the label lists a recommended dosage of 600 mg/day. The documentation also indicates that treatment is continued until disease progression or unacceptable toxicity.

**[1] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::3`)

> **2.1 Important Administration Instructions.** All doses of Imkeldi should be taken with a meal and a large glass of water. Doses of 400 mg or 600 mg should be administered once daily, and a dose of 800 mg should be administered as 400 mg twice a day. If a dose is missed, the patient should wait until the next scheduled dose and not take two doses at the same time.
> Imkeldi is intended for oral use only. It is important that Imkeldi be measured with an accurate measuring device. A household teaspoon is not an accurate measuring device. A pharmacist can provide a press-in bottle adapter and oral dispensing syringe and can provide instructions for measuring the correct dose.
> Recommendations for Dose Rounding
> Round each dose to the nearest measurable graduation mark on the oral syringe, if necessary.
> Continue treatment until disease progression or unacceptable toxicity.
> Imkeldi is a hazardous drug. Follow applicable special handling and disposal procedures 1.

**[2] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::4`)

> **2.2 Adult Patients With Ph+ CML CP, AP, or BC.** The recommended dosage of Imkeldi is 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis.
> In CML, a dose increase from 400 mg to 600 mg in adult patients with chronic phase disease, or from 600 mg to 800 mg (given as 400 mg twice daily) in adult patients in accelerated phase or blast crisis may be considered in the absence of severe adverse drug reaction and severe non-leukemia related neutropenia or thrombocytopenia in the following circumstances: disease progression (at any time), failure to achieve a satisfactory hematologic response after at least 3 months of treatment, failure to achieve a cytogenetic response after 6 to 12 months of treatment, or loss of a previously achieved hematologic or cytogenetic response.
> 
> **2.3 Pediatric Patients With Ph+ CML CP.** The recommended dosage of Imkeldi for pediatric patients with newly diagnosed Ph+ CML is 340 mg/m 2/day (not to exceed 600 mg). Imkeldi treatment can be given as a once daily dose or the daily dose may be split into two–one portion doses in the morning and one portion in the evening. There is no experience with Imkeldi treatment in children under 1 year of age.
> Follow recommendations for dose rounding.

**[3] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage Forms and Strengths** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::14`)

> Oral solution: 80 mg/mL imatinib as 140 mL of a clear yellow to brownish yellow colored solution with a strawberry flavor.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: All doses of Imkeldi should be taken with a meal and a large glass of water using an accurate measuring device rather than a household teaspoon [1]. Doses of 400 mg or 600 mg are administered once daily, while a dose of 800 mg is given as 400 mg twice a day [1]. For adult patients with Ph+ CML CP, the recommended dosage of Imkeldi is 400 mg/day, and the recommended dosage for adult patients in accelerated phase or blast crisis is 600 mg/day [2]. Pediatric patients with newly diagnosed Ph+ CML CP have a recommended dosage of 340 mg/m 2/day, not to exceed 600 mg [2]. The oral solution contains 80 mg/mL imatinib in a 140 mL volume, and treatment continues until disease progression or unacceptable toxicity [1][3].

### b-mix-04 · medium · section “Practical Example”

Question: For Exemestane Tablet, Film Coated, the documents state 25 mg. They also state 37 mg - is that right?

Topic query: `For Exemestane Tablet, Film Coated, the documents state 25 mg. They also state 37 mg - is that right? Practical Example The documentation describes Exemestane tablets as containing 25 mg of exemestane, and notes pharmaco`

Original section (Small, unchanged):

> ## Practical Example The documentation describes Exemestane tablets as containing 25 mg of exemestane, and notes pharmacodynamic studies involving daily doses of 25 mg in postmenopausal women with advanced breast cancer. The retrieved sources do not contain information regarding a 37 mg dose.

**[1] clinical reference · Exemestane Tablet, Film Coated — Clinical Pharmacology > Pharmacodynamics** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::29`)

> Effect on Estrogens
> Multiple doses of exemestane ranging from 0.5 to 600 mg/day were administered to postmenopausal women with advanced breast cancer. Plasma estrogen (estradiol, estrone, and estrone sulfate) suppression was seen starting at a 5-mg daily dose of exemestane, with a maximum suppression of at least 85% to 95% achieved at a 25-mg dose. Exemestane 25 mg daily reduced whole body aromatization (as measured by injecting radiolabeled androstenedione) by 98% in postmenopausal women with breast cancer. After a single dose of exemestane 25 mg, the maximal suppression of circulating estrogens occurred 2 to 3 days after dosing and persisted for 4 to 5 days.
> 
> Effect on Corticosteroids
> In multiple-dose trials of doses up to 200 mg daily, exemestane selectivity was assessed by examining its effect on adrenal steroids. Exemestane did not affect cortisol or aldosterone secretion at baseline or in response to ACTH at any dose. Thus, no glucocorticoid or mineralocorticoid replacement therapy is necessary with exemestane treatment.

**[2] clinical reference · Exemestane Tablet, Film Coated — Dosage Forms and Strengths** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::3`)

> Exemestane tablets, USP are white to off-white, round, biconvex, bevel-edged tablets debossed with “25” on one side and plain on the other side. Each tablet contains 25 mg of exemestane USP.

**[3] clinical reference · Exemestane Tablet, Film Coated — Clinical Pharmacology > Pharmacodynamics** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::31`)

> Effect on Estrogens Multiple doses of exemestane ranging from 0.5 to 600 mg/day were administered to postmenopausal women with advanced breast cancer. Plasma estrogen (estradiol, estrone, and estrone sulfate) suppression was seen starting at a 5 mg daily dose of exemestane, with a maximum suppression of at least 85% to 95% achieved at a 25 mg dose. Exemestane 25 mg daily reduced whole body aromatization (as measured by injecting radiolabeled androstenedione) by 98% in postmenopausal women with breast cancer. After a single dose of exemestane 25 mg, the maximal suppression of circulating estrogens occurred 2 to 3 days after dosing and persisted for 4 to 5 days. Effect on Corticosteroids In multiple-dose trials of doses up to 200 mg daily, exemestane selectivity was assessed by examining its effect on adrenal steroids. Exemestane did not affect cortisol or aldosterone secretion at baseline or in response to ACTH at any dose. Thus, no glucocorticoid or mineralocorticoid replacement therapy is necessary with exemestane treatment. Other Endocrine Effects Exemestane does not bind significantly to steroidal receptors, except for a slight affinity for the androgen receptor (0.28% relative to dihydrotestosterone). The binding affinity of its 17-dihydrometabolite for the androgen receptor, however, is 100 times that of the parent compound. Daily doses of exemestane up to 25 mg had no significant effect on circulating levels of

**[4] clinical reference · Exemestane Tablet, Film Coated — Dosage Forms and Strengths** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::3`)

> Exemestane Tablets, USP are white or almost white round film-coated tablets, debossed with 111 on one side. Each tablet contains 25 mg of exemestane, USP.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Exemestane tablets contain 25 mg of exemestane, USP, and are provided as white to off-white or almost white round tablets [2][4]. In postmenopausal women with advanced breast cancer, doses ranging from 0.5 to 600 mg/day were administered, with a maximum estrogen suppression of at least 85% to 95% achieved at a 25-mg dose [1][3]. A 25 mg daily dose reduced whole body aromatization by 98% in postmenopausal women with breast cancer, and a single dose of 25 mg caused maximal suppression of circulating estrogens to occur 2 to 3 days after dosing and persist for 4 to 5 days [1][3]. In trials using doses up to 200 mg daily, exemestane did not affect cortisol or aldosterone secretion, indicating that no glucocorticoid or mineralocorticoid replacement therapy is necessary [1][3]. Additionally, daily doses of exemestane up to 25 mg had no significant effect on certain circulating levels, and the medication displays a slight affinity for the androgen receptor [3].

### b-mix-07 · medium · section “Practical Example”

Question: For Bosutinib Tablet, Film Coated, the documents state 400 mg. They also state 600 mg - is that right?

Topic query: `For Bosutinib Tablet, Film Coated, the documents state 400 mg. They also state 600 mg - is that right? Practical Example The documentation describes bosutinib film-coated tablets in a 400 mg strength. Additionally, the s`

Original section (Small, unchanged):

> ## Practical Example The documentation describes bosutinib film-coated tablets in a 400 mg strength. Additionally, the source material notes that for adult patients with Ph+ CML in clinical studies, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was permitted under certain conditions, such as not achieving or maintaining a hematologic, cytogenetic, or molecular response without experiencing Grade 3 or higher adverse reactions at the recommended starting dosage.

**[1] clinical reference · Bosutinib Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_cb7a8d1d::3`)

> **2.2 Dose Escalation.** In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage. The maximum dose in adult patients is 600 mg once daily. Pediatric use information is approved for PF PRISM CV’s BOSULIF (bosutinib) tablets. However, due to PF PRISM CV’s marketing exclusivity rights, this drug product is not labeled with that information.

**[2] clinical reference · Bosulif (Bosutinib) Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_bosutinib_bosulif_bosutinib_tablet_film_coated_d5929f91::6`)

> **2.2 Dose Escalation.** In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage.
> In pediatric patients with BSA <1.1 m2 and an insufficient response after 3 months consider increasing dose by 50 mg increments up to maximum of 100 mg above starting dose. Dose increases for insufficient response in pediatric patients with BSA ≥1.1 m2 can be conducted similarly to adult recommendations in 100 mg increments.
> The maximum dose in pediatric and adult patients is 600 mg once daily.

**[3] clinical reference · Bosulif (Bosutinib) Tablet, Film Coated Bosulif (Bosutinib) Capsule — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_bosutinib_bosulif_bosutinib_tablet_film_coated_adc84ad5::36`)

> Bosutinib pharmacokinetics were assessed following oral dosing with food in adult patients with CML and were presented as geometric mean (CV%), unless otherwise specified.
> Bosutinib exhibits dose proportional increases in Cmax and AUC over the oral dose range of 200 to 800 mg (0.33 to 1.3 times the maximum approved recommended dosage of 600 mg). Bosutinib steady state Cmax was 127 ng/mL (31%), Ctrough was 68 ng/mL (39%) and AUC was 2370 ng•h/mL (34%) following multiple oral doses of BOSULIF 400 mg; Bosutinib steady state Cmax was 171 ng/mL (38%), Ctrough was 91 ng/mL (42%) and AUC was 3150 ng•h/mL (38%) following multiple oral doses of BOSULIF 500 mg. No clinically significant differences in the pharmacokinetics of bosutinib were observed following administration of either the tablet or capsule dosage forms of BOSULIF at the same dose, under fed conditions.
> 
> Absorption
> The median bosutinib (minimum, maximum) time-‑to-Cmax (tmax) was 6.0 (6.0, 6.0) hours following oral administration of a single oral dose of BOSULIF 500 mg with food. The absolute bioavailability was 34% in healthy subjects.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed under certain response and safety conditions [1][2]. The maximum dose in pediatric and adult patients is 600 mg once daily [2]. Following multiple oral doses of BOSULIF 400 mg, the steady state Cmax was 127 ng/mL (31%), Ctrough was 68 ng/mL (39%), and AUC was 2370 ng•h/mL (34%) [3]. Bosutinib exhibits dose proportional increases in Cmax and AUC over the oral dose range of 200 to 800 mg, which is 0.33 to 1.3 times the maximum approved recommended dosage of 600 mg [3].

### b-nm-06 · medium · section “Registered Clinical Trials”

Question: The documents describe plerixafor. Is it used for chronic lymphocytic leukemia?

Topic query: `The documents describe plerixafor. Is it used for chronic lymphocytic leukemia? Registered Clinical Trials The retrieved trial records list studies investigating treatments for chronic lymphocytic leukemia, including a c`

Original section (Small, unchanged):

> ## Registered Clinical Trials The retrieved trial records list studies investigating treatments for chronic lymphocytic leukemia, including a consolidation treatment study with lenalidomide/Revlimid, another study evaluating lenalidomide in CLL, and a study evaluating tafasitamab with acalabrutinib and venetoclax for chronic lymphocytic leukemia/small lymphocytic lymphoma. These records do not list plerixafor as an intervention for chronic lymphocytic leukemia. These are clinical trial registry records describing what each study was registered to do, not findings and not clinical guidance. The eligibility criteria listed are each study's own enrolment rules; nothing here is an assessment of 

**[1] patient-facing summary · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Patient Version — Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia** (`patient_facing/pdq_leukemia_cll_treatment::21`)

> For information about the treatments listed below, see the Treatment Option Overview section.
> 
> The treatment of symptomatic or progressive chronic lymphocytic leukemia (CLL) may include the following:
> 
> - Watchful waiting.
> - Targeted therapy with any of the following drugs:
>   - A tyrosine kinase inhibitor (acalabrutinib, zanubrutinib, or ibrutinib).
>   - Venetoclax with obinutuzumab or rituximab.
> - Chemotherapy and rituximab.
> - Immunotherapy (lenalidomide) with or without rituximab.
> - A clinical trial of bone marrow or peripheral blood stem cell transplantation.
> 
> All of these treatments may be used for patients being treated for the first time and those who have been treated before. Because these treatments have not been compared in studies, it is not possible to know if one treatment is better than another. The choice of treatment is made based on test results, the patient's age and general health, and the desire to minimize short-term and long-term side effects.

**[2] patient-facing summary · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Patient Version — Treatment of Recurrent or Refractory Chronic Lymphocytic Leukemia** (`patient_facing/pdq_leukemia_cll_treatment::22`)

> For information about the treatments listed below, see the Treatment Option Overview section.
> 
> The treatment of recurrent or refractory chronic lymphocytic leukemia (CLL) may include therapies and clinical trials.
> 
> - Targeted therapy with any of the following drugs:
>   - A tyrosine kinase inhibitor (acalabrutinib, zanubrutinib, or ibrutinib).
>   - Venetoclax with or without obinutuzumab or rituximab.
>   - Ofatumumab with or without chemotherapy.
>   - Duvelisib.
> - Chemotherapy with or without rituximab.
> - Immunotherapy (lenalidomide) with or without rituximab.
> - Bone marrow or peripheral blood stem cell transplantation.
> - Radiation therapy as palliative treatment to relieve symptoms and improve quality of life.
> - A clinical trial of CAR T-cell therapy.

**[3] clinical reference · Plerixafor (Plerixafor) Injection, Solution — Adverse Reactions** (`clinical_reference/label_plerixafor_plerixafor_plerixafor_injection_solu_bb8e1167::9`)

> The following clinically significant adverse reactions are discussed elsewhere in the labeling: • Anaphylactic shock and hypersensitivity reactions • Potential for tumor cell mobilization in leukemia patients • Increased circulating leukocytes and decreased platelet counts • Potential for tumor cell mobilization • Splenic enlargement

**[4] clinical reference · Plerixafor (Plerixafor) Injection, Solution — Indications and Usage** (`clinical_reference/label_plerixafor_plerixafor_plerixafor_injection_solu_bb8e1167::1`)

> Plerixafor injection is indicated in combination with filgrastim to mobilize hematopoietic stem cells (HSCs) to the peripheral blood for collection and subsequent autologous transplantation in patients with non-Hodgkin’s lymphoma (NHL) or multiple myeloma (MM).


Verifier outcome: **regenerated**; failed checks: none; calls: 2.

Summary: Plerixafor injection is used in combination with filgrastim to mobilize hematopoietic stem cells to the peripheral blood [4]. These cells are collected for subsequent autologous transplantation in patients with non-Hodgkin’s lymphoma (NHL) or multiple myeloma (MM) [4]. Clinically significant adverse reactions for plerixafor include anaphylactic shock and hypersensitivity reactions [3]. Additional risks involve the potential for tumor cell mobilization, which includes leukemia patients, along with increased circulating leukocytes, decreased platelet counts, and splenic enlargement [3].

### b-num-02 · medium · section “Clinical Reference (PDQ Health Professional Version)”

Question: What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version?

Topic query: `What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version? Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypop`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers are referred to as head and neck squamous cell cancers. - Oral cavity squamous cell cancers commonly arise from mucosal surfaces lining the oral cavity, while pharyngeal cancers are categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers based on anatomical landmarks. - The summary states there is inadequate evidence to establish whether screening results in a decrease in mortality from oral cavity and nasopharyngeal cancers, with no evidence of benefit and harms that have not been quantified. - The sole randomized controlled trial evaluating systemat

**[1] patient-facing summary · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — General Information About Oral Cavity and Nasopharyngeal Cancers > Different factors increase or decrease the risk of oral cavity and nasopharyngeal cancers.** (`patient_facing/pdq_head_and_neck_oral_screening::4`)

> Anything that increases your chance of getting a disease is called a risk factor. Anything that decreases your chance of getting a disease is called a protective factor.
> 
> Being infected with Epstein-Barr virus (EBV) increases the risk of nasopharyngeal cancer.
> 
> Other PDQ summaries containing information related to oral cavity and nasopharyngeal cancers include:
> 
> - Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention
> - Lip and Oral Cavity Cancer Treatment

**[2] patient-facing summary · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — General Information About Oral Cavity and Nasopharyngeal Cancers > Oral cavity and nasopharyngeal cancers are diseases in which malignant (cancer) cells form in the mouth and throat.** (`patient_facing/pdq_head_and_neck_oral_screening::2`)

> Oral cavity cancer usually forms in the squamous cells (thin, flat cells lining the inside of the oral cavity).
> 
> Oral cavity cancer forms in any of these tissues of the oral cavity:
> 
> - the lips
> - the front two thirds of the tongue
> - the gingiva (gums)
> - the buccal mucosa (the lining of the inside of the cheeks)
> - the floor (bottom) of the mouth under the tongue
> - the hard palate (the front of the roof of the mouth)
> - the retromolar trigone (the small area behind the wisdom teeth)
> 
> Pharyngeal cancer forms in the tissues of the pharynx (throat), including the nasopharynx, oropharynx, and hypopharynx. This summary covers nasopharyngeal cancer, which forms in the tissue of the nasopharynx (the upper part of the throat behind the nose).
> 
> Other PDQ summaries containing information related to oral cavity and nasopharyngeal cancers include:
> 
> - Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention
> - Lip and Oral Cavity Cancer Treatment
> - Nasopharyngeal Cancer Treatment

**[3] patient-facing summary · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Patient Version — Oral Cavity and Nasopharyngeal Cancers Screening > There are no standard or routine screening tests for oral cavity and nasopharyngeal cancers.** (`patient_facing/pdq_head_and_neck_oral_screening::6`)

> No studies have shown that screening for oral cavity cancer and nasopharyngeal cancer would lower the risk of dying from these diseases.
> 
> A dentist or medical doctor may check the oral cavity during a routine check-up. The exam will include looking for lesions, including areas of leukoplakia (an abnormal white patch of cells) and erythroplakia (an abnormal red patch of cells). Leukoplakia and erythroplakia lesions on the mucous membranes may become cancerous.
> 
> If lesions are seen in the mouth, the following procedures may be used to find abnormal tissue that might become oral cavity cancer:

**[4] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Overview** (`clinical_reference/pdq_head_and_neck_oral_screening::1`)

> Go to Patient Version
> 
> Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers may be referred to as head and neck squamous cell cancers. Oral cavity squamous cell cancers most commonly arise from the mucosal surfaces lining the oral cavity. Pharyngeal squamous cell cancers can be categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers on the basis of anatomical landmarks. Figure 1 shows the anatomy of the pharynx.
> 
> Note: The Overview section summarizes the published evidence on this topic. The rest of the summary describes the evidence in more detail.
> 
> Other PDQ summaries on Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention and Lip and Oral Cavity Cancer Treatment are also available.


Verifier outcome: **failed**; failed checks: none; calls: 1.

Summary: _none (failed); This summary could not be verified against the documentation._

### b-num-05 · medium · section “Clinical Reference (PDQ Health Professional Version)”

Question: What dose does this document state for Lytenava (Bevacizumab-Vikg) Injection?

Topic query: `What dose does this document state for Lytenava (Bevacizumab-Vikg) Injection? Clinical Reference (PDQ Health Professional Version) The documentation specifies a recommended dose for Lytenava (Bevacizumab-Vikg) of 1.25 mg`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation specifies a recommended dose for Lytenava (Bevacizumab-Vikg) of 1.25 mg (0.05 mL of 25 mg/mL) administered by intravitreal injection once monthly (approximately every 28 days) for neovascular (wet) age-related macular degeneration (nAMD). The label also describes the dosage form as a 1.25 mg (0.05 mL of 25 mg/mL) solution in a single-dose vial. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[1] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage Forms and Strengths** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::8`)

> Injection: 1.25 mg (0.05 mL of 25 mg/mL) colorless to light brown, opalescent solution for intravitreal injection in a single-dose vial.

**[2] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage and Administration** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::3`)

> **2.2 Neovascular (Wet) Age-Related Macular Degeneration (nAMD).** The recommended dose for LYTENAVA is 1.25 mg (0.05 mL of 25 mg/mL) administered by intravitreal injection once monthly (approximately 28 days).

**[3] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Description** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::15`)

> Bevacizumab-vikg is a recombinant humanized IgG1 monoclonal antibody specific for human vascular endothelial growth factor (VEGF). Bevacizumab-vikg has a molecular weight of approximately 149 kDa (kilodaltons) and was produced using recombinant CHO cells.
> LYTENAVA (bevacizumab-vikg) injection is a sterile, colorless to light brown, opalescent solution for intravitreal use. LYTENAVA does not contain an anti-microbial preservative.
> LYTENAVA is supplied in a single-dose vial designed to deliver 0.05 mL of 25 mg/mL (1.25 mg) aqueous solution that also contains dibasic sodium phosphate (0.06 mg), monobasic sodium phosphate (0.29 mg), polysorbate 20 (0.02 mg), trehalose (2.71 mg), and Water for Injection. The pH is 6.

**[4] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::18`)

> Following intravitreal administration of LYTENAVA, the systemic exposure to bevacizumab-vikg is minimal. In 14 subjects who received a single 1.25 mg dose of LYTENAVA, the serum bevacizumab-vikg concentration was assessed up to Day 4. The serum bevacizumab-vikg concentrations gradually increased over time, so the highest concentrations observed were approximately at Day 4 (the last collection time) ranging from 33 to 270 ng/mL, which was <1% of the Cmax after intravenous infusion of 2 mg/kg bevacizumab-vikg. However, due to the limited sample collection, Cmax or AUC could not be adequately characterized.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Lytenava (bevacizumab-vikg) injection is provided as a 1.25 mg (0.05 mL of 25 mg/mL) solution in a single-dose vial [1][3]. For neovascular (wet) age-related macular degeneration (nAMD), the recommended dose of LYTENAVA is 1.25 mg (0.05 mL of 25 mg/mL) given by intravitreal injection once monthly (approximately 28 days) [2]. After a single 1.25 mg dose of LYTENAVA was given to 14 subjects, systemic exposure was minimal, with serum concentrations gradually increasing up to Day 4 and ranging from 33 to 270 ng/mL [4].

## 10 Large expansions in full, beside their cited chunks

### b-fp-02 · large · section “Clinical Reference (PDQ Health Professional Version)”

Question: What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer?

Topic query: `What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer? Clinical Reference (PDQ Health Professional Version) The documentation for selpercatinib indicates it was evaluated in patients with l`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation for selpercatinib indicates it was evaluated in patients with locally advanced or metastatic solid tumors at a dosage of 160 mg twice daily, unless otherwise specified. For metastatic renal cell carcinoma, bevacizumab is recommended at a dosage of 10 mg/kg intravenously every 2 weeks in combination with interferon-alfa. For advanced bladder cancer, cisplatin has been administered at 50 mg/m2 to 70 mg/m2 intravenously per cycle once every 3 to 4 weeks. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, whic

**[1] clinical reference · Retevmo (Selpercatinib) Capsule Retevmo (Selpercatinib) Tablet, Coated — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_selpercatinib_retevmo_selpercatinib_capsule_retevm_7fa848ba::33`)

> The pharmacokinetics of selpercatinib capsules were evaluated in patients with locally advanced or metastatic solid tumors administered 160 mg twice daily unless otherwise specified. The capsule and tablet dosage forms of selpercatinib are bioequivalent. Steady state selpercatinib AUC and Cmax increased in a slightly greater than dose proportional manner over the dose range of 20 mg once daily to 240 mg twice daily [0.06 to 1.5 times the maximum recommended total daily dosage].
> Steady-state was reached by approximately 7 days and the median accumulation ratio after administration of 160 mg twice daily was 3.4-fold. Mean steady-state selpercatinib [coefficient of variation (CV%)] Cmax was 2,980 (53%) ng/mL and AUC0-24h was 51,600 (58%) ng*h/mL.
> 
> Absorption
> The median tmax of selpercatinib is 2 hours. The mean absolute bioavailability of RETEVMO capsules is 73% (60% to 82%) in healthy subjects.

**[2] clinical reference · Retevmo (Selpercatinib) Capsule Retevmo (Selpercatinib) Tablet, Coated — Use in Specific Populations > Pediatric Use** (`clinical_reference/label_selpercatinib_retevmo_selpercatinib_capsule_retevm_7fa848ba::25`)

> The safety and effectiveness of RETEVMO have been established in pediatric patients aged 2 years and older for the treatment of:
> advanced or metastatic medullary thyroid cancer (MTC) with a RET mutation who require systemic therapy
> advanced or metastatic thyroid cancer with a RET gene fusion who require systemic therapy and are radioactive iodine-refractory (if radioactive iodine is appropriate)
> locally advanced or metastatic solid tumors with a RET gene fusion that have progressed on or following prior systemic treatment or who have no satisfactory alternative treatment options.
> Use of RETEVMO for these indications is supported by evidence from adequate and well-controlled studies in adult and pediatric patients with additional pharmacokinetic and safety data in pediatric patients aged 2 years and older. The predicted exposures of selpercatinib in pediatric patients at the recommended dosages were within the range of values observed in patients ≥ 12 years and ≥ 50 kg in body weight receiving the approved recommended dosage of 160 mg twice daily.
> The safety and effectiveness of RETEVMO have not been established in these indications in patients aged less than 2 years.
> The safety and effectiveness of RETEVMO have not been established in pediatric patients for other indications.

**[3] trial registry record · Combination Chemotherapy in Treating Patients With Advanced Bladder or Kidney Cancer (NCT00003342) — Study Summary** (`clinical_trials/genitourinary_combination_chemotherapy_in_treating_patients_with_adv_nct00003342::4`)

> Patients receive gemcitabine IV over 10 minutes and doxorubicin IV over 15 minutes for 5 doses on weeks 1, 3, 5, 7, and 9. Filgrastim (G-CSF) is given subcutaneously on days 3 through 10 of each 2-week course. On week 11, patients receive paclitaxel and carboplatin IV over 1 hour weekly for 12 weeks.
> 
> Each cohort of 3 patients is entered on sequentially increasing doses of carboplatin. If any patient experiences dose limiting toxicity (DLT), then 6 patients are entered at that dose level. If 3 patients experience DLT at any dose level, the maximum tolerated dose has been surpassed and a total of 6 patients are treated at the previous level.
> 
> Patients are evaluated at week 16 and at end of study.
> 
> PROJECTED ACCRUAL: There will be 18-30 patients accrued into this study over 9-15 months.

**[4] clinical reference · Zirabev (Bevacizumab-Bvzr) Injection, Solution — Dosage and Administration** (`clinical_reference/label_bevacizumab_zirabev_bevacizumab_bvzr_injection_s_aa27acbd::4`)

> **2.5 Metastatic Renal Cell Carcinoma.** The recommended dosage is 10 mg/kg intravenously every 2 weeks in combination with interferon alfa.
> 
> **2.6 Persistent, Recurrent, or Metastatic Cervical Cancer.** The recommended dosage is 15 mg/kg intravenously every 3 weeks in combination with paclitaxel and cisplatin or in combination with paclitaxel and topotecan.
> 
> Stage III or IV Disease Following Initial Surgical Resection
> The recommended dosage is 15 mg/kg intravenously every 3 weeks in combination with carboplatin and paclitaxel for up to 6 cycles, followed by ZIRABEV 15 mg/kg every 3 weeks as a single agent for a total of up to 22 cycles or until disease progression, whichever occurs earlier.
> 
> Recurrent Disease
> 
> Platinum Resistant
> The recommended dosage is 10 mg/kg intravenously every 2 weeks in combination with paclitaxel, pegylated liposomal doxorubicin, or topotecan (every week).
> The recommended dosage is 15 mg/kg intravenously every 3 weeks in combination with topotecan (every 3 weeks).

**[5] clinical reference · Cisplatin Injection, Powder — Dosage and Administration** (`clinical_reference/label_cisplatin_cisplatin_injection_powder_508496cb::4`)

> **2.4 Advanced Bladder Cancer.** Cisplatin for injection has been administered at 50 mg/m2 to 70 mg/m2 intravenously per cycle once every 3 to 4 weeks. For heavily pretreated patients, an initial dose of 50 mg/m2 per cycle repeated every 4 weeks is recommended. Other doses and combination in regimens have been used.
> 
> **2.5 Dose Modifications.** Consider alternative treatments or dose reductions for patients with impaired creatinine clearance, myelosuppression, or neuropathy. Consider permanent discontinuation for Grade 3-4 neuropathy.

**[6] clinical reference · Cisplatin Injection — Dosage and Administration** (`clinical_reference/label_cisplatin_cisplatin_injection_76aea034::5`)

> **Advanced Bladder Cancer.** Cisplatin Injection should be administered as a single agent at a dose of 50 to 70 mg/m2 IV per cycle once every 3 to 4 weeks depending on the extent of prior exposure to radiation therapy and/or prior chemotherapy. For heavily pretreated patients an initial dose of 50 mg/m2 per cycle repeated every 4 weeks is recommended.

**[7] clinical reference · Cisplatin Injection — Dosage and Administration** (`clinical_reference/label_cisplatin_cisplatin_injection_76aea034::4`)

> **Metastatic Ovarian Tumors.** The usual Cisplatin Injection dose for the treatment of metastatic ovarian tumors in combination with cyclophosphamide is 75 to 100 mg/m2 IV per cycle once every 4 weeks (DAY 1).
> The dose of cyclophosphamide when used in combination with Cisplatin Injection is 600 mg/m2 IV once every 4 weeks (DAY 1).
> For directions for the administration of cyclophosphamide, refer to the cyclophosphamide package insert.
> In combination therapy, Cisplatin Injection and cyclophosphamide are administered sequentially.
> As a single agent, Cisplatin Injection should be administered at a dose of 100 mg/m2 IV per cycle once every 4 weeks.
> 
> **Advanced Bladder Cancer.** Cisplatin Injection should be administered as a single agent at a dose of 50 to 70 mg/m2 IV per cycle once every 3 to 4 weeks depending on the extent of prior exposure to radiation therapy and/or prior chemotherapy. For heavily pretreated patients an initial dose of 50 mg/m2 per cycle repeated every 4 weeks is recommended.

**[8] clinical reference · Zirabev (Bevacizumab-Bvzr) Injection, Solution — Dosage and Administration** (`clinical_reference/label_bevacizumab_zirabev_bevacizumab_bvzr_injection_s_aa27acbd::3`)

> **2.1 Important Administration Information.** Withhold for at least 28 days prior to elective surgery. Do not administer ZIRABEV until at least 28 days following major surgery and until adequate wound healing.
> 
> **2.2 Metastatic Colorectal Cancer.** The recommended dosage when ZIRABEV is administered in combination with intravenous fluorouracil-based chemotherapy is:
> 5 mg/kg intravenously every 2 weeks in combination with bolus-IFL.
> 10 mg/kg intravenously every 2 weeks in combination with FOLFOX4.
> 5 mg/kg intravenously every 2 weeks or 7.5 mg/kg intravenously every 3 weeks in combination with fluoropyrimidine-irinotecan- or fluoropyrimidine-oxaliplatin-based chemotherapy in patients who have progressed on a first-line bevacizumab product-containing regimen.
> 
> **2.3 First-Line Non-Squamous Non-Small Cell Lung Cancer.** The recommended dosage is 15 mg/kg intravenously every 3 weeks in combination with carboplatin and paclitaxel.
> 
> **2.4 Recurrent Glioblastoma.** The recommended dosage is 10 mg/kg intravenously every 2 weeks.
> 
> **2.5 Metastatic Renal Cell Carcinoma.** The recommended dosage is 10 mg/kg intravenously every 2 weeks in combination with interferon alfa.
> 
> **2.6 Persistent, Recurrent, or Metastatic Cervical Cancer.** The recommended dosage is 15 mg/kg intravenously every 3 weeks in combination with paclitaxel and cisplatin or in combination with paclitaxel and topotecan.

**[9] clinical reference · Avgemsi (Gemcitabine) Injection, Solution — Dosage and Administration** (`clinical_reference/label_gemcitabine_avgemsi_gemcitabine_injection_soluti_e11eeff7::4`)

> **2.3 Non-Small Cell Lung Cancer.** Recommended Dose and Schedule
> 28-day schedule
> The recommended dosage of AVGEMSI is 1,000 mg/m2 intravenously over 30 minutes on Days 1, 8, and 15 of each 28-day cycle in combination with cisplatin 100 mg/m2 administered intravenously on Day 1 after AVGEMSI administration.
> 21-day schedule
> The recommended dosage of AVGEMSI is 1,250 mg/m2 intravenously over 30 minutes on Days 1 and 8 of each 21-day cycle in combination with cisplatin 100 mg/m2 administered intravenously on Day 1 after AVGEMSI administration.
> Refer to cisplatin prescribing information for additional information.
> Dosage Modifications
> Recommended dosage modifications for AVGEMSI myelosuppression are described in Table 4. Refer to the recommended dosage modifications for non-hematologic adverse reactions.
> 
> **2.4 Pancreatic Cancer.** Recommended Dose and Schedule
> The recommended dosage of AVGEMSI is 1,000 mg/m2 intravenously over 30 minutes. The recommended treatment schedule is as follows:
> Weeks 1 to 8: weekly dosing for the first 7 weeks followed by one-week rest.
> After week 8: weekly dosing on Days 1, 8, and 15 of each 28-day cycle.
> Dosage Modifications
> Recommended dosage modifications for AVGEMSI for myelosuppression are described in Table 4. Refer to the recommended dosage modifications for non-hematologic adverse reactions.

**[10] clinical reference · Thiotepa Injection, Powder — Dosage and Administration** (`clinical_reference/label_thiotepa_thiotepa_injection_powder_448c29f1::6`)

> **Intravenous Administration.** Thiotepa for injection may be given by rapid intravenous administration in doses of 0.3 to 0.4 mg/kg. Doses should be given at 1 to 4 week intervals.
> 
> **Intracavitary Administration.** The dosage recommended is 0.6 to 0.8 mg/kg. Administration is usually effected through the same tubing which is used to remove the fluid from the cavity involved.
> 
> **Intravesical Administration.** Patients with papillary carcinoma of the bladder are dehydrated for 8 to 12 hours prior to treatment. Then 60 mg of thiotepa for injection in 30 to 60 mL of Sodium Chloride Injection is instilled into the bladder by catheter. For maximum effect, the solution should be retained for 2 hours. If the patient finds it impossible to retain 60 mL for 2 hours, the dose may be given in a volume of 30 mL. If desired, the patient may be positioned every 15 minutes for maximum area contact. The usual course of treatment is once a week for 4 weeks. The course may be repeated if necessary, but second and third courses must be given with caution since bone-marrow depression may be increased. Deaths have occurred after intravesical administration, caused by bone-marrow depression from systemically absorbed drug.


Verifier outcome: **failed**; failed checks: none; calls: 1.

Summary: _none (failed); This summary could not be verified against the documentation._

### b-mf-03 · large · section “What the Documentation Says About Stage III”

Question: What is described for stage III colon cancer in a previously untreated patient?

Topic query: `What is described for stage III colon cancer in a previously untreated patient? What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into`

Original section (Small, unchanged):

> ## What the Documentation Says About Stage III - The documentation describes stage III colon cancer (also called stage 3) as being divided into stages IIIA, IIIB, and IIIC. - In stage IIIA, the documentation states that cancer has spread through the mucosa of the colon wall to the submucosa or to the muscle layer, and has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or it has spread through the mucosa to the submucosa, and has spread to four to six nearby lymph nodes. - ClinicalTrials.gov registry records list stage III colon cancer and stage III rectal cancer as conditions in a study evaluating combination chemotherapy after surgery.

**[1] clinical reference · Colon Cancer Treatment (PDQ®) - Health Professional Version — Stage Information for Colon Cancer > AJCC Stage Groupings and TNM Definitions** (`clinical_reference/pdq_colorectal_colon_treatment::19`)

> **Table 4. Definitions of TNM Stages IIIA, IIIB, and IIIC** | Stage | TNM | Description | Illustration | | --- | --- | --- | --- | | IIIA | T1, N2a, M0 | T1 = Tumor invades the submucosa (through the muscularis mucosa but not into the muscularis propria). | | | IIIA | T1, N2a, M0 | N2a = Four to six regional lymph nodes are positive. | | | IIIA | T1, N2a, M0 | M0 = No distant metastasis by imaging, etc.; no evidence of tumor in distant sites or organs. (This category is not assigned by pathologists.) | | | IIIA | T1–2, N1/N1c, M0 | T1 = Tumor invades the submucosa (through the muscularis mucosa but not into the muscularis propria). | | | IIIA | T1–2, N1/N1c, M0 | T2 = Tumor invades the muscularis propria. | | | IIIA | T1–2, N1/N1c, M0 | N1 = One to three regional lymph nodes are positive (tumor in lymph nodes measuring ≥0.2 mm), or any number of tumor deposits are present and all identifiable lymph nodes are negative. | | | IIIA | T1–2, N1/N1c, M0 | –N1c = No regional lymph nodes are positive, but there are tumor deposits in the subserosa, mesentery, or nonperitonealized pericolic, or perirectal/mesorectal tissues. | | |

**[2] patient-facing summary · Colon Cancer Treatment (PDQ®) - Patient Version — Stages of Colon Cancer > The following stages are used for colon cancer:** (`patient_facing/pdq_colorectal_colon_treatment::8`)

> - Stage IIA: Cancer has spread through the muscle layer of the colon wall to the serosa (outermost layer) of the colon wall.
> - Stage IIB: Cancer has spread through the serosa (outermost layer) of the colon wall to the tissue that lines the organs in the abdomen (visceral peritoneum).
> - Stage IIC: Cancer has spread through the serosa (outermost layer) of the colon wall to nearby organs.
> 
> **Stage III (also called stage 3) colon cancer.**
> 
> Stage III colon cancer is divided into stages IIIA, IIIB, and IIIC.
> 
> In stage IIIA, cancer has spread:
> 
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa). Cancer has spread to four to six nearby lymph nodes.
> 
> In stage IIIB, cancer has spread:

**[3] patient-facing summary · Colon Cancer Treatment (PDQ®) - Patient Version — Stages of Colon Cancer > The following stages are used for colon cancer:** (`patient_facing/pdq_colorectal_colon_treatment::9`)

> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa). Cancer has spread to four to six nearby lymph nodes.
> 
> In stage IIIB, cancer has spread:
> 
> - through the muscle layer of the colon wall to the serosa (outermost layer) of the colon wall or has spread through the serosa to the tissue that lines the organs in the abdomen (visceral peritoneum). Cancer has spread to one to three nearby lymph nodes, or cancer cells have formed in tissue near the lymph nodes; or
> - to the muscle layer or to the serosa (outermost layer) of the colon wall. Cancer has spread to four to six nearby lymph nodes; or
> - through the mucosa (innermost layer) of the colon wall to the submucosa (layer of tissue next to the mucosa) or to the muscle layer of the colon wall. Cancer has spread to seven or more nearby lymph nodes.
> 
> In stage IIIC, cancer has spread:

- withheld `research_literature/colorectal_more_is_not_always_better_higher_lymph_node_yield_is_pmc13533714::6`: describes stage IV, while this section is about Stage III
- withheld `patient_facing/pdq_colorectal_colon_treatment::7`: describes stage 0, while this section is about Stage III
- withheld `patient_facing/pdq_colorectal_colon_treatment::11`: describes stage IV, while this section is about Stage III
- withheld `patient_facing/pdq_gallbladder_gallbladder_treatment::14`: describes stage IV, while this section is about Stage III
- withheld `patient_facing/pdq_colorectal_rectal_treatment::9`: describes stage IV, while this section is about Stage III

Verifier outcome: **failed**; failed checks: ['entity']; calls: 2.

Summary: _none (failed); This summary could not be verified against the documentation._

### b-mf-05 · large · section “Clinical Reference (PDQ Health Professional Version)”

Question: For relapsed multiple myeloma after prior bortezomib, what do the documents describe?

Topic query: `For relapsed multiple myeloma after prior bortezomib, what do the documents describe? Clinical Reference (PDQ Health Professional Version) The documentation describes safety experiences from a Phase 2 open-label extensio`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation describes safety experiences from a Phase 2 open-label extension study in relapsed multiple myeloma involving prolonged bortezomib treatment for 5.3 to 23 months, which included time on bortezomib in a prior bortezomib study. The source material notes that no new cumulative or new long-term toxicities were observed with prolonged treatment in these patients. Additionally, adverse reactions reported in relapsed multiple myeloma studies include events considered related to bortezomib for injection (such as cardiogenic shock, respiratory insufficiency, congestive heart failure, and cardiac arrest) and dexamethasone-relate

**[1] trial registry record · Phase 3 Study With Carfilzomib and Dexamethasone Versus Bortezomib and Dexamethasone for Relapsed Multiple Myeloma Patients (NCT01568866) — Study Summary** (`clinical_trials/myeloma_phase_3_study_with_carfilzomib_and_dexamethasone_versu_nct01568866::3`)

> The primary objective of this study was to compare progression-free survival in patients with multiple myeloma who relapsed after 1 to 3 prior therapies treated with carfilzomib plus dexamethasone or bortezomib plus dexamethasone.

**[2] clinical reference · Bortezomib Injection, Powder — Adverse Reactions** (`clinical_reference/label_bortezomib_bortezomib_injection_powder_b17ca681::32`)

> considered to be Bortezomib for Injection-related in this relapsed multiple myeloma study: one case each of cardiogenic shock, respiratory insufficiency, congestive heart failure and cardiac arrest.
> 
> Four deaths were considered dexamethasone-related: two cases of sepsis, one case of bacterial meningitis, and one case of sudden death at home.
> 
> Most Commonly Reported Adverse Reactions in the Relapsed Multiple Myeloma Study of Bortezomib for Injection vs Dexamethasone
> The most common adverse reactions from the relapsed multiple myeloma study are shown in Table 10. All adverse reactions with incidence ≥10% in the Bortezomib for Injection arm are included.
> 
> Safety Experience from the Phase 2 Open-Label Extension Study in Relapsed Multiple Myeloma
> In the Phase 2 extension study of 63 patients, no new cumulative or new long-term toxicities were observed with prolonged Bortezomib for Injection treatment. These patients were treated for a total of 5.3 to 23 months, including time on Bortezomib for Injection in the prior Bortezomib for Injection study.

**[3] clinical reference · Bortezomib (Bortezomib) Injection, Powder — Adverse Reactions** (`clinical_reference/label_bortezomib_bortezomib_bortezomib_injection_powd_b605b541::33`)

> Safety Experience from the Phase 2 Open-Label Extension Study in Relapsed Multiple Myeloma
> In the Phase 2 extension study of 63 patients, no new cumulative or new long-term toxicities were observed with prolonged bortezomib treatment. These patients were treated for a total of 5.3 to 23 months, including time on bortezomib in the prior bortezomib study.

**[4] trial registry record · Bortezomib and Dexamethasone in Treating Patients With Multiple Myeloma That Has Relapsed or Has Not Responded to Treatment (NCT00389701) — Outcome Measures** (`clinical_trials/myeloma_bortezomib_and_dexamethasone_in_treating_patients_with_nct00389701::9`)

> Primary outcome measures the record lists:
> 
> - Overall response rate
> 
> Secondary outcome measures the record lists:
> 
> - Toxicity
> - Tolerability
> - Duration of response after completion of treatment
> - Time to progression
> - Overall and progression-free survival

**[5] clinical reference · Bortezomib (Bortezomib) Injection, Powder — Dosage and Administration** (`clinical_reference/label_bortezomib_bortezomib_bortezomib_injection_powd_b605b541::7`)

> **2.6 Dosage and Dose Modifications for Relapsed Multiple Myeloma and Relapsed Mantle Cell Lymphoma.** Bortezomib for injection (1.3 mg/m2/dose) is administered twice weekly for 2 weeks (Days 1, 4, 8, and 11) followed by a ten day rest period (Days 12 to 21). For extended therapy of more than eight cycles, bortezomib for injection may be administered on the standard schedule or, for relapsed multiple myeloma, on a maintenance schedule of once weekly for four weeks (Days 1, 8, 15, and 22) followed by a 13 day rest period (Days 23 to 35). At least 72 hours should elapse between consecutive doses of bortezomib for injection. Patients with multiple myeloma who have previously responded to treatment with bortezomib for injection (either alone or in combination) and who have relapsed at least six months after their prior bortezomib for injection therapy may be started on bortezomib for injection at the last tolerated dose. Retreated patients are administered bortezomib for injection twice weekly (Days 1, 4, 8, and 11) every three weeks for a maximum of eight cycles. At least 72 hours should elapse between consecutive doses of bortezomib for injection. Bortezomib for injection may be administered either as a single agent or in combination with dexamethasone. Bortezomib for injection therapy should be withheld at the onset of any Grade 3 non-hematological

**[6] trial registry record · Bortezomib and Dexamethasone in Treating Patients With Multiple Myeloma That Has Relapsed or Has Not Responded to Treatment (NCT00389701) — Introduction** (`clinical_trials/myeloma_bortezomib_and_dexamethasone_in_treating_patients_with_nct00389701::0`)

> > Source: https://clinicaltrials.gov/study/NCT00389701
> > ClinicalTrials.gov study registry record (U.S. National Library of Medicine). Public domain (U.S. Government work).
> > Registry identifier: NCT00389701
> > Record status: Unknown; Interventional, Phase2
> > Lead sponsor: Sparrow Regional Cancer Center
> > This is a record of what a study was registered to do. It is NOT clinical guidance, NOT a finding, and the eligibility criteria below are the criteria the record lists for that study - not an assessment of any reader. Not medical advice.

**[7] trial registry record · Bortezomib and Dexamethasone in Treating Patients With Multiple Myeloma That Has Relapsed or Has Not Responded to Treatment (NCT00389701) — Study Status and Design** (`clinical_trials/myeloma_bortezomib_and_dexamethasone_in_treating_patients_with_nct00389701::1`)

> Overall status: Unknown. Study type: Interventional. Phase: Phase2. Primary purpose: Treatment. Masking: None. Enrollment: 30 (Estimated). Start date: 2006-03.

**[8] trial registry record · Bortezomib and Dexamethasone in Treating Patients With Multiple Myeloma That Has Relapsed or Has Not Responded to Treatment (NCT00389701) — Conditions** (`clinical_trials/myeloma_bortezomib_and_dexamethasone_in_treating_patients_with_nct00389701::2`)

> The record lists these conditions: Multiple Myeloma and Plasma Cell Neoplasm. Registry keywords: stage I multiple myeloma; stage II multiple myeloma; stage III multiple myeloma; refractory multiple myeloma.

**[9] trial registry record · Safety and Efficacy Study of Single Weekly Bortezomib in Newly Diagnosed Multiple Myeloma (NCT01090921) — Introduction** (`clinical_trials/myeloma_safety_and_efficacy_study_of_single_weekly_bortezomib_nct01090921::0`)

> > Source: https://clinicaltrials.gov/study/NCT01090921
> > ClinicalTrials.gov study registry record (U.S. National Library of Medicine). Public domain (U.S. Government work).
> > Registry identifier: NCT01090921
> > Record status: Completed; Interventional, Phase2
> > Lead sponsor: Boston VA Research Institute, Inc.
> > This is a record of what a study was registered to do. It is NOT clinical guidance, NOT a finding, and the eligibility criteria below are the criteria the record lists for that study - not an assessment of any reader. Not medical advice.

**[10] trial registry record · Safety and Efficacy Study of Single Weekly Bortezomib in Newly Diagnosed Multiple Myeloma (NCT01090921) — Study Status and Design** (`clinical_trials/myeloma_safety_and_efficacy_study_of_single_weekly_bortezomib_nct01090921::1`)

> Overall status: Completed. Study type: Interventional. Phase: Phase2. Primary purpose: Treatment. Allocation: Na. Masking: None. Enrollment: 50 (Actual). Start date: 2007-05. Completion date: 2015-03.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: In a Phase 2 extension study of 63 patients with relapsed multiple myeloma, prolonged bortezomib treatment lasting for a total of 5.3 to 23 months, which included time in a prior bortezomib study, showed no new cumulative or long-term toxicities [2][3]. Patients with multiple myeloma who previously responded to bortezomib for injection either alone or in combination and relapsed at least six months after their prior bortezomib for injection therapy may be started on bortezomib for injection at the last tolerated dose [5]. These retreated patients are administered bortezomib for injection twice weekly on Days 1, 4, 8, and 11 every three weeks for a maximum of eight cycles [5]. At least 72 hours should elapse between consecutive doses of bortezomib for injection [5].

### b-mf-07 · large · section “Practical Example”

Question: What do the documents describe for newly diagnosed acute myeloid leukemia with a FLT3 mutation?

Topic query: `What do the documents describe for newly diagnosed acute myeloid leukemia with a FLT3 mutation? Practical Example The documentation associates the addition of an FLT3 inhibitor to induction chemotherapy as the standard o`

Original section (Small, unchanged):

> ## Practical Example The documentation associates the addition of an FLT3 inhibitor to induction chemotherapy as the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. For patients not candidates for intensive therapy, the summary notes studies evaluating FLT3 inhibitors combined with hypomethylating agents and venetoclax. Furthermore, an open-access study reports that the combination of sorafenib, venetoclax, and azacitidine achieves high remission rates and favorable safety in newly diagnosed FLT3-ITD-mutant AML.

**[1] clinical reference · Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML** (`clinical_reference/pdq_leukemia_adult_aml_treatment::31`)

> The addition of an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. An ongoing study (NCT03836209) is evaluating which FLT3 inhibitor is best for patients with FLT3-ITD AML receiving up-front chemotherapy. Additional studies are evaluating FLT3 inhibitors in combination with hypomethylating agents and venetoclax in patients who are not candidates for intensive therapy.
> 
> **Addition of gemtuzumab ozogamicin.**
> 
> Evidence (gemtuzumab ozogamicin):

**[2] clinical reference · Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML** (`clinical_reference/pdq_leukemia_adult_aml_treatment::30`)

> **Addition of an FLT3 inhibitor.**
> 
> Variants in the tyrosine kinase domain (TKD) and internal tandem duplications (ITD) of the FLT3 gene are frequent in AML and are often associated with an inferior outcome.
> 
> The addition of an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy. An ongoing study (NCT03836209) is evaluating which FLT3 inhibitor is best for patients with FLT3-ITD AML receiving up-front chemotherapy. Additional studies are evaluating FLT3 inhibitors in combination with hypomethylating agents and venetoclax in patients who are not candidates for intensive therapy.
> 
> **Addition of gemtuzumab ozogamicin.**
> 
> Evidence (gemtuzumab ozogamicin):

**[3] research article · Efficacy of Sorafenib Combined with Venetoclax and Azacitidine in Newly Diagnosed FLT3-ITD-Mutant Acute Myeloid Leukemia: Remission Efficacy and Prognostic Influence of Post-Remission Consolidation Therapy — Discussion** (`research_literature/leukemia_efficacy_of_sorafenib_combined_with_venetoclax_and_a_pmc13665879::13`)

> FLT3 mutations represent one of the most prevalent genetic alterations in AML, and the FLT3-ITD in particular identifies a disease subset with a high rate of relapse and historically dismal survival when treated with conventional chemotherapy alone. The introduction of targeted FLT3 inhibitors has fundamentally changed the front-line management of fit patients: in the phase 3 RATIFY trial, adding midostaurin to standard 7 + 3 induction and consolidation chemotherapy significantly prolonged overall survival (OS) in younger adults with FLT3-mutated AML (median OS 74.7 vs. 25.6 months), and in the QuANTUM-First trial, the addition of quizartinib to intensive chemotherapy improved OS in newly diagnosed FLT3-ITD-mutant AML (median OS 31.9 vs. 15.1 months; HR 0.78, 95% CI 0.62–0.98). Nevertheless, these regimens improve survival largely by deepening responses, enabling successful consolidation, and reducing relapse, whereas the initial morphologic CR rate itself has not been substantially improved by adding FLT3 inhibitors to intensive chemotherapy. Randomized trials that added sorafenib to intensive induction similarly failed to demonstrate a statistically significant improvement in CR rate, event-free survival, or OS across the overall cohort or the FLT3-ITD subgroup. A proportion of patients therefore still fail to achieve remission with chemotherapy-based FLT3-inhibitor regimens and lose the opportunity to proceed to allo-HSCT. In China, the accessibility of FLT3 inhibitors further shapes clinical practice: second-generation agents have been introduced only

**[4] research article · Two Decades of NPM1-Mutated Acute Myeloid Leukemia: From Molecular Insights to Clinical Decision-Making — Molecular and Immunophenotypic Landscape of NPM1-Mutated AML: Prognostic and Therapeutic Implications** (`research_literature/leukemia_two_decades_of_npm1_mutated_acute_myeloid_leukemia_f_pmc13605437::19`)

> The prognostic impact of this interaction is further influenced by additional co-mutations. Papaemmanuil et al. identified the co-occurrence of DNMT3A, NPM1, and FLT3-ITD mutations as a high-risk genomic subgroup, associated with an increased risk of death (HR 1.5; 95% CI, 1.2–1.9). This ‘triple-mutated’ genotype represents the most frequent three-gene co-occurrence in AML, occurring in approximately 6% of patients, and provides a paradigm of gene–gene interaction in which the adverse prognostic impact of FLT3-ITD is particularly pronounced compared with its presence in other genomic contexts. Long-term outcomes were markedly inferior, with a 5-year OS of approximately 20–30%, compared with around 50% in patients harboring NPM1 and DNMT3A mutations without FLT3-ITD.
> 
> The incorporation of FLT3 inhibitors into intensive chemotherapy has progressively modified this adverse prognostic landscape. Midostaurin improved outcomes when added to intensive chemotherapy in newly diagnosed FLT3-mutated AML, while quizartinib more recently demonstrated a survival benefit specifically in newly diagnosed FLT3-ITD AML. Recent retrospective subgroup analyses suggest that incorporating FLT3 inhibitors may mitigate the historically adverse prognostic impact associated with the NPM1/DNMT3A/FLT3-ITD triple-mutant genotype; however, prospective studies are needed to validate this observation.. Accordingly, the prognostic significance of FLT3-ITD should now be interpreted in the context of contemporary FLT3-targeted therapy. In the ELN 2022 classification, NPM1-mutated AML with concomitant FLT3-ITD is categorized as intermediate risk, irrespective of the FLT3-ITD allelic ratio.

**[5] research article · Two Decades of NPM1-Mutated Acute Myeloid Leukemia: From Molecular Insights to Clinical Decision-Making — Molecular and Immunophenotypic Landscape of NPM1-Mutated AML: Prognostic and Therapeutic Implications** (`research_literature/leukemia_two_decades_of_npm1_mutated_acute_myeloid_leukemia_f_pmc13605437::20`)

> The incorporation of FLT3 inhibitors into intensive chemotherapy has progressively modified this adverse prognostic landscape. Midostaurin improved outcomes when added to intensive chemotherapy in newly diagnosed FLT3-mutated AML, while quizartinib more recently demonstrated a survival benefit specifically in newly diagnosed FLT3-ITD AML. Recent retrospective subgroup analyses suggest that incorporating FLT3 inhibitors may mitigate the historically adverse prognostic impact associated with the NPM1/DNMT3A/FLT3-ITD triple-mutant genotype; however, prospective studies are needed to validate this observation.. Accordingly, the prognostic significance of FLT3-ITD should now be interpreted in the context of contemporary FLT3-targeted therapy. In the ELN 2022 classification, NPM1-mutated AML with concomitant FLT3-ITD is categorized as intermediate risk, irrespective of the FLT3-ITD allelic ratio.

**[6] research article · Modern Concepts in Precision Targeting of Acute Myeloid Leukemia Based on Principles of Molecular Oncology — Development of Targeted Therapies Based on Principles of Molecular Oncology** (`research_literature/leukemia_modern_concepts_in_precision_targeting_of_acute_myel_pmc13407033::23`)

> Gilteritinib is a second-generation, type I FLT3 inhibitor with greater selectivity and potency against the active conformation of FLT3. It induces apoptosis in leukemic cells harboring both FLT3-ITD and FLT3-TKD mutations. Gilteritinib received FDA approval for relapsed or refractory FLT3-mutated AML based on the results of the phase III ADMIRAL trial. In this study, gilteritinib significantly improved overall survival compared with salvage chemotherapy (median overall survival, 9.3 months vs. 5.6 months). Gilteritinib also produced higher rates of complete remission and complete remission with partial hematologic recovery compared with salvage chemotherapy (34.0% vs. 15.3%). In 2024, a phase I/II study evaluating gilteritinib in newly diagnosed FLT3-mutated AML patients who were unfit for intensive chemotherapy reported a complete remission rate of 96%, suggesting the potential for expansion of its therapeutic indications. However, although early-phase studies showed promising activity for newly diagnosed FLT3-mutant AML, preliminary data from the phase III HOVON trial reported that gilteritinib did not improve overall survival compared with midostaurin-based therapy. Therefore, midostaurin remains the standard FLT3 inhibitor in combination with chemotherapy in the frontline setting, while gilteritinib continues to be standard of care for relapsed or refractory FLT3-mutant AML.

**[7] research article · Targeted Therapies Combined with Intensive Chemotherapy in Fit Acute Myeloid Leukemia: Past Developments, Current Evidence, and Future Therapeutic Paradigms — FLT3 Inhibitors: Proof of Principle and Beyond** (`research_literature/leukemia_targeted_therapies_combined_with_intensive_chemother_pmc13301375::15`)

> The success of midostaurin also sharpened interest in the biologic heterogeneity within FLT3-mutated AML. The allelic ratio, co-occurring NPM1 mutation, co-mutation burden, and transplantation strategy all influence prognosis. Although contemporary risk frameworks have evolved, clinicians still confront practical questions: which patients derive sufficient benefit from chemotherapy plus FLT3 inhibition alone, which should proceed to transplant in first remission, and whether post-transplant maintenance should be routine. In practice, the availability of a frontline FLT3 inhibitor has not simplified care so much as redefined the baseline from which these decisions are made. A fit patient with FLT3-mutated AML is no longer treated with generic 7+3 followed by generalized post-remission planning; instead, FLT3-directed therapy is embedded from the outset.
> 
> Second-generation FLT3 inhibitors have pushed this paradigm further. Quizartinib, with stronger selectivity for FLT3-ITD, reinforced the notion that sustained and potent FLT3 inhibition matters. Its frontline trial strengthened confidence that the midostaurin result was not idiosyncratic. At the same time, it raised new issues. The more potent and selective the inhibitor, the greater the need to think carefully about escape mechanisms, including kinase domain mutations, activation of parallel signaling pathways, and clonal shifts into non-FLT3-dominant disease states. Potency is beneficial, but selective pressure can reshape relapse biology in ways that eventually require sequential or combinatorial strategies.

**[8] research article · Efficacy of Sorafenib Combined with Venetoclax and Azacitidine in Newly Diagnosed FLT3-ITD-Mutant Acute Myeloid Leukemia: Remission Efficacy and Prognostic Influence of Post-Remission Consolidation Therapy — Introduction** (`research_literature/leukemia_efficacy_of_sorafenib_combined_with_venetoclax_and_a_pmc13665879::4`)

> Venetoclax, an oral small-molecule BCL-2 inhibitor, paired with the hypomethylating agent azacitidine (AZA), currently defines the standard of care for older or comorbidity-unfit adults with newly diagnosed AML. In the pivotal randomized study that established this regimen, the composite complete response rate (CRc), which was defined as CR plus CRi (complete remission with incomplete blood count recovery), was 66.4%, and the median OS reached 14.7 months, compared with 9.6 months for azacitidine alone. Notably, the CRc in the FLT3-mutated subgroup was 67% (identical to FLT3 wild-type) but had a shorter median OS (12.5 months; only 9.9 months for FLT3-ITD), underscoring that VA alone leaves an unmet need in this biology. Recent early-phase trials and retrospective series combining a second-generation FLT3 inhibitor (gilteritinib or quizartinib) with VA in newly diagnosed FLT3-mutated patients unfit for intensive chemotherapy suggest that this triplet substantially raises remission rates and prolongs survival compared with VA alone.
> 
> However, evidence specifically addressing sorafenib combined with VA in FLT3-ITD-mutant AML is still sparse. Because next-generation FLT3 inhibitors are largely out of reach for many Chinese patients due to cost and limited availability, we retrospectively reviewed our institutional experience with sorafenib + VA as front-line therapy for newly diagnosed FLT3-ITD-mutant AML, aiming to delineate a more accessible therapeutic option for this population.

**[9] research article · Targeted Therapies Combined with Intensive Chemotherapy in Fit Acute Myeloid Leukemia: Past Developments, Current Evidence, and Future Therapeutic Paradigms — From Empiricism to Biologic Targeting** (`research_literature/leukemia_targeted_therapies_combined_with_intensive_chemother_pmc13301375::10`)

> In parallel, kinase inhibition entered AML with enormous promise but limited early success. FLT3 was an obvious candidate because FLT3-ITD mutations are common and strongly associated with relapse. Yet first-generation FLT3 inhibitors struggled. Some compounds did not sustain plasma concentrations sufficient for continuous inhibition; others were too nonselective, too toxic, or too vulnerable to protein binding and chemotherapy-induced pharmacokinetic shifts. Several early randomized studies were therefore disappointing. These trials are sometimes remembered simply as negative, but that interpretation is too crude. They established that biologic target validation is not equivalent to therapeutic target tractability. They also clarified that mutation-defined frontline studies require highly standardized supportive care, careful timing of inhibitor exposure, and often correlative assays proving on-target suppression. Without that, negative results are difficult to interpret.
> 
> A second historical theme was the mismatch between relapse activity and frontline utility. Sorafenib, for example, generated significant interest because of its anti-FLT3 activity and measurable clinical responses in some settings. Yet its role was context-dependent, with benefits appearing more convincing in some younger cohorts and post-transplant maintenance settings than in others. This again taught the field that targeted therapy in AML cannot be reduced to a single yes-or-no judgment. The same drug may have different values in overt leukemia, molecular residual disease, or maintenance after transplantation.

**[10] research article · FLT3-ITD Measurable Residual Disease in Acute Myeloid Leukemia: Recommended, but Not Yet Self-Sufficient — Introduction** (`research_literature/leukemia_flt3_itd_measurable_residual_disease_in_acute_myeloi_pmc13435333::15`)

> in insertion length, insertion site, VAF, therapeutic sensitivity, and evolutionary fate.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: For newly diagnosed AML with FLT3 alterations who are eligible for intensive chemotherapy, adding an FLT3 inhibitor to induction chemotherapy is the standard of care [1][2]. For patients who are not candidates for intensive therapy, additional studies are evaluating FLT3 inhibitors combined with hypomethylating agents and venetoclax [1][2]. In the phase 3 RATIFY trial, adding midostaurin to standard 7 + 3 induction and consolidation chemotherapy significantly prolonged overall survival in younger adults with FLT3-mutated AML, showing a median OS of 74.7 vs. 25.6 months [3]. Additionally, in the QuANTUM-First trial, the addition of quizartinib to intensive chemotherapy improved overall survival in newly diagnosed FLT3-ITD-mutant AML, with a median OS of 31.9 vs. 15.1 months and a hazard ratio of 0.78, 95% CI 0.62–0.98 [3]. Midostaurin improved outcomes when added to intensive chemotherapy in newly diagnosed FLT3-mutated AML, while quizartinib demonstrated a survival benefit specifically in newly diagnosed FLT3-ITD AML [4][5].

### b-mix-01 · large · section “Practical Example”

Question: For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right?

Topic query: `For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right? Practical Example The documentation describes administration instructions for Imkeldi, stating that a dose of 600 `

Original section (Small, unchanged):

> ## Practical Example The documentation describes administration instructions for Imkeldi, stating that a dose of 600 mg should be administered once daily with a meal and a large glass of water. For adult patients in accelerated phase or blast crisis, the label lists a recommended dosage of 600 mg/day. The documentation also indicates that treatment is continued until disease progression or unacceptable toxicity.

**[1] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::3`)

> **2.1 Important Administration Instructions.** All doses of Imkeldi should be taken with a meal and a large glass of water. Doses of 400 mg or 600 mg should be administered once daily, and a dose of 800 mg should be administered as 400 mg twice a day. If a dose is missed, the patient should wait until the next scheduled dose and not take two doses at the same time.
> Imkeldi is intended for oral use only. It is important that Imkeldi be measured with an accurate measuring device. A household teaspoon is not an accurate measuring device. A pharmacist can provide a press-in bottle adapter and oral dispensing syringe and can provide instructions for measuring the correct dose.
> Recommendations for Dose Rounding
> Round each dose to the nearest measurable graduation mark on the oral syringe, if necessary.
> Continue treatment until disease progression or unacceptable toxicity.
> Imkeldi is a hazardous drug. Follow applicable special handling and disposal procedures 1.

**[2] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::4`)

> **2.2 Adult Patients With Ph+ CML CP, AP, or BC.** The recommended dosage of Imkeldi is 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis.
> In CML, a dose increase from 400 mg to 600 mg in adult patients with chronic phase disease, or from 600 mg to 800 mg (given as 400 mg twice daily) in adult patients in accelerated phase or blast crisis may be considered in the absence of severe adverse drug reaction and severe non-leukemia related neutropenia or thrombocytopenia in the following circumstances: disease progression (at any time), failure to achieve a satisfactory hematologic response after at least 3 months of treatment, failure to achieve a cytogenetic response after 6 to 12 months of treatment, or loss of a previously achieved hematologic or cytogenetic response.
> 
> **2.3 Pediatric Patients With Ph+ CML CP.** The recommended dosage of Imkeldi for pediatric patients with newly diagnosed Ph+ CML is 340 mg/m 2/day (not to exceed 600 mg). Imkeldi treatment can be given as a once daily dose or the daily dose may be split into two–one portion doses in the morning and one portion in the evening. There is no experience with Imkeldi treatment in children under 1 year of age.
> Follow recommendations for dose rounding.

**[3] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::11`)

> greater than 400 mg are not recommended for patients with moderate renal impairment.
> 
> **2.13 Dosage Modifications for Hepatotoxicity and Non-Hematologic Adverse Reactions.** If elevations in bilirubin greater than 3 times the institutional upper limit of normal (IULN) or in liver transaminases greater than 5 times the IULN occur, Imkeldi should be withheld until bilirubin levels have returned to a less than 1.5 times the IULN and transaminase levels to less than 2.5 times the IULN. In adults, treatment with Imkeldi may then be continued at a reduced daily dose (i.e., 400 mg to 300 mg, 600 mg to 400 mg, or 800 mg to 600 mg). In children, daily doses can be reduced under the same circumstances from 340 mg/m 2/day to 260 mg/m 2/day.
> If a severe non-hematologic adverse reaction develops (such as severe hepatotoxicity or severe fluid retention), Imkeldi should be withheld until the event has resolved. Thereafter, treatment can be resumed as appropriate depending on the initial severity of the reaction.

**[4] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::6`)

> **2.5 Pediatric Patients With Ph+ ALL.** The recommended dosage of Imkeldi to be given in combination with chemotherapy to pediatric patients with newly diagnosed Ph+ ALL is 340 mg/m 2/day (not to exceed 600 mg). Imkeldi treatment can be given as a once daily dose.
> Follow recommendations for dose rounding.
> 
> **2.6 Adult Patients With MDS/MPD.** Determine PDGFRb gene rearrangements status prior to initiating treatment.
> The recommended dosage of Imkeldi is 400 mg/day for adult patients with MDS/MPD.
> 
> **2.7 Adult Patients With ASM.** Determine D816V c-Kit mutation status prior to initiating treatment.
> The recommended dosage of Imkeldi is 400 mg/day for adult patients with ASM without the D816V c-Kit mutation. If c- Kit mutational status is not known or unavailable, treatment with Imkeldi 400 mg/day may be considered for patients with ASM not responding satisfactorily to other therapies. For patients with ASM associated with eosinophilia, a clonal hematological disease related to the fusion kinase FIP1L1-PDGFRα, a starting dose of 100 mg/day is recommended. Dose increase from 100 mg to 400 mg for these patients may be considered in the absence of adverse drug reactions if assessments demonstrate an insufficient response to therapy.

**[5] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::5`)

> **2.3 Pediatric Patients With Ph+ CML CP.** The recommended dosage of Imkeldi for pediatric patients with newly diagnosed Ph+ CML is 340 mg/m 2/day (not to exceed 600 mg). Imkeldi treatment can be given as a once daily dose or the daily dose may be split into two–one portion doses in the morning and one portion in the evening. There is no experience with Imkeldi treatment in children under 1 year of age.
> Follow recommendations for dose rounding.
> 
> **2.4 Adult Patients With Ph+ ALL.** The recommended dosage of Imkeldi is 600 mg/day for adult patients with relapsed/refractory Ph+ ALL.
> 
> **2.5 Pediatric Patients With Ph+ ALL.** The recommended dosage of Imkeldi to be given in combination with chemotherapy to pediatric patients with newly diagnosed Ph+ ALL is 340 mg/m 2/day (not to exceed 600 mg). Imkeldi treatment can be given as a once daily dose.
> Follow recommendations for dose rounding.
> 
> **2.6 Adult Patients With MDS/MPD.** Determine PDGFRb gene rearrangements status prior to initiating treatment.
> The recommended dosage of Imkeldi is 400 mg/day for adult patients with MDS/MPD.

**[6] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::7`)

> **2.7 Adult Patients With ASM.** Determine D816V c-Kit mutation status prior to initiating treatment.
> The recommended dosage of Imkeldi is 400 mg/day for adult patients with ASM without the D816V c-Kit mutation. If c- Kit mutational status is not known or unavailable, treatment with Imkeldi 400 mg/day may be considered for patients with ASM not responding satisfactorily to other therapies. For patients with ASM associated with eosinophilia, a clonal hematological disease related to the fusion kinase FIP1L1-PDGFRα, a starting dose of 100 mg/day is recommended. Dose increase from 100 mg to 400 mg for these patients may be considered in the absence of adverse drug reactions if assessments demonstrate an insufficient response to therapy.
> 
> **2.8 Adult Patients With HES/CEL.** The recommended dosage of Imkeldi is 400 mg/day for adult patients with HES/CEL. For HES/CEL patients with demonstrated FIP1L1-PDGFRα fusion kinase, a starting dose of 100 mg/day is recommended. Dose increase from 100 mg to 400 mg for these patients may be considered in the absence of adverse drug reactions if assessments demonstrate an insufficient response to therapy.
> 
> **2.9 Adult Patients With DFSP.** The recommended dosage of Imkeldi is 800 mg/day for adult patients with DFSP.

**[7] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage and Administration** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::8`)

> **2.8 Adult Patients With HES/CEL.** The recommended dosage of Imkeldi is 400 mg/day for adult patients with HES/CEL. For HES/CEL patients with demonstrated FIP1L1-PDGFRα fusion kinase, a starting dose of 100 mg/day is recommended. Dose increase from 100 mg to 400 mg for these patients may be considered in the absence of adverse drug reactions if assessments demonstrate an insufficient response to therapy.
> 
> **2.9 Adult Patients With DFSP.** The recommended dosage of Imkeldi is 800 mg/day for adult patients with DFSP.
> 
> **2.10 Adult Patients With Metastatic and/or Unresectable GIST.** The recommended dosage of Imkeldi is 400 mg/day for adult patients with unresectable and/or metastatic, malignant GIST. A dose increase up to 800 mg daily (given as 400 mg twice daily) may be considered, as clinically indicated, in patients showing clear signs or symptoms of disease progression at a lower dose and in the absence of severe adverse drug reactions.
> 
> **2.11 Adult Patients With Adjuvant GIST.** The recommended dosage of Imkeldi is 400 mg/day for the adjuvant treatment of adult patients following complete gross resection of GIST. In clinical trials, one year of imatinib and three years of imatinib were studied. In the patient population defined in Study 2, three years of Imkeldi is recommended. The optimal treatment duration with Imkeldi is not known.

**[8] clinical reference · Imkeldi (Imatinib Oral) Solution — Dosage Forms and Strengths** (`clinical_reference/label_imatinib_imkeldi_imatinib_oral_solution_26658bb7::14`)

> Oral solution: 80 mg/mL imatinib as 140 mL of a clear yellow to brownish yellow colored solution with a strawberry flavor.

**[9] clinical reference · Imatinib Mesylate (Imatinib) Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_imatinib_imatinib_mesylate_imatinib_tablet_fi_a1787fad::3`)

> **2.1 Drug Administration.** The prescribed dose should be administered orally, with a meal and a large glass of water. Doses of 400 mg or 600 mg should be administered once daily, whereas a dose of 800 mg should be administered as 400 mg twice a day.
> For patients unable to swallow the film-coated tablets, the tablets may be dispersed in a glass of water or apple juice. The required number of tablets should be placed in the appropriate volume of beverage (approximately 50 mL for a 100-mg tablet, and 200 mL for a 400-mg tablet) and stirred with a spoon. The suspension should be administered immediately after complete disintegration of the tablet(s).
> For daily dosing of 800 mg and above, dosing should be accomplished using the 400-mg tablet to reduce exposure to iron.
> Treatment may be continued as long as there is no evidence of progressive disease or unacceptable toxicity.

**[10] clinical reference · Imatinib Mesylate (Imatinib) Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_imatinib_imatinib_mesylate_imatinib_tablet_fi_9131b2ce::4`)

> **2.2 Adult Patients With Ph+ CML CP, AP, or BC.** The recommended dose of imatinib mesylate tablets is 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis.
> In CML, a dose increase from 400 mg to 600 mg in adult patients with chronic phase disease, or from 600 mg to 800 mg (given as 400 mg twice daily) in adult patients in accelerated phase or blast crisis may be considered in the absence of severe adverse drug reaction and severe non-leukemia related neutropenia or thrombocytopenia in the following circumstances: disease progression (at any time), failure to achieve a satisfactory hematologic response after at least 3 months of treatment, failure to achieve a cytogenetic response after 6 to 12 months of treatment, or loss of a previously achieved hematologic or cytogenetic response.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: All doses of Imkeldi of 400 mg or 600 mg should be administered once daily with a meal and a large glass of water [1]. The recommended dosage of Imkeldi is 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis [2]. Additionally, the recommended dosage of Imkeldi is 600 mg/day for adult patients with relapsed/refractory Ph+ ALL [5]. In adult patients with chronic phase CML, a dose increase from 400 mg to 600 mg may be considered under specific circumstances [2]. Adults experiencing certain liver or non-hematologic side effects may continue treatment at a reduced daily dose, such as reducing 600 mg to 400 mg or 400 mg to 300 mg [3].

### b-mix-04 · large · section “Practical Example”

Question: For Exemestane Tablet, Film Coated, the documents state 25 mg. They also state 37 mg - is that right?

Topic query: `For Exemestane Tablet, Film Coated, the documents state 25 mg. They also state 37 mg - is that right? Practical Example The documentation describes Exemestane tablets as containing 25 mg of exemestane, and notes pharmaco`

Original section (Small, unchanged):

> ## Practical Example The documentation describes Exemestane tablets as containing 25 mg of exemestane, and notes pharmacodynamic studies involving daily doses of 25 mg in postmenopausal women with advanced breast cancer. The retrieved sources do not contain information regarding a 37 mg dose.

**[1] clinical reference · Exemestane Tablet, Film Coated — Clinical Pharmacology > Pharmacodynamics** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::29`)

> Effect on Estrogens
> Multiple doses of exemestane ranging from 0.5 to 600 mg/day were administered to postmenopausal women with advanced breast cancer. Plasma estrogen (estradiol, estrone, and estrone sulfate) suppression was seen starting at a 5-mg daily dose of exemestane, with a maximum suppression of at least 85% to 95% achieved at a 25-mg dose. Exemestane 25 mg daily reduced whole body aromatization (as measured by injecting radiolabeled androstenedione) by 98% in postmenopausal women with breast cancer. After a single dose of exemestane 25 mg, the maximal suppression of circulating estrogens occurred 2 to 3 days after dosing and persisted for 4 to 5 days.
> 
> Effect on Corticosteroids
> In multiple-dose trials of doses up to 200 mg daily, exemestane selectivity was assessed by examining its effect on adrenal steroids. Exemestane did not affect cortisol or aldosterone secretion at baseline or in response to ACTH at any dose. Thus, no glucocorticoid or mineralocorticoid replacement therapy is necessary with exemestane treatment.

**[2] clinical reference · Exemestane Tablet, Film Coated — Dosage Forms and Strengths** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::3`)

> Exemestane tablets, USP are white to off-white, round, biconvex, bevel-edged tablets debossed with “25” on one side and plain on the other side. Each tablet contains 25 mg of exemestane USP.

**[3] clinical reference · Exemestane Tablet, Film Coated — Clinical Pharmacology > Pharmacodynamics** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::31`)

> Effect on Estrogens Multiple doses of exemestane ranging from 0.5 to 600 mg/day were administered to postmenopausal women with advanced breast cancer. Plasma estrogen (estradiol, estrone, and estrone sulfate) suppression was seen starting at a 5 mg daily dose of exemestane, with a maximum suppression of at least 85% to 95% achieved at a 25 mg dose. Exemestane 25 mg daily reduced whole body aromatization (as measured by injecting radiolabeled androstenedione) by 98% in postmenopausal women with breast cancer. After a single dose of exemestane 25 mg, the maximal suppression of circulating estrogens occurred 2 to 3 days after dosing and persisted for 4 to 5 days. Effect on Corticosteroids In multiple-dose trials of doses up to 200 mg daily, exemestane selectivity was assessed by examining its effect on adrenal steroids. Exemestane did not affect cortisol or aldosterone secretion at baseline or in response to ACTH at any dose. Thus, no glucocorticoid or mineralocorticoid replacement therapy is necessary with exemestane treatment. Other Endocrine Effects Exemestane does not bind significantly to steroidal receptors, except for a slight affinity for the androgen receptor (0.28% relative to dihydrotestosterone). The binding affinity of its 17-dihydrometabolite for the androgen receptor, however, is 100 times that of the parent compound. Daily doses of exemestane up to 25 mg had no significant effect on circulating levels of

**[4] clinical reference · Exemestane Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::2`)

> **2.1 Recommended Dose.** The recommended dose of exemestane tablets in early and advanced breast cancer is one 25 mg tablet once daily after a meal.
> adjuvant treatment of postmenopausal women with estrogen-receptor positive early breast cancer who have received two to three years of tamoxifen and are switched to exemestane tablets for completion of a total of five consecutive years of adjuvant hormonal therapy.
> the treatment of advanced breast cancer in postmenopausal women whose disease has progressed following tamoxifen therapy.
> 
> **2.2 Dose Modifications.** Concomitant use of strong CYP 3A4 inducers decreases exemestane exposure, For patients receiving exemestane tablets with a strong CYP 3A4 inducer such as rifampicin or phenytoin, the recommended dose of exemestane tablets is 50 mg once daily after a meal.

**[5] clinical reference · Exemestane Tablet, Film Coated — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::33`)

> Following oral administration to healthy postmenopausal women, plasma concentrations of exemestane decline polyexponentially with a mean terminal half-life of about 24 hours. The pharmacokinetics of exemestane are dose proportional after single (10 to 200 mg) or repeated oral doses (0.5 to 50 mg). Following repeated daily doses of exemestane 25 mg, plasma concentrations of unchanged drug are similar to levels measured after a single dose.
> Pharmacokinetic parameters in postmenopausal women with advanced breast cancer following single or repeated doses have been compared with those in healthy, postmenopausal women. After repeated dosing, the average oral clearance in women with advanced breast cancer was 45% lower than the oral clearance in healthy postmenopausal women, with corresponding higher systemic exposure. Mean AUC values following repeated doses in women with breast cancer (75.4 ng∙h/mL) were about twice those in healthy women (41.4 ng∙h/mL).
> 
> Absorption
> Following oral administration, exemestane appeared to be absorbed more rapidly in women with breast cancer than in the healthy women, with a mean t maxof 1.2 hours in the women with breast cancer and 2.9 hours in healthy women. Approximately 42% of radiolabeled exemestane was absorbed from the gastrointestinal tract. A high-fat breakfast increased AUC and C maxof exemestane by 59% and 39%, respectively, compared to fasted state.

**[6] clinical reference · Exemestane Tablet, Film Coated — Dosage Forms and Strengths** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::3`)

> Exemestane Tablets, USP are white or almost white round film-coated tablets, debossed with 111 on one side. Each tablet contains 25 mg of exemestane, USP.

**[7] clinical reference · Exemestane Tablet, Coated — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_exemestane_exemestane_tablet_coated_392b5b4f::28`)

> of exemestane following administration of a single, 25-mg tablet to fasted healthy males (mean age 32 years) were similar to the pharmacokinetics of exemestane in fasted healthy postmenopausal women (mean age 55 years).

**[8] clinical reference · Exemestane Tablet, Film Coated — Adverse Reactions** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::10`)

> 6% and 5% of patients receiving exemestane and tamoxifen, respectively, and in 12% and 4.1% of patients receiving exemestane or placebo respectively within study 027.

**[9] clinical reference · Exemestane Tablet, Film Coated — Use in Specific Populations > Pregnancy** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_9354d1a1::23`)

> 320 and 210 times the recommended human dose on a mg/m 2basis, respectively).

**[10] clinical reference · Exemestane Tablet, Film Coated — Overdosage** (`clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64::28`)

> 4000 times the recommended human dose on a mg/m2 basis), respectively.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Exemestane tablets contain 25 mg of exemestane USP [2][6]. Pharmacodynamic studies involving postmenopausal women with advanced breast cancer mention daily doses of 25 mg [1][3]. The provided sources do not mention a 37 mg dose.

### b-mix-07 · large · section “Practical Example”

Question: For Bosutinib Tablet, Film Coated, the documents state 400 mg. They also state 600 mg - is that right?

Topic query: `For Bosutinib Tablet, Film Coated, the documents state 400 mg. They also state 600 mg - is that right? Practical Example The documentation describes bosutinib film-coated tablets in a 400 mg strength. Additionally, the s`

Original section (Small, unchanged):

> ## Practical Example The documentation describes bosutinib film-coated tablets in a 400 mg strength. Additionally, the source material notes that for adult patients with Ph+ CML in clinical studies, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was permitted under certain conditions, such as not achieving or maintaining a hematologic, cytogenetic, or molecular response without experiencing Grade 3 or higher adverse reactions at the recommended starting dosage.

**[1] clinical reference · Bosutinib Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_cb7a8d1d::3`)

> **2.2 Dose Escalation.** In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage. The maximum dose in adult patients is 600 mg once daily. Pediatric use information is approved for PF PRISM CV’s BOSULIF (bosutinib) tablets. However, due to PF PRISM CV’s marketing exclusivity rights, this drug product is not labeled with that information.

**[2] clinical reference · Bosulif (Bosutinib) Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_bosutinib_bosulif_bosutinib_tablet_film_coated_d5929f91::6`)

> **2.2 Dose Escalation.** In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage.
> In pediatric patients with BSA <1.1 m2 and an insufficient response after 3 months consider increasing dose by 50 mg increments up to maximum of 100 mg above starting dose. Dose increases for insufficient response in pediatric patients with BSA ≥1.1 m2 can be conducted similarly to adult recommendations in 100 mg increments.
> The maximum dose in pediatric and adult patients is 600 mg once daily.

**[3] clinical reference · Bosulif (Bosutinib) Tablet, Film Coated Bosulif (Bosutinib) Capsule — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_bosutinib_bosulif_bosutinib_tablet_film_coated_adc84ad5::36`)

> Bosutinib pharmacokinetics were assessed following oral dosing with food in adult patients with CML and were presented as geometric mean (CV%), unless otherwise specified.
> Bosutinib exhibits dose proportional increases in Cmax and AUC over the oral dose range of 200 to 800 mg (0.33 to 1.3 times the maximum approved recommended dosage of 600 mg). Bosutinib steady state Cmax was 127 ng/mL (31%), Ctrough was 68 ng/mL (39%) and AUC was 2370 ng•h/mL (34%) following multiple oral doses of BOSULIF 400 mg; Bosutinib steady state Cmax was 171 ng/mL (38%), Ctrough was 91 ng/mL (42%) and AUC was 3150 ng•h/mL (38%) following multiple oral doses of BOSULIF 500 mg. No clinically significant differences in the pharmacokinetics of bosutinib were observed following administration of either the tablet or capsule dosage forms of BOSULIF at the same dose, under fed conditions.
> 
> Absorption
> The median bosutinib (minimum, maximum) time-‑to-Cmax (tmax) was 6.0 (6.0, 6.0) hours following oral administration of a single oral dose of BOSULIF 500 mg with food. The absolute bioavailability was 34% in healthy subjects.

**[4] clinical reference · Bosulif (Bosutinib) Tablet, Film Coated Bosulif (Bosutinib) Capsule — Dosage and Administration** (`clinical_reference/label_bosutinib_bosulif_bosutinib_tablet_film_coated_adc84ad5::5`)

> entirety, without chewing.
> 
> Do not store the mixture for later use. If the entire preparation is not swallowed do not take an additional dose. Wait until the next day to resume dosing.
> 
> **2.2 Dose Escalation.** In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage.
> In pediatric patients with BSA <1.1 m2 and an insufficient response after 3 months consider increasing dose by 50 mg increments up to maximum of 100 mg above starting dose. Dose increases for insufficient response in pediatric patients with BSA ≥1.1 m2 can be conducted similarly to adult recommendations in 100 mg increments.
> The maximum dose in pediatric and adult patients is 600 mg once daily.

**[5] clinical reference · Bosutinib Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_cb7a8d1d::2`)

> **2.1 Recommended Dosage.** The recommended dosage is taken orally once daily with food. Swallow tablets whole. Do not cut, crush, break or chew tablets. Continue treatment with bosutinib tablets until disease progression or intolerance to therapy. If a dose is missed beyond 12 hours, the patient should skip the dose and take the usual prescribed dose on the following day. Dosage in Adult Patients with Newly-Diagnosed CP Ph+ CML The recommended dosage of bosutinib tablet is 400 mg orally once daily with food. Dosage in Adult Patients with CP, AP, or BP Ph+ CML with Resistance or Intolerance to Prior Therapy The recommended dosage of bosutinib tablet is 500 mg orally once daily with food.
> Pediatric use information is approved for PF PRISM CV’s BOSULIF (bosutinib) tablets. However, due to PF PRISM CV’s marketing exclusivity rights, this drug product is not labeled with that information.

**[6] clinical reference · Imatinib Mesylate Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_imatinib_imatinib_mesylate_tablet_film_coated_c0611fc0::4`)

> **2.2 Adult Patients With Ph+ CML CP, AP, or BC.** The recommended dose of imatinib mesylate tablets are 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis. In CML, a dose increase from 400 mg to 600 mg in adult patients with chronic phase disease, or from 600 mg to 800 mg (given as 400 mg twice daily) in adult patients in accelerated phase or blast crisis may be considered in the absence of severe adverse drug reaction and severe non-leukemia related neutropenia or thrombocytopenia in the following circumstances: disease progression (at any time), failure to achieve a satisfactory hematologic response after at least 3 months of treatment, failure to achieve a cytogenetic response after 6 to 12 months of treatment, or loss of a previously achieved hematologic or cytogenetic response.

**[7] clinical reference · Imatinib Mesylate Tablet, Film Coated — Dosage and Administration** (`clinical_reference/label_imatinib_imatinib_mesylate_tablet_film_coated_6e7ed4ef::4`)

> **2.2 Adult Patients With Ph+ CML CP, AP, or BC.** The recommended dose of imatinib mesylate tablets is 400 mg/day for adult patients in chronic phase CML and 600 mg/day for adult patients in accelerated phase or blast crisis.
> In CML, a dose increase from 400 mg to 600 mg in adult patients with chronic phase disease, or from 600 mg to 800 mg (given as 400 mg twice daily) in adult patients in accelerated phase or blast crisis may be considered in the absence of severe adverse drug reaction and severe non-leukemia related neutropenia or thrombocytopenia in the following circumstances: disease progression (at any time), failure to achieve a satisfactory hematologic response after at least 3 months of treatment, failure to achieve a cytogenetic response after 6 to 12 months of treatment, or loss of a previously achieved hematologic or cytogenetic response.
> 
> **2.3 Pediatric Patients With Ph+ CML CP.** The recommended dose of imatinib mesylate tablets for children with newly diagnosed Ph+ CML is 340 mg/m 2/day (not to exceed 600 mg). Imatinib mesylate tablets treatment can be given as a once daily dose or the daily dose may be split into two–one portion dosed in the morning and one portion in the evening. There is no experience with imatinib mesylate treatment in children under 1 year of age.

**[8] clinical reference · Bosutinib Tablet, Film Coated — Adverse Reactions** (`clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_8f3e9739::19`)

> • one hundred and nineteen patients with CP CML previously treated with both imatinib and at least 1 additional tyrosine kinase inhibitor (TKI) who had a median duration of bosutinib tablets treatment of 9 months (range: 0.2 to 148 months), and a median dose intensity of 427 mg/day. • one hundred forty three patients with advanced phase (AdvP) CML including 79 patients with AP CML and 64 patients with BP CML. In the patients with AP CML and BP CML, the median duration of bosutinib tablets treatment was 10 months (range: 0.1 to 140 months) and 3 months (range: 0.03 to 71 months), respectively. The median dose intensity was 406 mg/day, and 456 mg/day, in the AP CML and BP CML cohorts, respectively. Serious adverse reactions occurred in 30% of patients in the safety population of the single-arm trial in patients with CML (N=546) who were resistant or intolerant to prior therapy. Serious adverse reactions reported in >2% of patients included pneumonia (7%), pleural effusion (6%), pyrexia (3.7%), coronary artery disease (3.5%), dyspnea (2.6%), rash (2.2%), thrombocytopenia (2%), abdominal pain (2%), and diarrhea (2%). Fatal adverse reactions occurred in 12 patients (2.2%) due to coronary artery disease (0.9%), pneumonia (0.4%), respiratory failure (0.4%), gastrointestinal hemorrhage (0.2%), acute kidney injury (0.2%), and acute pulmonary edema (0.2%). Permanent discontinuation of bosutinib due

**[9] clinical reference · Dasatinib (Dasatinib) Tablet, Film Coated Dasatinib (Dasatinib) Tablet — Dosage and Administration** (`clinical_reference/label_dasatinib_dasatinib_dasatinib_tablet_film_coat_4582bf1e::6`)

> **2.4 Dose Escalation in Adults with CML and Ph+ ALL, and Pediatric Patients with CML.** For adult patients with CML and Ph+ ALL, consider dose escalation to 140 mg once daily (chronic phase CML) or 180 mg once daily (advanced phase CML and Ph+ ALL) in patients who do not achieve a hematologic or cytogenetic response at the recommended starting dosage. For pediatric patients with CML, consider dose escalation to 120 mg once daily (see Table 2 below). Dose escalation is not recommended for pediatric patients with Ph+ ALL, where dasatinib tablets is administered in combination with chemotherapy.
> Escalate the dasatinib tablets dose as shown in Table 2 in pediatric patients with chronic phase CML who do not achieve a hematologic or cytogenetic response at the recommended starting dosage.
> Table 2: Dose Escalation for Pediatric CML


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: The recommended dosage of bosutinib tablet in adult patients with newly-diagnosed CP Ph+ CML is 400 mg orally once daily with food [5]. In clinical studies of adult patients with Ph+ CML, dose escalation by increments of 100 mg once daily to a maximum of 600 mg once daily was allowed in patients who did not achieve or maintain a hematologic, cytogenetic, or molecular response and who did not have Grade 3 or higher adverse reactions at the recommended starting dosage [1][2][4]. The maximum dose in pediatric and adult patients is 600 mg once daily [2][4].

### b-nm-06 · large · section “Registered Clinical Trials”

Question: The documents describe plerixafor. Is it used for chronic lymphocytic leukemia?

Topic query: `The documents describe plerixafor. Is it used for chronic lymphocytic leukemia? Registered Clinical Trials The retrieved trial records list studies investigating treatments for chronic lymphocytic leukemia, including a c`

Original section (Small, unchanged):

> ## Registered Clinical Trials The retrieved trial records list studies investigating treatments for chronic lymphocytic leukemia, including a consolidation treatment study with lenalidomide/Revlimid, another study evaluating lenalidomide in CLL, and a study evaluating tafasitamab with acalabrutinib and venetoclax for chronic lymphocytic leukemia/small lymphocytic lymphoma. These records do not list plerixafor as an intervention for chronic lymphocytic leukemia. These are clinical trial registry records describing what each study was registered to do, not findings and not clinical guidance. The eligibility criteria listed are each study's own enrolment rules; nothing here is an assessment of 

**[1] clinical reference · Plerixafor (Plerixafor) Injection, Solution — Adverse Reactions** (`clinical_reference/label_plerixafor_plerixafor_plerixafor_injection_solu_bb8e1167::9`)

> The following clinically significant adverse reactions are discussed elsewhere in the labeling: • Anaphylactic shock and hypersensitivity reactions • Potential for tumor cell mobilization in leukemia patients • Increased circulating leukocytes and decreased platelet counts • Potential for tumor cell mobilization • Splenic enlargement

**[2] clinical reference · Plerixafor (Plerixafor) Injection, Solution — Indications and Usage** (`clinical_reference/label_plerixafor_plerixafor_plerixafor_injection_solu_bb8e1167::1`)

> Plerixafor injection is indicated in combination with filgrastim to mobilize hematopoietic stem cells (HSCs) to the peripheral blood for collection and subsequent autologous transplantation in patients with non-Hodgkin’s lymphoma (NHL) or multiple myeloma (MM).

**[3] trial registry record · Revlimid® as Consolidation Treatment Chronic Lymphocytic Leukemia (NCT01600053) — Conditions** (`clinical_trials/leukemia_revlimid_as_consolidation_treatment_chronic_lymphocyti_nct01600053::2`)

> The record lists these conditions: Chronic Lymphocytic Leukemia. Registry keywords: Chronic; Lymphocytic; Leukemia.

**[4] trial registry record · Lenalidomide (Revlimid) in Chronic Lymphocytic Leukemia (CLL) (NCT00267059) — Conditions** (`clinical_trials/leukemia_lenalidomide_revlimid_in_chronic_lymphocytic_leukemia_nct00267059::2`)

> The record lists these conditions: Chronic Lymphocytic Leukemia; Leukemia. Registry keywords: Chronic Lymphocytic Leukemia; Lenalidomide; Revlimid; CLL.

**[5] clinical reference · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Health Professional Version — Key References for Chronic Lymphocytic Leukemia Treatment** (`clinical_reference/pdq_leukemia_cll_treatment::71`)

> - Seymour JF, Kipps TJ, Eichhorst BF, et al.: Four-year analysis of Murano study confirms sustained benefit of time-limited venetoclax-rituximab (VenR) in relapsed/refractory (R/R) chronic lymphocytic leukemia (CLL). [Abstract] Blood 134 (Suppl 1): A-355, 2019.Cited in: - Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia - Seymour JF, Kipps TJ, Eichhorst B, et al.: Venetoclax-Rituximab in Relapsed or Refractory Chronic Lymphocytic Leukemia. N Engl J Med 378 (12): 1107-1120, 2018. [PUBMED Abstract] Cited in: - Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia - Shanafelt TD, Wang XV, Kay NE, et al.: Ibrutinib-Rituximab or Chemoimmunotherapy for Chronic Lymphocytic Leukemia. N Engl J Med 381 (5): 432-443, 2019. [PUBMED Abstract]Cited in: - Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia - Shanafelt TD, Wang V, Kay NE, et al.: Ibrutinib and rituximab provides superior clinical outcome compared to FCR in younger patients with chronic lymphocytic leukemia (CLL): extended follow-up from the E1912 trial. [Abstract] Blood 134 (Suppl 1): A-33, 2019.Cited in: - Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia - Al-Sawaf O, Zhang C, Tandon M, et al.: Venetoclax plus obinutuzumab versus chlorambucil plus obinutuzumab for previously untreated chronic lymphocytic leukaemia (CLL14): follow-up results from a multicentre, open-label, randomised, phase 3 trial. Lancet Oncology 21 (9): 1188-1200, 2020. [PUBMED Abstract]Cited in: - Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia

**[6] trial registry record · Tafasitamab With Acalabrutinib and Venetoclax for the Treatment of Chronic Lymphocytic Leukemia/Small Lymphocytic Lymphoma (NCT07582159) — Introduction** (`clinical_trials/leukemia_tafasitamab_with_acalabrutinib_and_venetoclax_for_the_nct07582159::0`)

> > Source: https://clinicaltrials.gov/study/NCT07582159
> > ClinicalTrials.gov study registry record (U.S. National Library of Medicine). Public domain (U.S. Government work).
> > Registry identifier: NCT07582159
> > Record status: Recruiting; Interventional, Phase2
> > Lead sponsor: City of Hope Medical Center
> > This is a record of what a study was registered to do. It is NOT clinical guidance, NOT a finding, and the eligibility criteria below are the criteria the record lists for that study - not an assessment of any reader. Not medical advice.
> > Trimmed to ~1800 words.

**[7] trial registry record · Tafasitamab With Acalabrutinib and Venetoclax for the Treatment of Chronic Lymphocytic Leukemia/Small Lymphocytic Lymphoma (NCT07582159) — Conditions** (`clinical_trials/leukemia_tafasitamab_with_acalabrutinib_and_venetoclax_for_the_nct07582159::2`)

> The record lists these conditions: Chronic Lymphocytic Leukemia; Chronic Lymphocytic Leukemia/Small Lymphocytic Lymphoma; Small Lymphocytic Lymphoma.

**[8] clinical reference · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia > Treatment Options for Symptomatic or Progressive Chronic Lymphocytic Leukemia (CLL)** (`clinical_reference/pdq_leukemia_cll_treatment::57`)

> In summary, these trials establish the use of venetoclax with obinutuzumab or rituximab, or the use of ibrutinib, acalabrutinib, or zanubrutinib as first-line therapy in patients with previously untreated CLL. A lower rate of atrial fibrillation occurs with acalabrutinib or zanubrutinib than with ibrutinib. Unlike ibrutinib or acalabrutinib, which are given continuously until relapse, venetoclax may be stopped after 12 months, with durable maintenance of remission. Venetoclax, ibrutinib, acalabrutinib, or zanubrutinib can be readministered with success, if needed. These targeting drugs are also effective for patients with TP53 pathogenic variants. Different regimens of these drugs, as standalone agents or in combinations, with or without obinutuzumab, need to be evaluated in prospective randomized trials. Several provocative phase II and III trials with these combinations have resulted in unprecedented rates of MRD-negative disease which appear more durable; whether this results in any clinical advantage to a more sequential approach requires prospective randomized trials. The National Comprehensive Cancer Network has listed the combination of venetoclax and ibrutinib as a first-line treatment option for patients with previously untreated CLL. The considerable financial toxicity of these combinations mandates verification of superior efficacy. These trials further establish the rationale for a chemotherapy-free approach for first-line therapy for CLL instead of the previous standard of BR and FCR (which proved more efficacious than chlorambucil regimens). Patients at

**[9] clinical reference · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Recurrent or Refractory Chronic Lymphocytic Leukemia > Treatment Options for Recurrent or Refractory Chronic Lymphocytic Leukemia (CLL)** (`clinical_reference/pdq_leukemia_cll_treatment::59`)

> The same regimens considered for first-line therapy for patients with CLL can be readministered in a sequential fashion. These regimens are described in more detail under first-line therapy. For more information, see the Treatment of Symptomatic or Progressive CLL section.
> 
> - Bruton tyrosine kinase (BTK) inhibitors (acalabrutinib, zanubrutinib, or ibrutinib).
> - Venetoclax with initial use of obinutuzumab or rituximab.
> - Bendamustine and rituximab (BR).
> - Fludarabine, cyclophosphamide, and rituximab (FCR).
> - BTK inhibitor (ibrutinib or acalabrutinib) plus venetoclax.
> - R-CHOP (rituximab, cyclophosphamide, doxorubicin, vincristine, and prednisone) (only if Richter syndrome with histological progression is suspected clinically).
> 
> In the relapsed setting, venetoclax showed similar efficacy and safety even after previous therapy with ibrutinib or idelalisib (the phosphatidylinositol 3-kinase [PI3K] delta inhibitor).
> 
> Similarly, in a trial reported in abstract form, ibrutinib and acalabrutinib showed similar efficacy and safety after previous therapy with venetoclax. Sequencing these novel agents showed efficacy in the relapsed/refractory setting.
> 
> **Noncovalent BTK inhibitors.**
> 
> Unlike other BTK inhibitors (ibrutinib, acalabrutinib, and zanubrutinib), pirtobrutinib binds to BTK in a noncovalent manner.

**[10] clinical reference · Chronic Lymphocytic Leukemia Treatment (PDQ®) - Health Professional Version — Treatment of Symptomatic or Progressive Chronic Lymphocytic Leukemia > Treatment Options for Symptomatic or Progressive Chronic Lymphocytic Leukemia (CLL)** (`clinical_reference/pdq_leukemia_cll_treatment::43`)

> The following regimens are considered first-line treatment approaches for patients with CLL who are experiencing symptomatic progression:
> 
> - Bruton tyrosine kinase (BTK) inhibitors (acalabrutinib, zanubrutinib, or ibrutinib).
> - Venetoclax with initial use of obinutuzumab or rituximab.
> - Bendamustine and rituximab (BR).
> - Fludarabine, cyclophosphamide, and rituximab (FCR).
> - BTK inhibitor (ibrutinib or acalabrutinib) plus venetoclax.
> - R-CHOP (rituximab, cyclophosphamide, doxorubicin, vincristine, and prednisone) (only if Richter syndrome with histological progression is suspected clinically).
> 
> Several large prospective clinical trials have compared these approaches. A chemotherapy-free approach for first-line therapy is usually preferred for most patients, but it is mandatory for patients with del(17p) or TP53-altered disease.
> 
> **BTK inhibitors.**
> 
> **Ibrutinib versus zanubrutinib.**
> 
> Evidence (ibrutinib vs. zanubrutinib):
> 
> - A prospective randomized trial of 652 patients with relapsed or refractory CLL compared ibrutinib and zanubrutinib.
> - ...
> 
> **Ibrutinib versus acalabrutinib.**
> 
> Evidence (ibrutinib vs. acalabrutinib):
> 
> - A prospective randomized trial of 533 previously untreated patients compared the BTK inhibitors acalabrutinib and ibrutinib.
> - ...
> 
> **Ibrutinib versus ibrutinib plus rituximab versus BR.**
> 
> Evidence (ibrutinib vs. ibrutinib plus rituximab vs. BR):
> 
> - A prospective trial included 547 previously untreated patients aged 65 years or older. Patients were randomly assigned to receive BR, ibrutinib alone, or ibrutinib plus rituximab.
> - ...
> 
> **Ibrutinib versus rituximab plus ibrutinib.**
> 
> Evidence (ibrutinib vs. rituximab plus ibrutinib):


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: Plerixafor injection is used in combination with filgrastim to mobilize hematopoietic stem cells (HSCs) to the peripheral blood for collection and subsequent autologous transplantation in patients with non-Hodgkin’s lymphoma (NHL) or multiple myeloma (MM) [2]. Clinically significant adverse reactions discussed for plerixafor include anaphylactic shock and hypersensitivity reactions, potential for tumor cell mobilization in leukemia patients, increased circulating leukocytes and decreased platelet counts, potential for tumor cell mobilization, and splenic enlargement [1]. Trial registry records list conditions such as chronic lymphocytic leukemia and small lymphocytic lymphoma for studies investigating treatments like Revlimid and tafasitamab with acalabrutinib and venetoclax [3][4][6][7].

### b-num-02 · large · section “Clinical Reference (PDQ Health Professional Version)”

Question: What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version?

Topic query: `What percentage does this document state for Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version? Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypop`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) - Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers are referred to as head and neck squamous cell cancers. - Oral cavity squamous cell cancers commonly arise from mucosal surfaces lining the oral cavity, while pharyngeal cancers are categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers based on anatomical landmarks. - The summary states there is inadequate evidence to establish whether screening results in a decrease in mortality from oral cavity and nasopharyngeal cancers, with no evidence of benefit and harms that have not been quantified. - The sole randomized controlled trial evaluating systemat

**[1] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Overview** (`clinical_reference/pdq_head_and_neck_oral_screening::1`)

> Go to Patient Version
> 
> Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers may be referred to as head and neck squamous cell cancers. Oral cavity squamous cell cancers most commonly arise from the mucosal surfaces lining the oral cavity. Pharyngeal squamous cell cancers can be categorized into nasopharyngeal, oropharyngeal, and hypopharyngeal cancers on the basis of anatomical landmarks. Figure 1 shows the anatomy of the pharynx.
> 
> Note: The Overview section summarizes the published evidence on this topic. The rest of the summary describes the evidence in more detail.
> 
> Other PDQ summaries on Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention and Lip and Oral Cavity Cancer Treatment are also available.

**[2] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Harm Associated With Screening** (`clinical_reference/pdq_head_and_neck_oral_screening::19`)

> Harms associated with screening for oral cavity squamous cell cancers are poorly studied in any quantifiable way. However, there are some unavoidable harms that would be associated with routine screening, including:
> 
> - Unnecessary treatment of lesions that would not have progressed (overdiagnosis).
> - Psychological consequences of false-positive tests.
> 
> An additional potential harm is misdiagnosis and resulting under- or overtreatment, given the subjective pathology judgments in the reading of biopsies of oral lesions. When 87 biopsy diagnoses of oral lesions were compared between 21 local pathologists and double-reading by two of three central pathologists in a multicenter study of patients with prior upper aerodigestive tract cancers, agreement was only fair to good (kappa-weighted statistic, 0.59; 95% confidence interval [CI], 0.45–0.72). In a bivariate categorization of carcinoma in situ plus carcinoma versus less serious lesions, the agreement was poor, but with very wide CIs (kappa statistic, 0.39; 95% CI, -0.12 to -0.97). The investigators in the same study analyzed an agreement between the local and central pathologists on clinically normal tissue adjacent to 67 biopsied, clinically suspicious lesions. The agreement on clinically normal tissue was better than for visibly abnormal lesions, but still not in the excellent range (kappa-weighted statistic, 0.75; 95% CI, 0.64–0.86).

**[3] clinical reference · Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention (PDQ®) - Health Professional Version — Overview** (`clinical_reference/pdq_head_and_neck_oral_prevention::1`)

> Go to Patient Version
> 
> Note: The Overview section summarizes the published evidence on this topic. The rest of the summary describes the evidence in more detail.
> 
> Oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers may be referred to as head and neck squamous cell cancers. Head and neck squamous cell cancers most commonly arise from the mucosal surfaces lining the oral cavity, oropharynx, hypopharynx, and larynx. Anatomically, the pharynx includes the nasopharynx, oropharynx, and hypopharynx, but cancers in these sites have distinct clinical and epidemiologic characteristics. Thus, it is inappropriate to group them together. For more information, see the following PDQ summaries:
> 
> - Laryngeal Cancer Treatment
> - Lip and Oral Cavity Cancer Treatment
> - Nasopharyngeal Carcinoma Treatment
> - Oropharyngeal Cancer Treatment
> 
> Figure 1 shows the anatomy of the pharynx.

**[4] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers** (`clinical_reference/pdq_head_and_neck_oral_screening::13`)

> The routine examination of asymptomatic and symptomatic patients can lead to detection of earlier-stage cancers and premalignant lesions. There is no definitive evidence, however, to show that this screening can reduce oral cancer mortality, and there are no randomized controlled trials (RCTs) in any Western or other low-risk populations.

**[5] clinical reference · Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention (PDQ®) - Health Professional Version — Factors With Adequate Evidence of an Increased Risk of Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers > Tobacco Use** (`clinical_reference/pdq_head_and_neck_oral_prevention::12`)

> Tobacco use is implicated in most cases of oral cavity, oropharyngeal, hypopharyngeal, and laryngeal cancers. All forms of tobacco use (cigarettes, pipes, cigars, snuff, chewing tobacco, gutka [betel quid with tobacco added], and other smoked and smokeless products) increase the risk of these cancers. Epidemiological studies consistently demonstrate that cigarette smokers have a higher incidence of mortality from head and neck squamous cell cancers compared with lifetime nonsmokers, and there is general consensus that the relationship is causal. Risk for current smokers ranges from fourfold to fivefold for oral cavity, oropharyngeal, and hypopharyngeal cancers to tenfold for laryngeal cancer when compared with never-smokers. However, other epidemiological studies have observed smaller and larger increases in risk, with some variation by anatomic location. Betel-quid chewing is prevalent in many countries in south and southeast Asia, including China and India, and is an important risk factor for both oral cavity and oropharyngeal cancers.

**[6] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening > Screening for Oral Cavity Cancers** (`clinical_reference/pdq_head_and_neck_oral_screening::15`)

> Aside from the issues of generalizability to other populations and lack of an overall statistically significant result in cause-specific mortality, interpretation of the results is made difficult by serious lacks in methodological detail about the randomization process, allocation concealment, adjustment for clustering effect, and information about treatment. The total number of clusters randomized was small, and there were different distributions of income and household possessions between the two study arms. Withdrawals and dropouts were not clearly described. In summary, the sole randomized trial does not provide solid evidence of a cause-specific mortality benefit associated with systematic oral cavity visual examination.

**[7] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Risk Factors** (`clinical_reference/pdq_head_and_neck_oral_screening::6`)

> The primary risk factors for oral cavity cancers in American men and women are tobacco (including smokeless tobacco) use, alcohol use, betel-quid chewing, and human papillomavirus infection (HPV).
> 
> Risk factors for nasopharyngeal cancer include Epstein-Barr virus (EBV) persistent infection.
> 
> For more information about factors associated with an increased or decreased risk of oral cavity squamous cell cancers, see Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention and Lip and Oral Cavity Cancer Treatment.

**[8] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Evidence of Benefit Associated With Screening** (`clinical_reference/pdq_head_and_neck_oral_screening::10`)

> No population-based screening programs for oral cavity squamous cell cancers have been implemented in developed countries, although opportunistic screening or screening as part of a periodic health examination has been advocated for the oral cavity, which is the only site accessible without endoscopy.

**[9] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Overview > Benefits** (`clinical_reference/pdq_head_and_neck_oral_screening::2`)

> There is inadequate evidence to establish whether screening would result in a decrease in mortality from oral cavity and nasopharyngeal cancers.
> 
> Magnitude of Effect: No evidence of benefit, and harms have not been quantified.
> 
> - Study Design: Evidence obtained from one randomized controlled trial and observational studies.
> - Internal Validity: Poor.
> - Consistency: Not applicable (N/A).
> - External Validity: Poor.

**[10] clinical reference · Oral Cavity and Nasopharyngeal Cancers Screening (PDQ®) - Health Professional Version — Introduction** (`clinical_reference/pdq_head_and_neck_oral_screening::0`)

> > Source: https://www.cancer.gov/types/head-and-neck/hp/oral-screening-pdq
> > NCI PDQ(R) cancer information summary, health professional version. Public domain (U.S. Government work); PDQ is a registered trademark of NCI.
> > PDQ last updated: April 14, 2025.
> > Curated excerpt: all 5 content sections kept. Citations, reference lists, figures and trial listings removed. Not medical advice.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: When 87 biopsy diagnoses of oral lesions were compared between 21 local pathologists and double-reading by two of three central pathologists, the agreement had a kappa-weighted statistic of 0.59 with a 95% confidence interval of 0.45–0.72 [2]. For a bivariate categorization of carcinoma in situ plus carcinoma versus less serious lesions, the agreement had a kappa statistic of 0.39 with a 95% confidence interval of -0.12 to -0.97 [2]. When analyzing clinically normal tissue adjacent to 67 biopsied, clinically suspicious lesions, the agreement showed a kappa-weighted statistic of 0.75 with a 95% confidence interval of 0.64–0.86 [2].

### b-num-05 · large · section “Clinical Reference (PDQ Health Professional Version)”

Question: What dose does this document state for Lytenava (Bevacizumab-Vikg) Injection?

Topic query: `What dose does this document state for Lytenava (Bevacizumab-Vikg) Injection? Clinical Reference (PDQ Health Professional Version) The documentation specifies a recommended dose for Lytenava (Bevacizumab-Vikg) of 1.25 mg`

Original section (Small, unchanged):

> ## Clinical Reference (PDQ Health Professional Version) The documentation specifies a recommended dose for Lytenava (Bevacizumab-Vikg) of 1.25 mg (0.05 mL of 25 mg/mL) administered by intravitreal injection once monthly (approximately every 28 days) for neovascular (wet) age-related macular degeneration (nAMD). The label also describes the dosage form as a 1.25 mg (0.05 mL of 25 mg/mL) solution in a single-dose vial. This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.

**[1] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage Forms and Strengths** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::8`)

> Injection: 1.25 mg (0.05 mL of 25 mg/mL) colorless to light brown, opalescent solution for intravitreal injection in a single-dose vial.

**[2] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage and Administration** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::3`)

> **2.2 Neovascular (Wet) Age-Related Macular Degeneration (nAMD).** The recommended dose for LYTENAVA is 1.25 mg (0.05 mL of 25 mg/mL) administered by intravitreal injection once monthly (approximately 28 days).

**[3] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Description** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::15`)

> Bevacizumab-vikg is a recombinant humanized IgG1 monoclonal antibody specific for human vascular endothelial growth factor (VEGF). Bevacizumab-vikg has a molecular weight of approximately 149 kDa (kilodaltons) and was produced using recombinant CHO cells.
> LYTENAVA (bevacizumab-vikg) injection is a sterile, colorless to light brown, opalescent solution for intravitreal use. LYTENAVA does not contain an anti-microbial preservative.
> LYTENAVA is supplied in a single-dose vial designed to deliver 0.05 mL of 25 mg/mL (1.25 mg) aqueous solution that also contains dibasic sodium phosphate (0.06 mg), monobasic sodium phosphate (0.29 mg), polysorbate 20 (0.02 mg), trehalose (2.71 mg), and Water for Injection. The pH is 6.

**[4] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Clinical Pharmacology > Pharmacokinetics** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::18`)

> Following intravitreal administration of LYTENAVA, the systemic exposure to bevacizumab-vikg is minimal. In 14 subjects who received a single 1.25 mg dose of LYTENAVA, the serum bevacizumab-vikg concentration was assessed up to Day 4. The serum bevacizumab-vikg concentrations gradually increased over time, so the highest concentrations observed were approximately at Day 4 (the last collection time) ranging from 33 to 270 ng/mL, which was <1% of the Cmax after intravenous infusion of 2 mg/kg bevacizumab-vikg. However, due to the limited sample collection, Cmax or AUC could not be adequately characterized.

**[5] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Indications and Usage** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::1`)

> LYTENAVA is indicated for the treatment of patients with neovascular (wet) age-related macular degeneration (nAMD).

**[6] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage and Administration** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::2`)

> **2.1 General Dosing Information.** FOR OPHTHALMIC INTRAVITREAL INJECTION. LYTENAVA must only be administered by a qualified physician.
> A 5-micron sterile filter needle (18-gauge x 1½-inch), a 1 mL syringe (with marking to measure 0.05 mL), and a 30-gauge x ½-inch sterile injection needle are needed.
> 
> **2.2 Neovascular (Wet) Age-Related Macular Degeneration (nAMD).** The recommended dose for LYTENAVA is 1.25 mg (0.05 mL of 25 mg/mL) administered by intravitreal injection once monthly (approximately 28 days).

**[7] clinical reference · Vegzelma (Bevacizumab-Adcd) Injection, Solution — Dosage Forms and Strengths** (`clinical_reference/label_bevacizumab_vegzelma_bevacizumab_adcd_injection_4cdcccda::8`)

> Injection: 100 mg/4 mL (25 mg/mL) or 400 mg/16 mL (25 mg/mL) clear to opalescent, colorless to pale brown solution in a single-dose vial.

**[8] clinical reference · Mvasi (Bevacizumab-Awwb) Injection, Solution — Dosage Forms and Strengths** (`clinical_reference/label_bevacizumab_mvasi_bevacizumab_awwb_injection_sol_0a562b4e::8`)

> Injection: 100 mg/4 mL (25 mg/mL) or 400 mg/16 mL (25 mg/mL) clear to slightly opalescent, colorless to pale yellow solution in a single-dose vial.

**[9] clinical reference · Lytenava (Bevacizumab-Vikg) Injection — Dosage and Administration** (`clinical_reference/label_bevacizumab_lytenava_bevacizumab_vikg_injection_7f9a3014::7`)

> **2.4 Administration.** The intravitreal injection procedure should be carried out under controlled aseptic conditions, which include the use of sterile gloves, a sterile drape, and a sterile eyelid speculum (or equivalent). Adequate anesthesia and a broad-spectrum microbicide should be given prior to injection.
> Prior to and 30 minutes following the intravitreal injection, patients should be monitored for elevation in intraocular pressure using tonometry. Monitoring may also consist of a check for perfusion of the optic nerve head immediately after the injection. Patients should also be monitored for and instructed to report any symptoms suggestive of endophthalmitis without delay following the injection.
> Each single-dose vial should only be used for the treatment of a single eye. If the contralateral eye requires treatment, a new vial should be used, and the sterile field, syringe, gloves, drapes, eyelid speculum, filter needle, and injection needles should be changed before LYTENAVA is administered to the other eye.

**[10] clinical reference · Jobevne (Bevacizumab-Nwgd) Injection — Dosage Forms and Strengths** (`clinical_reference/label_bevacizumab_jobevne_bevacizumab_nwgd_injection_70ab1de6::8`)

> Injection: 100 mg/4 mL (25 mg/mL) or 400 mg/16 mL (25 mg/mL) clear to slightly opalescent, colorless to pale brown solution in a single-dose vial.


Verifier outcome: **passed**; failed checks: none; calls: 1.

Summary: The recommended dose for Lytenava (Bevacizumab-Vikg) is 1.25 mg (0.05 mL of 25 mg/mL) given by intravitreal injection once monthly, which is approximately 28 days [2][6]. This recommended dose is for treating patients with neovascular (wet) age-related macular degeneration (nAMD) [2][5][6]. Additionally, the dosage form and strength is provided as an injection of 1.25 mg (0.05 mL of 25 mg/mL) in a single-dose vial [1].
