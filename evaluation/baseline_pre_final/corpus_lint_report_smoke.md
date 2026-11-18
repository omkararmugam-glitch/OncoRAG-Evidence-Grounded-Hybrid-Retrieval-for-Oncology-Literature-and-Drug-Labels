# Corpus lint report

300 indexed documents, 9,599 chunks (archived documents are not indexed and are not linted). Counts are hits; the rate is documents with at least one hit over documents in that tier or source.

## Defect class by tier (documents affected / documents, hits)

| Class | clinical_reference | Total hits |
|---|---:|---:|
| boilerplate | 3/300 (1.0%), 3 | 3 |
| encoding | 0/300 (0.0%), 0 | 0 |
| unit_spacing | 67/300 (22.3%), 902 | 902 |
| dashes | 51/300 (17.0%), 56 | 56 |
| word_damage | 22/300 (7.3%), 49 | 49 |
| duplicates | 264/300 (88.0%), 1,936 | 1,936 |
| structure | 200/300 (66.7%), 389 | 389 |
| metadata | 4/300 (1.3%), 4 | 4 |
| truncation | 292/300 (97.3%), 1,376 | 1,376 |
| overlap | 298/300 (99.3%), 5,152 | 5,152 |
| preservation | 227/300 (75.7%), 227 | 227 |

## Defect class by source (documents affected / documents)

| Class | dailymed | unknown |
|---|---:|---:|
| boilerplate | 0/296 (0.0%) | 3/4 (75.0%) |
| encoding | 0/296 (0.0%) | 0/4 (0.0%) |
| unit_spacing | 67/296 (22.6%) | 0/4 (0.0%) |
| dashes | 49/296 (16.6%) | 2/4 (50.0%) |
| word_damage | 22/296 (7.4%) | 0/4 (0.0%) |
| duplicates | 260/296 (87.8%) | 4/4 (100.0%) |
| structure | 196/296 (66.2%) | 4/4 (100.0%) |
| metadata | 0/296 (0.0%) | 4/4 (100.0%) |
| truncation | 288/296 (97.3%) | 4/4 (100.0%) |
| overlap | 294/296 (99.3%) | 4/4 (100.0%) |
| preservation | 227/296 (76.7%) | 0/4 (0.0%) |

## boilerplate

link/footer/navigation text and repeated no-claim lines

Hits 3 in 3 documents. By kind: `go_to_version` 3


Examples (cleaned text beside the raw source):

1. `go_to_version` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: ## General Information About Hodgkin Lymphoma (HL)⏎⏎Go to Patient Version⏎⏎### Incidence and Mortality⏎⏎Estimated new cases and deaths…
   - raw: (raw not located: no manifest row)
2. `go_to_version` · `clinical_reference/acute_myeloid_leukemia`
   - cleaned: ## General Information About Acute Myeloid Leukemia (AML)⏎⏎Go to Patient Version⏎⏎AML is also called acute myelogenous leukemia and acute non…
   - raw: (raw not located: no manifest row)
3. `go_to_version` · `clinical_reference/colon_cancer`
   - cleaned: ## General Information About Colon Cancer⏎⏎Go to Patient Version⏎⏎Cancer of the colon is a highly treatable and often curable…
   - raw: (raw not located: no manifest row)

## encoding

mojibake, U+FFFD, lost-symbol question marks, entities, ligatures, control characters

Hits 0 in 0 documents. By kind: none


## unit_spacing

lost superscripts, split units, number-unit separation, chunk-boundary splits

Hits 902 in 67 documents. By kind: `lost_superscript_m2` 678, `lost_superscript_m2_glued` 180, `lost_exponent_10` 28, `boundary_number_unit_split` 16


Examples (cleaned text beside the raw source):

1. `lost_superscript_m2` · `clinical_reference/label_cisplatin_cisplatin_injection_b2b029f5`
   - cleaned: …Cisplatin injection has been administered at 50 mg/m 2to 70 mg/m 2intravenously per cycle once every 3 to 4 weeks. For heavily…
   - raw:  o Advanced testicular cancer: 20 mg/m2 daily for 5 days per cycle ( 2.2 ) o Advanced ovarian cancer: 75
2. `lost_superscript_m2_glued` · `clinical_reference/label_carmustine_carmustine_kit_11c3fad8`
   - cleaned: …ion is dose-related. Patients receiving greater than 1400 mg/m 2cumulative dose are at significantly higher risk than those …
   - raw: e-related pulmonary toxicity. Patients receiving greater than 1400 mg/m 2 cumulative dose are at significantly higher risk than those receiving less. Delayed pulmonary toxicity can o
3. `lost_exponent_10` · `clinical_reference/label_cladribine_cladribine_injection_solution_71c39b37`
   - cleaned: …d with 10% initially and thrombocytopenia (Platelets < 20 × 10 9/L) developed in 12% of patients, compared to 4% in whom it wa…
   - raw: ls and recovery of the hemoglobin to 12 g/dL, platelet count to 100 × 10 9 /L, and absolute neutrophil count to 1500 × 10 6 /L. A good partial response (GPR) required the sam
4. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_bb1cb8ea` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_bb1cb8ea::5`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
5. `lost_superscript_m2` · `clinical_reference/label_bexarotene_bexarotene_capsule_f9514265`
   - cleaned: … contrast, in patients with CTCL receiving greater than 300 mg/m 2/day, the incidence of NCI Grade 3 or 4 elevated triglycerid…
   - raw:  The recommended initial dose of bexarotene capsules is 300 mg/m 2 /day (see Table 1). Bexarotene capsules should be taken as a single oral daily dose with a meal. For precauti
6. `lost_superscript_m2_glued` · `clinical_reference/label_fludarabine_fludarabine_phosphate_injection_solu_291f6ee2`
   - cleaned: …ase progression, in combination with cyclophosphamide 250 mg/m 2administered intravenously daily for three days (Days 1 to 3…
   - raw:  with Cyclophosphamide and Rituximab: The recommended dosage is 25 mg/m 2 administered intravenously over 30 minutes daily for the first three days (Days 1 to 3) of each 28-day cycle 
7. `lost_exponent_10` · `clinical_reference/label_eltrombopag_eltrombopag_eltrombopag_tablet_film_9760d6fb`
   - cleaned: …eve the target platelet count greater than or equal to 50 x 10 9/L as necessary. Do not exceed a dose of 150 mg daily. Monitor…
   - raw: stry. Adjust to maintain platelet count greater than or equal to 50 x 10 9 /L. Do not exceed 75 mg per day. (2.1, 8.6 , 8.7) 
8. `boundary_number_unit_split` · `clinical_reference/label_fam_trastuzumab_deruxtecan_enhertu_fam_trastuzumab_deruxtecan_n_7e67e73e` · chunk `clinical_reference/label_fam_trastuzumab_deruxtecan_enhertu_fam_trastuzumab_deruxtecan_n_7e67e73e::23`
   - cleaned: vanced or Metastatic Gastric Cancer (6.4 ‖ mg/kg) In patients with locall
   - raw:  HER2-Positive Locally Advanced or Metastatic Gastric Cancer as monotherapy for the treatment of adult patie
9. `lost_superscript_m2` · `clinical_reference/label_efbemalenograstim_ryzneuta_efbemalenograstim_alfa_vuxw_290ed754`
   - cleaned: …UTA to pegfilgrastim. Study GC-627-05 employed docetaxel 75 mg/m 2 and cyclophosphamide 600 mg/m 2 administered every 21 days …
   - raw: h metastatic or non-metastatic breast cancer receiving doxorubicin 60 mg/m 2 and docetaxel 75 mg/m 2 every 21 days (Study GC-627-04). A total of 122 female patients were randomized 
10. `lost_superscript_m2_glued` · `clinical_reference/label_anastrozole_anastrozole_tablet_362034e9`
   - cleaned: …mg/kg/day (about 16 times the recommended human dose on a mg/m 2basis).⏎⏎## Use in Specific Populations > Pediatric Use⏎⏎Cli…
   - raw:  equal to or greater than 16 times the recommended human dose on a mg/m 2 basis. Advise pregnant women and females of reproductive potential of the potential risk to a fetus. Advise f

## dashes

dash/hyphen/space variants; documents mixing range dashes

Hits 56 in 51 documents. By kind: `rare_non-breaking_hyphen` 31, `mixed_range_dashes` 22, `rare_hyphen_U+2010` 2, `rare_figure_dash` 1

- character_counts: `{"en dash": 506, "minus sign": 36, "thin space": 7, "em dash": 32, "figure dash": 3, "non-breaking hyphen": 204, "hyphen U+2010": 4}`
- per_source: `{"unknown": {"en dash": 140, "minus sign": 22, "thin space": 7, "em dash": 3, "figure dash": 3}, "dailymed": {"em dash": 29, "en dash": 366, "minus sign": 14, "non-breaking hyphen": 204, "hyphen U+2010": 4}}`

Examples (cleaned text beside the raw source):

1. `mixed_range_dashes` · `clinical_reference/label_denosumab_bilprevda_denosumab_injection_soluti_b1f0590e`
   - cleaned: …ric patients except in skeletally mature adolescents (aged 12–16 years) with giant cell tumor of bone. Bilprevda is recomme…
   - raw: gical resection is likely to result in severe morbidity. ( 1.2 , 14.3 ) Treatment of hypercalcemia of malignancy refractory to bisphosphonat
2. `rare_figure_dash` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: …atients with early-stage disease investigated the use of PET‒computed tomography (CT) scans to modify therapy.⏎  - Among …
   - raw: (raw not located: no manifest row)
3. `rare_non-breaking_hyphen` · `clinical_reference/label_belantamab_mafodotin_blenrep_belantamab_mafodotin_injecti_aef7c34c`
   - cleaned: …almic exams, including slit lamp exam and assessment of best‑corrected visual acuity (BCVA), should be conducted by an ey…
   - raw: (no word to anchor on)
4. `rare_hyphen_U+2010` · `clinical_reference/label_belinostat_beleodaq_belinostat_injection_powder_2e8ef36b`
   - cleaned: …gree of liver dysfunction, but were unchanged for Cmax, half‐life and apparent volume of distribution. Mean belinostat cl…
   - raw: (no word to anchor on)
5. `mixed_range_dashes` · `clinical_reference/label_alectinib_alecensa_alectinib_hydrochloride_cap_42c49deb`
   - cleaned: … patients treated with ALECENSA. Three patients with Grades 3–4 AST/ALT elevations had drug-induced liver injury (documente…
   - raw:  Capsules: 150 mg ( 3 ) 4 CONTRAINDICATIONS None. 
6. `rare_non-breaking_hyphen` · `clinical_reference/label_busulfan_busulfex_busulfan_injection_5cb9d285`
   - cleaned: … lower) intravenously via a central venous catheter as a two‑hour infusion every six hours for four consecutive days for …
   - raw: (no word to anchor on)
7. `rare_hyphen_U+2010` · `clinical_reference/label_cemiplimab_libtayo_cemiplimab_rwlc_injection_4347ae1f`
   - cleaned: …all Cell Lung Cancer.** LIBTAYO in combination with platinum‐based chemotherapy is indicated for the first‐line treatment…
   - raw: (no word to anchor on)
8. `rare_non-breaking_hyphen` · `clinical_reference/label_doxorubicin_doxorubicin_hydrochloride_injection_ed634b03`
   - cleaned: … Subcutaneous Tissue Disorders: erythema multiforme, Stevens‑Johnson syndrome, toxic epidermal necrolysis, lichenoid kera…
   - raw: (no word to anchor on)
9. `mixed_range_dashes` · `clinical_reference/label_exemestane_aromasin_exemestane_tablet_cf066b7a`
   - cleaned: … 0% of placebo treated patients in the 027 study. CTC grade 3–4 increases in bilirubin occurred in 0.9% of exemestane treat…
   - raw:  Tablets: 25 mg ( 3 ) 4 CONTRAINDICATIONS AROMASIN is contraindicated in patients with a known h
10. `rare_non-breaking_hyphen` · `clinical_reference/label_asparaginase_rylaze_asparaginase_erwinia_chrysant_857e53aa`
   - cleaned: …therapy. The patients had a median age of 11 years (range: 1‑25 years); the majority of patients were male (57%) and Whit…
   - raw: (no word to anchor on)

## word_damage

line-break hyphenation, fused or split words

Hits 49 in 22 documents. By kind: `digit_letter_glue` 46, `fused_camel` 2, `letter_split` 1


Examples (cleaned text beside the raw source):

1. `digit_letter_glue` · `clinical_reference/label_doxorubicin_doxorubicin_hydrochloride_injection_55889588`
   - cleaned: …of doxorubicin hydrochloride liposome injection is 20 mg/m 2intravenously over 60 minutes every 21 days until disease progression or …
   - raw:  Ovarian cancer : 50 mg/m 2 intravenously every 4 weeks ( 2.2 ) AIDS-related K
2. `fused_camel` · `clinical_reference/label_busulfan_busulfan_injection_fe0ddd44`
   - cleaned: …nd appropriate standard pharmacokinetic formula:⏎Dose 1 AUC infinityCalculation: AUC infinity= AUC 0-6hr+AUC extrapolated, where AUC 0-6hri…
   - raw: (match not found in raw: this text is not in the raw download)
3. `letter_split` · `clinical_reference/label_everolimus_zortress_everolimus_tablet_e082a024`
   - cleaned: …s⏎Serious Infections⏎Kidney Graft Thrombosis [ see Warnings an d Precautions]⏎Hepatic Artery Thrombosis [ see Warnings and P…
   - raw: ghts do not include all the information needed to use ZORTRESS safely and effectively. See full prescribing information for ZORTRESS. ZORTRESS ® (everolimus) tablets, for 
4. `digit_letter_glue` · `clinical_reference/label_capecitabine_capecitabine_capecitabine_tablet_fil_3e7d6317`
   - cleaned: … or gastroesophageal junction adenocarcinoma is 1,000 mg/m 2orally twice daily for the first 14 days of each 21-day cycle unti…
   - raw:  • Single agent: 1,250 mg/m 2 twice daily orally for the first 14 days of each 21-day cycle for a maximum of 8 cycles. ( 2.1 ) In combination with Oxal
5. `fused_camel` · `clinical_reference/label_cyclophosphamide_cyclophosphamide_cyclophosphamide_fo_5bad5bfc`
   - cleaned: … of dermal exposure, always wear gloves when handling vials containingCyclophosphamide for Injection.⏎Cyclophosphamide for Injection⏎Intravenous A…
   - raw: e the risk of dermal exposure, always wear gloves when handling vials containingCyclophosphamide for Injection. Cyclophosphamide for Injection 
6. `digit_letter_glue` · `clinical_reference/label_dronabinol_syndros_dronabinol_solution_3cdcb4f5`
   - cleaned: … elderly patients, consider initiating SYNDROS at 2.1 mg/m 2once daily 1 to 3 hours prior to chemotherapy to reduce the risk…
   - raw: to tolerate 2.1 mg twice daily, consider initiating SYNDROS at 2.1 mg once daily one hour before dinner or at bedtime to reduce the risk of central nervous system (CNS) symptoms [see
7. `digit_letter_glue` · `clinical_reference/label_carboplatin_carboplatin_injection_48aa7ef3`
   - cleaned: …sly untreated patients consists of:⏎Carboplatin - 300 mg/m 2intravenously on day 1 every 4 weeks for 6 cycles (alternatively see).⏎Cy…
   - raw: ients with recurrent ovarian carcinoma at a dosage of 360 mg/m 2 intravenously on day 1 every 4 weeks (alternatively see Formula Dosing 
8. `digit_letter_glue` · `clinical_reference/label_allopurinol_allopurinol_tablet_156d743c`
   - cleaned: …00 mg to 800 mg orally daily⏎Pediatric patients - 100 mg/m 2orally every 8 hours to 12 hours (10 mg/kg/day, maximum 800 mg/day…
   - raw:  Patients with normal kidney function: Initial dosage is 100 mg orally daily. Increase by 100 mg weekly increments until serum uric acid of 6 mg/dl or less is reached (maximum 800 
9. `digit_letter_glue` · `clinical_reference/label_capecitabine_capecitabine_capecitabine_tablet_fil_3e7d6317`
   - cleaned: …dosage of capecitabine tablet is 1,000 mg/m 2or 1,250 mg/m 2orally twice daily for the first 14 days of a 21-day cycle until d…
   - raw:  • Single agent: 1,250 mg/m 2 twice daily orally for the first 14 days of each 21-day cycle for a maximum of 8 cycles. ( 2.1 ) In combination with Oxal
10. `digit_letter_glue` · `clinical_reference/label_docetaxel_beizray_docetaxel_injection_solution_3538b979`
   - cleaned: …r after doxorubicin 50 mg/m 2and cyclophosphamide 500 mg/m 2every 3 weeks for 6 courses. Prophylactic G-CSF may be used to mi…
   - raw: ications (e.g., anaphylaxis). Administer intravenously (IV) over 1 hr every 3 weeks. BC locally advance

## duplicates

repeated sentences/paragraphs inside a document; near-duplicate chunks across documents

Hits 1,936 in 264 documents. By kind: `exact_duplicate_chunk_across_documents` 1,201, `repeated_sentence_in_document` 735

- exact_duplicate_chunk_groups: 1,201
- exact_duplicate_chunks: 3,102
- near_duplicate_pairs: 4,074

Examples (cleaned text beside the raw source):

1. `repeated_sentence_in_document` · `clinical_reference/label_cladribine_cladribine_tablet_f1d650a5`
   - cleaned: x2: cladribine tablets are not recommended in patients with moderate to severe hepatic impairment child pugh score greater than 6
   - raw: (match not found in raw: this text is not in the raw download)
2. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_cyclophosphamide_cyclophosphamide_cyclophosphamide_fo_5bad5bfc` · chunk `clinical_reference/label_cyclophosphamide_cyclophosphamide_cyclophosphamide_fo_5bad5bfc::20`
   - cleaned: 2 chunks in 2 documents: 'Immune: immunosuppression, anaphylactic shock and hypersensitivity reaction. Infections: The following manifes'
   - raw:  Dosage and Administration ( 2.2 , 2.4 ) 9/2024 Warnings and Precautions, Embryo Fetal Toxicity ( 5.7 ) 9/2024 
3. `repeated_sentence_in_document` · `clinical_reference/label_belantamab_mafodotin_blenrep_belantamab_mafodotin_injecti_aef7c34c`
   - cleaned: x2: parenteral drug products should be inspected visually for particulate matter and discoloration prior to administration whenever solution and
   - raw: (match not found in raw: this text is not in the raw download)
4. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_carboplatin_carboplatin_injection_48aa7ef3` · chunk `clinical_reference/label_carboplatin_carboplatin_injection_48aa7ef3::26`
   - cleaned: 4 chunks in 4 documents: 'There is no known antidote for carboplatin injection overdosage. The anticipated complications of overdosage w'
   - raw: SP is platinum, diammine [1,1-cyclobutanedicarboxylato(2-)-0,0']-,(SP-4-2), and carboplatin, USP has the following structural formula: 
5. `repeated_sentence_in_document` · `clinical_reference/label_cladribine_cladribine_tablet_f1d650a5`
   - cleaned: x2: in patients with prior malignancy or with increased risk of malignancy evaluate the benefits and risks of the use of cladribine tablets on a
   - raw: (match not found in raw: this text is not in the raw download)
6. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_bexarotene_bexarotene_capsule_374c42b1` · chunk `clinical_reference/label_bexarotene_bexarotene_capsule_374c42b1::7`
   - cleaned: 2 chunks in 2 documents: 'If fasting triglycerides are elevated or become elevated during treatment, institute antilipemic therapy, and '
   - raw:  POLYSORBATE 20 
7. `repeated_sentence_in_document` · `clinical_reference/label_aprepitant_emend_aprepitant_capsule_emend_aprep_696f9e80`
   - cleaned: x2: nausea and vomiting associated with initial and repeat courses of moderately emetogenic cancer chemotherapy mec
   - raw: (match not found in raw: this text is not in the raw download)
8. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_docetaxel_docetaxel_docetaxel_anhydrous_inject_2992d633` · chunk `clinical_reference/label_docetaxel_docetaxel_docetaxel_anhydrous_inject_2992d633::11`
   - cleaned: 2 chunks in 2 documents: 'moderate neurosensory signs and/or symptoms during docetaxel injection therapy should have their dosage of doc'
   - raw: therapy who receive docetaxel as a single agent at a dose of 100 mg/m 2 [see Warnings and Precautions (5.1) ]. 
9. `repeated_sentence_in_document` · `clinical_reference/label_arsenic_trioxide_arsenic_trioxide_injection_solution_d1e2107c`
   - cleaned: x2: administer parenteral thiamine in patients with or at risk for thiamine deficiency
   - raw: (match not found in raw: this text is not in the raw download)
10. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_dexrazoxane_dexrazoxane_dexrazoxane_for_injectio_9cbd2987` · chunk `clinical_reference/label_dexrazoxane_dexrazoxane_dexrazoxane_for_injectio_9cbd2987::6`
   - cleaned: 2 chunks in 2 documents: 'Dexrazoxane for Injection is available in 500 mg single dose vials as sterile, pyrogen-free lyophilized.'
   - raw: st cancer who have received a cumulative doxorubicin dose of 300 mg/m 2 and who will continue to receive doxorubicin therapy to maintain tumor control. Do not use with the initiati

## structure

empty sections, orphan markers, ragged or flattened tables, orphan lead-ins

Hits 389 in 200 documents. By kind: `flattened_table_suspect` 245, `heading_without_content` 125, `orphan_lead_in_at_chunk_end` 17, `ragged_table` 1, `orphan_marker` 1

- tables_checked: 14

Examples (cleaned text beside the raw source):

1. `flattened_table_suspect` · `clinical_reference/label_epcoritamab_epkinly_epcoritamab_bysp_injection_s_d7836711`
   - cleaned: Serious infections, including opportunistic infections, were reported in 40% of patients with FL receiving EPKINLY monotherapy following the 2-step up dosage sc
   - raw: fections [see Adverse Reactions (6.1) ] . Serious infections, including opportunistic infections, were reported in 15% of patients with LBCL receiving EPKINLY at the recommended dosage schedule i
2. `ragged_table` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: 12 rows with column counts [2, 4]: | Stage | Stage Description | Illustration |
   - raw: (raw not located: no manifest row)
3. `heading_without_content` · `clinical_reference/label_cyclophosphamide_cyclophosphamide_capsule_b75d72ab`
   - cleaned: ## Clinical Pharmacology > Pharmacokinetics
   - raw:  Cyclophosphamide is genotoxic [see Nonclinical Toxicology (13.1) ] . Secondary malignancies (urinary tract cancer, myelodysplasia, acute leukemias, lymphoma
4. `orphan_marker` · `clinical_reference/label_amifostine_ethyol_amifostine_injection_a17563f2`
   - cleaned: '-'
   - raw: (no word to anchor on)
5. `orphan_lead_in_at_chunk_end` · `clinical_reference/acute_myeloid_leukemia` · chunk `clinical_reference/acute_myeloid_leukemia::38`
   - cleaned: ; one-sided P =.009).⏎- ...⏎⏎**Oral azacitidine.**⏎⏎Evidence (oral azacitidine): ‖ - In the multicenter, randomized, phase III RATIFY
   - raw: (raw not located: no manifest row)
6. `flattened_table_suspect` · `clinical_reference/label_dolasetron_anzemet_dolasetron_mesylate_tablet_f_201b0eb8`
   - cleaned: When oral dolasetron (200 mg once daily) was co-administered with cimetidine (300 mg four times daily) for 7 days, the systemic exposure (i.e., AUC) of hydrodol
   - raw: her drugs that prolong the QT c interval. When oral dolasetron (200 mg once daily) was co-administered with cimetidine (300 mg four times daily) for 7 days, the systemic exposur
7. `heading_without_content` · `clinical_reference/label_cabozantinib_cometriq_cabozantinib_kit_cometriq_c_1a0c3bea`
   - cleaned: ## Clinical Pharmacology > Pharmacokinetics
   - raw: ontinuation of the strong inhibitor [see Drug Interactions (7.1) , Clinical Pharmacology (12.3) ]. 
8. `orphan_lead_in_at_chunk_end` · `clinical_reference/breast_cancer` · chunk `clinical_reference/breast_cancer::11`
   - cleaned: obular carcinoma characteristics include, but are not limited to, the following: ‖ - Absence of E-cadherin expression, which can lead
   - raw: (raw not located: no manifest row)
9. `flattened_table_suspect` · `clinical_reference/label_everolimus_everolimus_tablet_5fb55800`
   - cleaned: Updated safety information from 111 patients treated with everolimus tablets for a median duration of 47 months identified the following additional notable adve
   - raw:  Updated safety information from 112 patients treated with Everolimus tablets for a median duration of 3.9 years identified the following addi
10. `heading_without_content` · `clinical_reference/label_blinatumomab_blincyto_blinatumomab_kit_38b482a8`
   - cleaned: ## Use in Specific Populations > Geriatric Use
   - raw:  tremor; the neurological toxicity profile varied by age group [see Use in Specific Populations (8.4 , 8.5) ] . Grade 3 or higher neurological toxicities following initiation of BLINCYTO administration oc

## metadata

missing or inconsistent licence, URL, title, tier, cancer type; source type

Hits 4 in 4 documents. By kind: `no_manifest_row` 4


Examples (cleaned text beside the raw source):

1. `no_manifest_row` · `clinical_reference/acute_myeloid_leukemia`
   - cleaned: clinical_reference/acute_myeloid_leukemia
   - raw: (raw not located: no manifest row)
2. `no_manifest_row` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: clinical_reference/hodgkin_lymphoma
   - raw: (raw not located: no manifest row)
3. `no_manifest_row` · `clinical_reference/colon_cancer`
   - cleaned: clinical_reference/colon_cancer
   - raw: (raw not located: no manifest row)
4. `no_manifest_row` · `clinical_reference/breast_cancer`
   - cleaned: clinical_reference/breast_cancer
   - raw: (raw not located: no manifest row)

## truncation

documents or chunks ending mid-sentence

Hits 1,376 in 292 documents. By kind: `chunk_ends_mid_sentence` 1,317, `document_ends_mid_sentence` 59


Examples (cleaned text beside the raw source):

1. `document_ends_mid_sentence` · `clinical_reference/label_degarelix_firmagon_degarelix_kit_ab11dd8a`
   - cleaned: …02/2020
   - raw: ons, Embryo-Fetal Toxicity ( 5.4 ) 02/2020 
2. `chunk_ends_mid_sentence` · `clinical_reference/label_brentuximab_vedotin_adcetris_brentuximab_vedotin_injecti_3904f8dd` · chunk `clinical_reference/label_brentuximab_vedotin_adcetris_brentuximab_vedotin_injecti_3904f8dd::30`
   - cleaned: … with etoposide (E), prednisone (P), and doxorubicin (A)/cyclophosphamide (C), prednisone (P), and dacarbazine
   - raw:  The safety and effectiveness of ADCETRIS in combination with etoposide (E), prednisone (P), and doxorubicin (A)/cyclophosphamide (C), prednisone (P), and dacarbazine (Dac) (AEPA/CAPDac) were asses
3. `document_ends_mid_sentence` · `clinical_reference/label_eltrombopag_eltrombopag_eltrombopag_tablet_film_9760d6fb`
   - cleaned: …n of Myelodysplastic Syndromes to Acute Myeloid Leukemia • Thrombotic/Thromboembolic Complications • Cataracts
   - raw:  • Increased Risk of Death and Progression of Myelodysplastic Syndromes to Acute Myeloid Leukemia. (5.3) • Thrombotic/Thromboembolic Co
4. `chunk_ends_mid_sentence` · `clinical_reference/label_arsenic_trioxide_arsenic_trioxide_injection_solution_d1e2107c` · chunk `clinical_reference/label_arsenic_trioxide_arsenic_trioxide_injection_solution_d1e2107c::4`
   - cleaned: …Table 3: Dose Reduction Levels for Hematologic and Nonhematologic Toxicities
   - raw:  Table 3: Dose Reduction Levels for Hematologic and Nonhematologic Toxicities 
5. `document_ends_mid_sentence` · `clinical_reference/label_aprepitant_emend_aprepitant_capsule_emend_aprep_696f9e80`
   - cleaned: …Effects of Aprepitant on the Pharmacokinetics of Other Drugs
   - raw: le 8. Table 8: Effects of Aprepitant on the Pharmacokinetics of Other Drugs 
6. `chunk_ends_mid_sentence` · `clinical_reference/label_capmatinib_tabrecta_capmatinib_tablet_film_coat_455892c3` · chunk `clinical_reference/label_capmatinib_tabrecta_capmatinib_tablet_film_coat_455892c3::3`
   - cleaned: …d, curved film-coated with beveled edges, unscored, debossed with ‘LO’ on one side and ‘NVR’ on the other side
   - raw:  150 mg: pale orange brown, ovaloid, curved film-coated with beveled edges, unscored, debossed with ‘DU’ on one side and ‘NVR’ on the other side 
7. `document_ends_mid_sentence` · `clinical_reference/label_everolimus_everolimus_tablet_59cb86d5`
   - cleaned: …Male Infertility
   - raw: ( 5.16 ) Male Infertility : Azoospermia or oligospermia may occur. ( 5.18 , 13.1 ) 
8. `chunk_ends_mid_sentence` · `clinical_reference/label_cladribine_cladribine_tablet_f1d650a5` · chunk `clinical_reference/label_cladribine_cladribine_tablet_f1d650a5::28`
   - cleaned: …Cardiac Failure
   - raw:  5.9 Cardiac Failure In clinical studies, one cladribine-treated patient experien
9. `document_ends_mid_sentence` · `clinical_reference/label_belinostat_beleodaq_belinostat_injection_powder_2e8ef36b`
   - cleaned: …This Patient Information has been approved by the U.S. Food and Drug Administration. Revised: Apr 2025
   - raw:  This Patient Information has been approved by the U.S. Food and Drug Administration. R
10. `chunk_ends_mid_sentence` · `clinical_reference/label_carboplatin_carboplatin_injection_solution_4c89cedc` · chunk `clinical_reference/label_carboplatin_carboplatin_injection_solution_4c89cedc::3`
   - cleaned: …ent platelet count and performance status are important prognostic factors for severity of myelosuppression in
   - raw:  Dose Adjustment Recommendations Pretreatment platelet count and performance status are important prognostic factors for severity of myelosuppression in previously treated pa

## overlap

chunks of one document sharing more than 60% of their words (measure only)

Hits 5,152 in 298 documents. By kind: `distant_pair` 3,021, `adjacent_pair` 2,131

- pairs: 5,152
- adjacent_pairs: 2,131

Examples (cleaned text beside the raw source):

1. `adjacent_pair` · `clinical_reference/label_atezolizumab_tecentriq_hybreza_atezolizumab_and_h_a617b089` · chunk `clinical_reference/label_atezolizumab_tecentriq_hybreza_atezolizumab_and_h_a617b089::7`
   - cleaned: 7 & 8: 1.00
   - raw:  Indications and Usage ( 1.7 ) 10/2026 
2. `distant_pair` · `clinical_reference/label_carboplatin_carboplatin_injection_48aa7ef3` · chunk `clinical_reference/label_carboplatin_carboplatin_injection_48aa7ef3::20`
   - cleaned: 20 & 24: 0.62
   - raw:  10 20 0.005 
3. `adjacent_pair` · `clinical_reference/label_clofarabine_clofarabine_injection_26b2de66` · chunk `clinical_reference/label_clofarabine_clofarabine_injection_26b2de66::14`
   - cleaned: 14 & 15: 0.74
   - raw: he same intravenous line. Administer subsequent cycles no sooner than 14 days from the starting day of the previous cycle and provided the patient’s ANC is ≥0.75 × 10 9 /L. 
4. `distant_pair` · `clinical_reference/label_cytarabine_cytarabine_injection_solution_bc2fa221` · chunk `clinical_reference/label_cytarabine_cytarabine_injection_solution_bc2fa221::24`
   - cleaned: 24 & 28: 1.00
   - raw:  the inactive metabolite 1-β-D-arabinofuranosyluracil (ara-U). Within 24 hours about 80 percent of the administered radioactivity can be recovered in the urine, approximately 90 perc
5. `adjacent_pair` · `clinical_reference/label_docetaxel_docetaxel_injection_81686d37` · chunk `clinical_reference/label_docetaxel_docetaxel_injection_81686d37::14`
   - cleaned: 14 & 15: 0.79
   - raw: Administration (2.7), Warnings and Precautions (5), Clinical Studies (14)] . For chemotherapy-naive patients, Docetaxel Injecti
6. `distant_pair` · `clinical_reference/label_atezolizumab_tecentriq_hybreza_atezolizumab_and_h_a617b089` · chunk `clinical_reference/label_atezolizumab_tecentriq_hybreza_atezolizumab_and_h_a617b089::14`
   - cleaned: 14 & 18: 0.71
   - raw: apy for adult patients with stage II to IIIA [see Clinical Studies (14.1) ] non-small cell lung cancer (NSCLC) whose tumors have PD-L1 expression on ≥ 1% of tumor cells, as determ
7. `adjacent_pair` · `clinical_reference/label_dolasetron_anzemet_dolasetron_mesylate_tablet_f_201b0eb8` · chunk `clinical_reference/label_dolasetron_anzemet_dolasetron_mesylate_tablet_f_201b0eb8::4`
   - cleaned: 4 & 5: 1.00
   - raw:  C 19 H 20 N 2 O 3 • CH 3 SO 3 H • H 2 O, with a molecular weight of 438.50. Approximately 74% of dolasetron mesylate monohydrate is dolasetron base. Dolasetron
8. `distant_pair` · `clinical_reference/label_cabazitaxel_jevtana_cabazitaxel_kit_de3d9c26` · chunk `clinical_reference/label_cabazitaxel_jevtana_cabazitaxel_kit_de3d9c26::12`
   - cleaned: 12 & 18: 0.70
   - raw: ent [see Warning and Precautions (5.8) and Clinical Pharmacology (12.3) ] . 
9. `adjacent_pair` · `clinical_reference/label_brexucabtagene_autoleucel_tecartus_brexucabtagene_autoleucel_s_a16108c2` · chunk `clinical_reference/label_brexucabtagene_autoleucel_tecartus_brexucabtagene_autoleucel_s_a16108c2::20`
   - cleaned: 20 & 21: 0.69
   - raw: oleucel) suspension for intravenous infusion Initial U.S. Approval: 2020 Kite Pharma, Inc. 
10. `distant_pair` · `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e` · chunk `clinical_reference/label_erlotinib_erlotinib_tablet_film_coated_3ecafc1e::5`
   - cleaned: 5 & 18: 0.69
   - raw:  ER;25 

## preservation

cleaned words absent from the raw text (inserted or altered)

Hits 227 in 227 documents. By kind: `suspect_inserted_words` 227

- located_by_source: `{"dailymed": 296}`
- not_located_by_source: `{"unknown": 4}`
- not_located_reasons: `{"no manifest row": 4}`
- template_vocabulary: `{"dailymed": ["109", "14c", "2basis", "auc0", "boxed", "cmax", "lactation", "m2", "mm3", "nonclinical", "populations", "specific", "tmax", "toxicology"]}`
- template_vocabulary_sizes: `{"dailymed": 14}`

Examples (cleaned text beside the raw source):

1. `suspect_inserted_words` · `clinical_reference/label_bleomycin_bleomycin_powder_for_solution_6824b1e1`
   - cleaned: 2s a2 b2 ch2ch2ch2 ch3 dlco fio2
   - raw: (match not found in raw: this text is not in the raw download)
2. `suspect_inserted_words` · `clinical_reference/label_dronabinol_syndros_dronabinol_solution_3cdcb4f5`
   - cleaned: 2once 2per
   - raw: (match not found in raw: this text is not in the raw download)
3. `suspect_inserted_words` · `clinical_reference/label_doxorubicin_doxorubicin_hydrochloride_injection_c9cb8a8d`
   - cleaned: 1st 2nd c27h29no11
   - raw: (match not found in raw: this text is not in the raw download)
4. `suspect_inserted_words` · `clinical_reference/label_dexrazoxane_dexrazoxane_dexrazoxane_for_injectio_e9550d22`
   - cleaned: c11h16n4o4 clcr cva
   - raw: (match not found in raw: this text is not in the raw download)
5. `suspect_inserted_words` · `clinical_reference/label_alpelisib_vijoice_alpelisib_tablet_vijoice_alp_638069a4`
   - cleaned: 2s c19h22f3n5o2s
   - raw: (match not found in raw: this text is not in the raw download)
6. `suspect_inserted_words` · `clinical_reference/label_denosumab_bilprevda_denosumab_injection_soluti_b1f0590e`
   - cleaned: uterodenosumab uteroto
   - raw: (match not found in raw: this text is not in the raw download)
7. `suspect_inserted_words` · `clinical_reference/label_dexrazoxane_dexrazoxane_dexrazoxane_for_injectio_c1d98fbe`
   - cleaned: 11h 16n 2after 2and 2dexrazoxane 2dose 2doxorubicin 2every 2in 2of 2was 2with
   - raw: (match not found in raw: this text is not in the raw download)
8. `suspect_inserted_words` · `clinical_reference/label_belantamab_mafodotin_blenrep_belantamab_mafodotin_injecti_aef7c34c`
   - cleaned: 6th qtc
   - raw: (match not found in raw: this text is not in the raw download)
9. `suspect_inserted_words` · `clinical_reference/label_darbepoetin_alfa_aranesp_darbepoetin_alfa_injection_s_0fd36cb9`
   - cleaned: 25th 75th
   - raw: (match not found in raw: this text is not in the raw download)
10. `suspect_inserted_words` · `clinical_reference/label_eribulin_eribulin_mesylate_injection_4d3a9ac3`
   - cleaned: 3s 40h 4o 59no
   - raw: (match not found in raw: this text is not in the raw download)
