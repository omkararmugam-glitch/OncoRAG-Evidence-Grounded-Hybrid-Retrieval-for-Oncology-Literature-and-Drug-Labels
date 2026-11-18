# Corpus lint report

4,172 indexed documents, 85,323 chunks (archived documents are not indexed and are not linted). Counts are hits; the rate is documents with at least one hit over documents in that tier or source.

## Defect class by tier (documents affected / documents, hits)

| Class | clinical_reference | clinical_trials | patient_facing | research_literature | wikipedia_general | Total hits |
|---|---:|---:|---:|---:|---:|---:|
| budget_trim | 84/920 (9.1%), 563 | 0/1400 (0.0%), 0 | 77/197 (39.1%), 277 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 840 |
| table_spanning_cells | 127/920 (13.8%), 1,189 | 0/1400 (0.0%), 0 | 1/197 (0.5%), 1 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 1,190 |
| empty_brackets | 8/920 (0.9%), 10 | 29/1400 (2.1%), 29 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 17/254 (6.7%), 34 | 73 |

## Defect class by source (documents affected / documents)

| Class | clinicaltrials | dailymed | europepmc | legacy_header | medlineplus | pdq_catalog | wikipedia |
|---|---:|---:|---:|---:|---:|---:|---:|
| budget_trim | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 16/23 (69.6%) | 0/65 (0.0%) | 145/317 (45.7%) | 0/247 (0.0%) |
| table_spanning_cells | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 8/23 (34.8%) | 0/65 (0.0%) | 120/317 (37.9%) | 0/247 (0.0%) |
| empty_brackets | 29/1400 (2.1%) | 8/719 (1.1%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 0/317 (0.0%) | 17/247 (6.9%) |

## budget_trim

list items / table rows dropped by the per-document word budget (marker left)

Hits 840 in 161 documents. By kind: `list_cut_to_ellipsis` 735, `table_truncated` 105


Examples (cleaned text beside the raw source):

1. `list_cut_to_ellipsis` · `patient_facing/pdq_ovarian_child_ovarian_treatment`
   - cleaned: …ancer has spread to lymph nodes behind the peritoneum only.⏎- ...⏎⏎### Stage IV (also called stage 4) ovarian cancer⏎⏎In stag…
   - raw: (no word to anchor on)
2. `table_truncated` · `clinical_reference/pdq_bone_osteosarcoma_treatment`
   - cleaned: … | LOH18CR1 | IL-1/TNF signaling; RANKL signaling pathway |⏎(table truncated)⏎⏎## Cellular Classification of Osteosarcoma and UPS of Bone⏎…
   - raw:  Size of the primary tumor Presence of clinically detectable metastatic disease Surgical resectability of the primary tumor Degree of tumor necros
3. `list_cut_to_ellipsis` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: …the GHSG HD16 study when applied without radiation therapy.⏎- ...⏎⏎## Treatment of Early Unfavorable Classic HL⏎⏎Patients are…
   - raw: (raw not located: no locator for source 'legacy_header')
4. `table_truncated` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …lesions and lesions >5 mm | Intervene only if symptomatic |⏎(table truncated)⏎⏎## Special Considerations in Pediatric Populations⏎⏎There h…
   - raw:  vary by classification, intensity, and duration of cancer therapy. Table 1 shows examples of these oral complications. Table 1. Medically Necessary Oral Interventions, by Type of
5. `list_cut_to_ellipsis` · `clinical_reference/pdq_lymphoma_adult_hodgkin_treatment`
   - cleaned: …50% and median PFS was 4 to 8 months.(Level of evidence C3)⏎- ...⏎⏎**Brentuximab vedotin plus nivolumab.**⏎⏎Evidence (brentux…
   - raw: (no word to anchor on)
6. `table_truncated` · `clinical_reference/pdq_coping_feelings_anxiety_distress`
   - cleaned: …| Somatization, depression, anxiety, and general distress |⏎(table truncated)⏎⏎### Psychosocial Assessment⏎⏎When screening identifies dist…
   - raw: lf-report questionnaires have been used as screening instruments (see Table 1). In general, they also are better for ruling out distress and perform poorly at confirming distress. Thus
7. `list_cut_to_ellipsis` · `clinical_reference/pdq_leukemia_adult_aml_treatment`
   - cleaned: …-label, single-arm, phase II studies included 277 patients.⏎- ...⏎⏎**Clofarabine with or without cytarabine.**⏎⏎Evidence (clo…
   - raw: (no word to anchor on)
8. `table_truncated` · `clinical_reference/pdq_brain_child_cns_embryonal_treatment`
   - cleaned: …lastoma | Younger children with medulloblastoma | Surgery |⏎(table truncated)⏎⏎**Surgery.**⏎⏎Surgery is considered a standard part of trea…
   - raw: aged 1 to 9 years is fivefold to tenfold higher than in adults (see Table 1 ).[ 9 , 10 ] Table 1. Annual Incidence Rates for Childhood Central Nervous System Embryonal Tumo
9. `list_cut_to_ellipsis` · `clinical_reference/pdq_brain_child_ependymoma_treatment`
   - cleaned: …patients aged 1 to 3 years and patients aged 3 to 21 years.⏎- ...⏎⏎### Follow-Up After Treatment⏎⏎Surveillance neuroimaging, …
   - raw: (no word to anchor on)
10. `table_truncated` · `clinical_reference/pdq_treatment_side_effects_constipation_gi_complications`
   - cleaned: …consequences; urgent intervention indicated |⏎| 5 | Death |⏎(table truncated)⏎⏎### Causes of Diarrhea⏎⏎In patients being treated for cance…
   - raw: d harder the stool becomes. Constipation may be annoying and uncomfortable, but fecal impaction can be life-threatening. Impaction is the accumulation of dry, hardened feces in th

## table_spanning_cells

a spanning table cell repeated once per column

Hits 1,190 in 128 documents. By kind: `adjacent_identical_cells` 1,190


Examples (cleaned text beside the raw source):

1. `adjacent_identical_cells` · `clinical_reference/pdq_treatment_side_effects_pain_pain`
   - cleaned: …-Related Physiological Change | Example of Affected Drugs |⏎| --- | --- |⏎| Decreased renal function | Increased accumulation of morp…
   - raw: (no word to anchor on)
2. `adjacent_identical_cells` · `clinical_reference/pdq_brain_adult_brain_treatment`
   - cleaned: …⏎| Desmoplastic infantile astrocytoma and ganglioglioma | X |   |   |   |⏎| Dysembryoplastic neuroepithelial tumor | X |   |   | …
   - raw: (no word to anchor on)
3. `adjacent_identical_cells` · `clinical_reference/pdq_skin_melanoma_treatment`
   - cleaned: …noma**⏎| Stage (TNM Staging Criteria) | Treatment Options |⏎| --- | --- |⏎| Stage 0 melanoma | Excision |⏎| Stage IA melanoma | Excis…
   - raw: (no word to anchor on)
4. `adjacent_identical_cells` · `clinical_reference/non_small_cell_lung_cancer`
   - cleaned: …ented in Table 5.⏎⏎**Table 5. Treatment Options for NSCLC**⏎| Stage (TNM Definitions) | Stage (TNM Definitions) | Treatment Options |⏎| --- | --- | --- |⏎| Occult NSCLC | Oc…
   - raw: (raw not located: no locator for source 'legacy_header')
5. `adjacent_identical_cells` · `clinical_reference/non_small_cell_lung_cancer`
   - cleaned: …l washings but not visualized by imaging or bronchoscopy. |⏎| T0 | T0 | No evidence of primary tumor. |⏎| Tis | Tis | Carcinoma in …
   - raw: (raw not located: no locator for source 'legacy_header')
6. `adjacent_identical_cells` · `clinical_reference/pdq_brain_adult_brain_treatment`
   - cleaned: … nerves |⏎| Schwannoma | X |   |   |   |⏎| Neurofibroma | X |   |   |   |⏎| Perineurioma | X | X | X |   |⏎| Malignant peripheral…
   - raw: (no word to anchor on)
7. `adjacent_identical_cells` · `clinical_reference/pdq_head_and_neck_adult_lip_mouth_treatment`
   - cleaned: …finition of Primary Tumor (T)**⏎| T Category | T Criteria |⏎| --- | --- |⏎| TX | Primary tumor cannot be assessed. |⏎| Tis | Carcinom…
   - raw: (no word to anchor on)
8. `adjacent_identical_cells` · `clinical_reference/pdq_head_and_neck_adult_paranasal_sinus_treatment`
   - cleaned: …ion of Distant Metastasis (M)**⏎| M Category | M Criteria |⏎| --- | --- |⏎| M0 | No distant metastasis (no pathologic M0; use clinica…
   - raw: (no word to anchor on)
9. `adjacent_identical_cells` · `clinical_reference/pdq_treatment_side_effects_cancer_symptom_clusters`
   - cleaned: …| X |   |⏎| Quality of life | X |   |   |   | X | X |   | X |   |   |⏎| Symptom Clusters | Symptom Clusters | Symptom Clusters | …
   - raw: (no word to anchor on)
10. `adjacent_identical_cells` · `clinical_reference/melanoma`
   - cleaned: … | M Category (Anatomic Site/LDH Level) |⏎| --- | --- | --- | --- | --- |⏎| IA | T1a, N0, M0 | T1a = <0.8 mm/without ulceration. | N0…
   - raw: (raw not located: no locator for source 'legacy_header')

## empty_brackets

brackets left empty after a template or reference was removed

Hits 73 in 54 documents. By kind: `empty_pair` 73


Examples (cleaned text beside the raw source):

1. `empty_pair` · `wikipedia_general/therapeutic_index`
   - cleaned: …## Drug development⏎⏎A low efficacy-based therapeutic index () and a high safety-based therapeutic index () are preferable…
   - raw: (no word to anchor on)
2. `empty_pair` · `clinical_trials/leukemia_repeat_dose_of_forodesine_hydrochloride_bcx_1777_infus_nct00095381`
   - cleaned: …. Allocation: Non randomized. Masking: None. Enrollment: 20 (). Start date: 2004-03. Completion date: 2007-12.⏎⏎## Conditi…
   - raw: (no word to anchor on)
3. `empty_pair` · `wikipedia_general/therapeutic_index`
   - cleaned: …ve safety. Nevertheless, the safety-based therapeutic index () is still useful as it can be considered an upper bound of t…
   - raw: (no word to anchor on)
4. `empty_pair` · `wikipedia_general/carcinoma`
   - cleaned: …- () Linitis plastica⏎- () Vipoma⏎- () Cholangiocarcinoma⏎- () Hepatocellular carcinoma, NOS⏎- () Adenoid cystic carcinoma…
   - raw: (no word to anchor on)
5. `empty_pair` · `clinical_trials/lymphoma_reproducibility_of_an_immobilization_device_bodyfix_ho_nct00232440`
   - cleaned: …. Allocation: Non randomized. Masking: None. Enrollment: 20 (). Start date: 2003-01. Completion date: 2009-06.⏎⏎## Conditi…
   - raw: (no word to anchor on)
6. `empty_pair` · `wikipedia_general/colonoscopy`
   - cleaned: Colonoscopy () or coloscopy () is a medical procedure involving the endoscopic examination…
   - raw: (no word to anchor on)
7. `empty_pair` · `clinical_trials/sarcoma_phase_ii_study_of_zidovudine_and_recombinant_alpha_2a_nct00000687`
   - cleaned: …. Primary purpose: Treatment. Masking: None. Enrollment: 60 (). Completion date: 1993-07.⏎⏎## Conditions⏎⏎The record lists…
   - raw: (no word to anchor on)
8. `empty_pair` · `clinical_reference/label_ado_trastuzumab_emtansine_kadcyla_ado_trastuzumab_emtansine_in_23f3c1f4`
   - cleaned: …ts of these risks and the need for effective contraception. (,)⏎⏎## Indications and Usage⏎⏎**1.1 Metastatic Breast Cancer (…
   - raw: (no word to anchor on)
9. `empty_pair` · `clinical_trials/general_study_of_radioiodine_131_i_uptake_following_administra_nct00001730`
   - cleaned: …. Phase: Phase4. Primary purpose: Treatment. Enrollment: 20 (). Start date: 1997-12. Completion date: 2000-04.⏎⏎## Conditi…
   - raw: (no word to anchor on)
10. `empty_pair` · `wikipedia_general/erythropoietin`
   - cleaned: …⏎Exogenous erythropoietin, recombinant human erythropoietin (), is produced by recombinant DNA technology in cell culture …
   - raw: (no word to anchor on)
