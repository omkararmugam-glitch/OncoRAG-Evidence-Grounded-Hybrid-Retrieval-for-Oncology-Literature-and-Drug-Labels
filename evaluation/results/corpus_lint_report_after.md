# Corpus lint report

4,172 indexed documents, 85,328 chunks (archived documents are not indexed and are not linted). Counts are hits; the rate is documents with at least one hit over documents in that tier or source.

## Defect class by tier (documents affected / documents, hits)

| Class | clinical_reference | clinical_trials | patient_facing | research_literature | wikipedia_general | Total hits |
|---|---:|---:|---:|---:|---:|---:|
| boilerplate | 0/920 (0.0%), 0 | 0/1400 (0.0%), 0 | 2/197 (1.0%), 2 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 2 |
| encoding | 2/920 (0.2%), 20 | 3/1400 (0.2%), 4 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 24 |
| unit_spacing | 42/920 (4.6%), 43 | 9/1400 (0.6%), 9 | 0/197 (0.0%), 0 | 5/1401 (0.4%), 5 | 0/254 (0.0%), 0 | 57 |
| dashes | 159/920 (17.3%), 175 | 0/1400 (0.0%), 0 | 7/197 (3.6%), 7 | 284/1401 (20.3%), 296 | 23/254 (9.1%), 23 | 501 |
| word_damage | 17/920 (1.8%), 19 | 6/1400 (0.4%), 7 | 0/197 (0.0%), 0 | 14/1401 (1.0%), 19 | 0/254 (0.0%), 0 | 45 |
| duplicates | 780/920 (84.8%), 6,008 | 504/1400 (36.0%), 1,187 | 90/197 (45.7%), 392 | 113/1401 (8.1%), 159 | 6/254 (2.4%), 8 | 7,754 |
| structure | 139/920 (15.1%), 388 | 422/1400 (30.1%), 690 | 57/197 (28.9%), 81 | 0/1401 (0.0%), 0 | 2/254 (0.8%), 3 | 1,162 |
| metadata | 0/920 (0.0%), 0 | 0/1400 (0.0%), 0 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 0 |
| truncation | 779/920 (84.7%), 3,593 | 651/1400 (46.5%), 1,137 | 73/197 (37.1%), 84 | 1126/1401 (80.4%), 2,545 | 54/254 (21.3%), 62 | 7,421 |
| overlap | 912/920 (99.1%), 17,720 | 1122/1400 (80.1%), 4,256 | 128/197 (65.0%), 1,381 | 1376/1401 (98.2%), 11,530 | 189/254 (74.4%), 384 | 35,271 |
| preservation | 1/920 (0.1%), 1 | 0/1400 (0.0%), 0 | 0/197 (0.0%), 0 | 1/1401 (0.1%), 1 | 2/254 (0.8%), 2 | 4 |

## Defect class by source (documents affected / documents)

| Class | clinicaltrials | dailymed | europepmc | legacy_header | medlineplus | pdq_catalog | wikipedia |
|---|---:|---:|---:|---:|---:|---:|---:|
| boilerplate | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 1/23 (4.3%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/247 (0.0%) |
| encoding | 3/1400 (0.2%) | 1/719 (0.1%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/247 (0.0%) |
| unit_spacing | 9/1400 (0.6%) | 36/719 (5.0%) | 5/1401 (0.4%) | 1/23 (4.3%) | 0/65 (0.0%) | 5/317 (1.6%) | 0/247 (0.0%) |
| dashes | 0/1400 (0.0%) | 116/719 (16.1%) | 284/1401 (20.3%) | 8/23 (34.8%) | 0/65 (0.0%) | 42/317 (13.2%) | 23/247 (9.3%) |
| word_damage | 6/1400 (0.4%) | 15/719 (2.1%) | 14/1401 (1.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 2/317 (0.6%) | 0/247 (0.0%) |
| duplicates | 504/1400 (36.0%) | 640/719 (89.0%) | 113/1401 (8.1%) | 16/23 (69.6%) | 3/65 (4.6%) | 211/317 (66.6%) | 6/247 (2.4%) |
| structure | 422/1400 (30.1%) | 2/719 (0.3%) | 0/1401 (0.0%) | 8/23 (34.8%) | 4/65 (6.2%) | 182/317 (57.4%) | 2/247 (0.8%) |
| metadata | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 0/317 (0.0%) | 0/247 (0.0%) |
| truncation | 651/1400 (46.5%) | 703/719 (97.8%) | 1126/1401 (80.4%) | 9/23 (39.1%) | 59/65 (90.8%) | 83/317 (26.2%) | 52/247 (21.1%) |
| overlap | 1122/1400 (80.1%) | 713/719 (99.2%) | 1376/1401 (98.2%) | 22/23 (95.7%) | 4/65 (6.2%) | 307/317 (96.8%) | 183/247 (74.1%) |
| preservation | 0/1400 (0.0%) | 0/719 (0.0%) | 1/1401 (0.1%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 2/247 (0.8%) |

## boilerplate

link/footer/navigation text and repeated no-claim lines

Hits 2 in 2 documents. By kind: `learn_more` 2


Examples (cleaned text beside the raw source):

1. `learn_more` · `patient_facing/breast_cancer`
   - cleaned: …on changes. Symptoms depend on where the cancer has spread.⏎⏎Learn more about Metastatic Breast Cancer, also called stage IV breast cancer.⏎⏎### What should I do if I find a breast change?⏎⏎If you or…
   - raw: (raw not located: no locator for source 'legacy_header')
2. `learn_more` · `patient_facing/pdq_coping_adjusting_to_cancer_communication`
   - cleaned: …heir doctors are more likely to receive the care they want.⏎⏎## Learn More About Communicating When a Family Member Has Cancer⏎⏎For more information from the National Cancer Institute ab…
   - raw:  Cancer Care Communication at End of Life Learn More About Communicating When a Family Member Has Cancer Current Clinical Trials About This PDQ Summary 

## encoding

mojibake, U+FFFD, lost-symbol question marks, entities, ligatures, control characters

Hits 24 in 5 documents. By kind: `replacement_char` 16, `ligature` 7, `mojibake` 1

- ascii_comparators_informational_not_damage: 495

Examples (cleaned text beside the raw source):

1. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …wn.⏎In subjects with cirrhosis and total bilirubin >1 to 1.5���� ULN, mean unbound futibatinib AUC and Cmax increased by …
   - raw: (no word to anchor on)
2. `ligature` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …o occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid …
   - raw:  gland hypofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from
3. `mojibake` · `clinical_trials/prostate_shorter_duration_radiotherapy_to_treat_prostate_cancer_nct01868386`
   - cleaned: …actionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a co…
   - raw: st dose-fractionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a constant, high BED for prostate cancer response whi
4. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe hep…
   - raw: (no word to anchor on)
5. `ligature` · `clinical_trials/lung_a_phase_iii_study_to_assess_the_effects_of_almonertini_nct04951635`
   - cleaned: …f approximately 3 years.)⏎- Overall survival (OS) - OS is deﬁned as the time from the date of randomization until death d…
   - raw:  to a maximum of approximately 3 years. Overall survival (OS) OS is deﬁned as the time from the date of randomization until death due to any cause. From baseline until death due to 
6. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: … bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe he…
   - raw: (no word to anchor on)
7. `ligature` · `clinical_trials/liver_haic_combined_with_sintilimab_plus_bevacizumab_biosimi_nct06860490`
   - cleaned: …ot amenable to curative or locoregional therapies.⏎- HCC conﬁrmed by radiology, histology or cytology.⏎- No prior systemi…
   - raw:  stage B not amenable to curative or locoregional therapies. * HCC conﬁrmed by radiology, histology or cytology. * No prior systemic therapy for HCC. * At least one measurable site 
8. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …ilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe hepa…
   - raw: (no word to anchor on)
9. `ligature` · `clinical_trials/liver_haic_combined_with_sintilimab_plus_bevacizumab_biosimi_nct06860490`
   - cleaned: …on day 1; leucovorin, 400 mg/m2 from hour 2-3 on day 1; and ﬂuorouracil, 400 mg/m2 bolus at hour 3 on day 1 and 2,400 mg/…
   - raw:  hour 0-2 on day 1; leucovorin, 400 mg/m2 from hour 2-3 on day 1; and ﬂuorouracil, 400 mg/m2 bolus at hour 3 on day 1 and 2,400 mg/m2 over 24 hours) via infusion via the hepatic art
10. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …l bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe h…
   - raw: (no word to anchor on)

## unit_spacing

lost superscripts, split units, number-unit separation, chunk-boundary splits

Hits 57 in 56 documents. By kind: `boundary_number_unit_split` 57


Examples (cleaned text beside the raw source):

1. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_5d330416` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_5d330416::5`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
2. `boundary_number_unit_split` · `clinical_reference/label_bexarotene_bexarotene_capsule_374c42b1` · chunk `clinical_reference/label_bexarotene_bexarotene_capsule_374c42b1::35`
   - cleaned: was co-administered with bexarotene (400 ‖ mg/m2 orally once daily).⏎⏎Car
   - raw: vastatin (a substrate for CYP3A4) decreased by half when atorvastatin was co-administered with bexarotene (400 mg/m 2 orally once daily). Tamoxifen: Based on interim data, conco
3. `boundary_number_unit_split` · `clinical_reference/label_fam_trastuzumab_deruxtecan_enhertu_fam_trastuzumab_deruxtecan_n_7e67e73e` · chunk `clinical_reference/label_fam_trastuzumab_deruxtecan_enhertu_fam_trastuzumab_deruxtecan_n_7e67e73e::23`
   - cleaned: vanced or Metastatic Gastric Cancer (6.4 ‖ mg/kg) In patients with locall
   - raw:  HER2-Positive Locally Advanced or Metastatic Gastric Cancer as monotherapy for the treatment of adult patie
4. `boundary_number_unit_split` · `clinical_reference/label_lapatinib_lapatinib_tablet_film_coated_302a4346` · chunk `clinical_reference/label_lapatinib_lapatinib_tablet_film_coated_302a4346::7`
   - cleaned:  gradually from 1,250 mg/day up to 4,500 ‖ mg/day (HER2-positive metastat
   - raw: macokinetic studies, the dose of lapatinib tablets should be titrated gradually from 1,250 mg/day up to 4,500 mg/day (HER2-positive metastatic breast cancer indication) or from 1,500 mg/day up to 5,50
5. `boundary_number_unit_split` · `clinical_reference/label_tretinoin_tretinoin_cream_0a6722ba` · chunk `clinical_reference/label_tretinoin_tretinoin_cream_0a6722ba::9`
   - cleaned: s administered doses of greater than 0.2 ‖ mg/kg/day (3.3 times the maxim
   - raw:  There are other reports in New Zealand White rabbits administered doses of greater than 0.2 mg/kg/day (3.3 times the maximum human systemic dose adjusted for total body surface area) o
6. `boundary_number_unit_split` · `clinical_trials/colorectal_a_study_of_nanrilkefusp_alfa_sot101_in_combination_wit_nct05619172` · chunk `clinical_trials/colorectal_a_study_of_nanrilkefusp_alfa_sot101_in_combination_wit_nct05619172::8`
   - cleaned: telets ≥100,000/µL 11.3. Hemoglobin ≥9.0 ‖ g/dL (criteria must be met wit
   - raw: . Hematology: 11.1. Absolute neutrophil count ≥1,500/µL 11.2. Platelets ≥100,000/µL 11.3. Hemoglobin ≥9.0 g/dL (criteria must be met without packed red blood cell transfusion within the prior 2
7. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_71fd88d2` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_71fd88d2::5`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
8. `boundary_number_unit_split` · `clinical_reference/pdq_soft_tissue_sarcoma_gist_treatment` · chunk `clinical_reference/pdq_soft_tissue_sarcoma_gist_treatment::28`
   - cleaned:  assigned to receive either imatinib 400 ‖ mg daily (n = 454) or observat
   - raw: d KIT -variant GISTs measuring at least 3 cm. Patients were randomly assigned to receive either imatinib 400 mg daily (n = 359) or placebo (n = 354) for 1 year after surgical resection.[ 4 ] After a medi
9. `boundary_number_unit_split` · `clinical_reference/label_fulvestrant_fulvestrant_injection_solution_2fc17ba3` · chunk `clinical_reference/label_fulvestrant_fulvestrant_injection_solution_2fc17ba3::27`
   - cleaned: NALEESA-3) The safety of fulvestrant 500 ‖ mg plus ribociclib 600 mg vers
   - raw:  Combination Therapy with Ribociclib (MONALEESA-3) The safety of fulvestrant 500 mg plus ribociclib 600 mg versus fulvestrant plus placebo was evaluated in MONALEESA-3. Th
10. `boundary_number_unit_split` · `research_literature/lung_evaluation_of_antitumor_potential_of_an_anti_glypica_pmc11220310` · chunk `research_literature/lung_evaluation_of_antitumor_potential_of_an_anti_glypica_pmc11220310::14`
   - cleaned:  Treatment with 5 μg/mL, 10 μg/mL and 20 ‖ μg/mL of anti-GPC1 mAb signifi
   - raw: ompared with the vehicle treatment ( P < 0.01 for all; Figure 2B ). Treatment with 5 μg/mL, 10 μg/mL and 20 μg/mL of anti-GPC1 mAb significantly decreased the colony areas (%) as compared with trea

## dashes

dash/hyphen/space variants; documents mixing range dashes

Hits 501 in 473 documents. By kind: `mixed_range_dashes` 324, `rare_non-breaking_hyphen` 106, `rare_narrow_no-break_space` 44, `rare_figure_dash` 20, `rare_hyphen_U+2010` 7

- character_counts: `{"en dash": 17613, "minus sign": 2065, "thin space": 10181, "em dash": 2655, "figure dash": 90, "non-breaking hyphen": 715, "hyphen U+2010": 16, "narrow no-break space": 1361}`
- per_source: `{"legacy_header": {"en dash": 291, "minus sign": 25, "thin space": 7, "em dash": 8, "figure dash": 5, "narrow no-break space": 2}, "dailymed": {"em dash": 200, "en dash": 1135, "minus sign": 16, "non-breaking hyphen": 427, "hyphen U+2010": 12}, "pdq_catalog": {"en dash": 3675, "em dash": 253, "minus sign": 108, "thin space": 74, "figure dash": 57, "narrow no-break space": 11}, "europepmc": {"en dash": 12084, "minus sign": 1903, "em dash": 2091, "thin space": 10095, "narrow no-break space": 1348, "non-breaking hyphen": 284, "figure dash": 28}, "wikipedia": {"en dash": 428, "em dash": 103, "minus sign": 13, "thin space": 5, "hyphen U+2010": 4, "non-breaking hyphen": 4}}`

Examples (cleaned text beside the raw source):

1. `mixed_range_dashes` · `research_literature/prostate_global_management_of_drug_drug_interaction_in_patien_pmc13596776`
   - cleaned: …rall, 77.1% (n = 820) rated DDIs as highly relevant (scores 4–5), with 56.2% assigning the highest rating (score 5).⏎⏎With …
   - raw: oth AIOM and Meet-URO, 16 (23.2%) were members of AIOM only, and 10 (14.5%) were members of Meet-URO only. On ONCOassist app, a total of 1064 (8.4%) recipients by different countries
2. `rare_figure_dash` · `research_literature/genitourinary_nicotinamide_n_methyltransferase_epigenetically_acti_pmc13334132`
   - cleaned: …he FN1 promoter region relative to Mock cells (Figure). ChIP‒qPCR primers targeting the FN1 promoter (Figure) were used t…
   - raw: (no word to anchor on)
3. `rare_non-breaking_hyphen` · `clinical_reference/label_etoposide_etoposide_injection_solution_fe870629`
   - cleaned: …e administered by slow intravenous infusion over a 30- to 60‑minute period. If hypotension occurs, it usually responds to…
   - raw: (no word to anchor on)
4. `rare_hyphen_U+2010` · `clinical_reference/label_pomalidomide_pomalidomide_capsule_84678d19`
   - cleaned: …PomalidomideREMS.com or by calling the REMS Call Center at 1‐866‐245‐7925.⏎Venous and Arterial Thromboembolism⏎Deep venou…
   - raw: (no word to anchor on)
5. `rare_narrow_no-break_space` · `research_literature/melanoma_ki_67_staining_pattern_as_a_prognostic_biomarker_for_pmc13015232`
   - cleaned: …e two groups revealed differences in nuclear patterns NP1 (p = 0.0014), NP4 (p = 0.038), NP5 (p = 0.0193), and the total …
   - raw: (no word to anchor on)
6. `mixed_range_dashes` · `research_literature/gastric_hospital_based_patterns_of_esophageal_and_gastric_ca_pmc13159276`
   - cleaned: …s (22.8%). The highest proportion of cases occurred in the 55–64-year age group for both esophageal (28.2%) and gastric can…
   - raw: d 209 cases (22.8%). The highest proportion of cases occurred in the 55–64-year age group for both esophageal (28.2%) and gastric cancers (32.0%). Esophageal cancer showed a relativel
7. `rare_figure_dash` · `clinical_reference/hodgkin_lymphoma`
   - cleaned: …atients with early-stage disease investigated the use of PET‒computed tomography (CT) scans to modify therapy.⏎  - Among …
   - raw: (raw not located: no locator for source 'legacy_header')
8. `rare_non-breaking_hyphen` · `research_literature/ovarian_research_progress_of_ferroptosis_in_gynecological_di_pmc13288726`
   - cleaned: …tide Phosphate (NADPH)-dependent lipid peroxidation and iron‑dependent ROS production further amplify this process. ROS a…
   - raw: (no word to anchor on)
9. `rare_hyphen_U+2010` · `clinical_reference/label_cemiplimab_libtayo_cemiplimab_rwlc_injection_4347ae1f`
   - cleaned: …all Cell Lung Cancer.** LIBTAYO in combination with platinum‐based chemotherapy is indicated for the first‐line treatment…
   - raw: (no word to anchor on)
10. `rare_narrow_no-break_space` · `research_literature/leukemia_therapy_related_t_lymphoblastic_lymphoma_following_a_pmc13720620`
   - cleaned: …maging of chest showed bilateral pleural effusion, a large 9 × 4 cm mediastinal mass with associated mediastinal lymphade…
   - raw: (no word to anchor on)

## word_damage

line-break hyphenation, fused or split words

Hits 45 in 37 documents. By kind: `fused_camel` 34, `dangling_cross_reference` 10, `letter_split` 1


Examples (cleaned text beside the raw source):

1. `fused_camel` · `research_literature/liver_circugp2_inhibits_tumor_progression_via_pi3k_akt_mto_pmc13672610`
   - cleaned: …trieved the expression levels of miR-137-3p in HCC from the starBase database. The results revealed that miR-137-3p was upregula…
   - raw: aset via the dbDEMC database ( https://www.biosino.org/dbDEMC/ ). The starBase ( https://rnasysu.com/encori/ ) database was used to predict target miRNAs. The target genes of miR-137-3p we
2. `dangling_cross_reference` · `clinical_reference/label_letrozole_letrozole_tablet_film_coated_cb1da0ac`
   - cleaned: … the data are insufficient to inform a drug-associated risk [see, and].⏎In animal reproduction studies, administration of let…
   - raw: e information needed to use LETROZOLE TABLETS safely and effectively. See full prescribing information for LETROZOLE TABLETS. LETROZOLE tablets, for oral use 
3. `letter_split` · `clinical_reference/label_everolimus_zortress_everolimus_tablet_e082a024`
   - cleaned: …s⏎Serious Infections⏎Kidney Graft Thrombosis [ see Warnings an d Precautions]⏎Hepatic Artery Thrombosis [ see Warnings and P…
   - raw: ghts do not include all the information needed to use ZORTRESS safely and effectively. See full prescribing information for ZORTRESS. ZORTRESS ® (everolimus) tablets, for 
4. `fused_camel` · `clinical_trials/leukemia_vaccination_by_leukemic_apoptotic_corpse_autologous_pu_nct01146262`
   - cleaned: … disease⏎- Bone marrow and/or peripheral blasts >50% before chemotherapyBlasts >=2.4 10*8 (collected prior to chemotherapy) available No c…
   - raw: ogressive disease * Bone marrow and/or peripheral blasts \>50% before chemotherapyBlasts \>=2.4 10\*8 (collected prior to chemotherapy) available No contraindication to cytapheresis * AML in CR2, ex
5. `dangling_cross_reference` · `clinical_reference/label_methotrexate_jylamvo_methotrexate_solution_96e931f5`
   - cleaned: … chemotherapy maintenance regimen and the treatment of pJIA [see, and].⏎The safety and effectiveness of JYLAMVO have not been…
   - raw: ll the information needed to use JYLAMVO ® safely and effectively. See full prescribing information for JYLAMVO ® . JYLAMVO ® (methotrexate) oral solution Initi
6. `fused_camel` · `clinical_reference/pdq_soft_tissue_sarcoma_rhabdomyosarcoma_treatment`
   - cleaned: …eFavorable Any IWild-typeLow RiskNegativeFavorableAnyIIWild-typeUnfavorable >5 cmI, IIOrbit AnyIII⏎⏎## Treatment of Progressive or Recu…
   - raw: (match not found in raw: this text is not in the raw download)
7. `dangling_cross_reference` · `clinical_reference/label_idecabtagene_vicleucel_abecma_idecabtagene_vicleucel_suspen_b90c1fe7`
   - cleaned: …A. Provide supportive care and/or corticosteroids as needed [see, and].⏎Hemophagocytic Lymphohistiocytosis/Macrophage Activat…
   - raw: lude all the information needed to use ABECMA safely and effectively. See full prescribing information for ABECMA. ABECMA ® (idecabtagene vicleucel), suspension for intraven
8. `fused_camel` · `clinical_trials/liver_tace_with_thermosensitive_nanogel_versus_embosphere_fo_nct06593964`
   - cleaned: …## Study Summary⏎⏎To verify the safety and efficacy of TACE withThermosensitive Nanogel Embolic Agent for HCC.⏎⏎This is a prospective, mult…
   - raw: ital Zhongda Hospital OTHER To verify the safety and efficacy of TACE withThermosensitive Nanogel Embolic Agent for HCC. This is a prospective, multicenter, randomized controlled, non-inferiority des
9. `dangling_cross_reference` · `clinical_reference/label_eltrombopag_eltrombopag_eltrombopag_tablet_film_9760d6fb`
   - cleaned: …in) also necessitate discontinuation of eltrombopag tablets [see, and. Obtain CBCs with differentials, including platelet cou…
   - raw: information needed to use ELTROMBOPAG TABLETS safely and effectively. See full prescribing information for ELTROMBOPAG TABLETS. ELTROMBOPAG tablets, for oral use Initial U.S. Ap
10. `fused_camel` · `clinical_trials/leukemia_standard_of_care_reduced_intensity_conditioning_ric_wi_nct06803745`
   - cleaned: …inistration. It is unclear which of these doses, 200 or 400 centiGray (cGy), is superior in balancing anti-cancer effects and red…
   - raw: t Johns Hopkins has been to use lower doses of TBI, either 200 or 400 centiGray (cGy) in one administration. It is unclear which of these doses, 200 or 400 centiGray (cGy), is superior in b

## duplicates

repeated sentences/paragraphs inside a document; near-duplicate chunks across documents

Hits 7,754 in 1,493 documents. By kind: `repeated_sentence_in_document` 4,202, `exact_duplicate_chunk_across_documents` 3,552

- exact_duplicate_chunk_groups: 3,552
- exact_duplicate_chunks: 10,705
- near_duplicate_pairs: 16,642

Examples (cleaned text beside the raw source):

1. `repeated_sentence_in_document` · `clinical_trials/breast_resistance_and_aerobic_exercise_for_prevention_in_wome_nct06322888`
   - cleaned: x2: end of study visit with assessments breast biopsy and blood draw
   - raw: (match not found in raw: this text is not in the raw download)
2. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_pazopanib_pazopanib_tablet_film_coated_16c5df52` · chunk `clinical_reference/label_pazopanib_pazopanib_tablet_film_coated_16c5df52::21`
   - cleaned: 2 chunks in 2 documents: '**5.14 Proteinuria.** In the randomized RCC trial (VEG105192), proteinuria occurred in 9% of 290 patients who '
   - raw:  information for PAZOPANIB TABLETS. Initial U.S. Approval: 2009 AvKARE 
3. `repeated_sentence_in_document` · `clinical_reference/pdq_head_and_neck_adult_nasopharyngeal_treatment`
   - cleaned: x5: new york ny springer 2017 pp 103 11
   - raw: (match not found in raw: this text is not in the raw download)
4. `exact_duplicate_chunk_across_documents` · `clinical_reference/pdq_thymus_cancer_thymoma_treatment` · chunk `clinical_reference/pdq_thymus_cancer_thymoma_treatment::33`
   - cleaned: 2 chunks in 2 documents: 'nodes.'
   - raw: ig":{ "apiServer":"https:\/\/clinicaltrialsapi.cancer.gov\/api\/v2", "printApiBase":"https:\/\/www.cancer.gov\/CTS.Print", "zipConversionEndpoint":"\/cts_api\/zip_cod
5. `repeated_sentence_in_document` · `clinical_reference/label_cladribine_cladribine_tablet_e0b363cb`
   - cleaned: x2: follow standard cancer screening guidelines in patients treated with cladribine
   - raw: (match not found in raw: this text is not in the raw download)
6. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_vinorelbine_vinorelbine_injection_solution_10a70995` · chunk `clinical_reference/label_vinorelbine_vinorelbine_injection_solution_10a70995::12`
   - cleaned: 2 chunks in 2 documents: '**5.6 Pulmonary Toxicity and Respiratory Failure.** Pulmonary toxicity, including severe acute bronchospasm, i'
   - raw: fications [see Dosage and Administration ( 2.2 )]. 
7. `repeated_sentence_in_document` · `clinical_trials/sarcoma_save_studie_sarcoma_surgery_with_vacuum_enhanced_wound_nct06889532`
   - cleaned: x2: patients of any gender and background can be included
   - raw: (match not found in raw: this text is not in the raw download)
8. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_naxitamab_danyelza_naxitamab_injection_29a80c6b` · chunk `clinical_reference/label_naxitamab_danyelza_naxitamab_injection_29a80c6b::1`
   - cleaned: 2 chunks in 2 documents: 'Serious Infusion-Related Reactions\nDANYELZA can cause serious infusion reactions, including cardiac arrest, an'
   - raw: xitamab-gqgk) injection, for intravenous use Initial U.S. Approval: 2020 Y-mAbs Therapeutics, Inc. 
9. `repeated_sentence_in_document` · `clinical_reference/label_lurbinectedin_zepzelca_lurbinectedin_injection_pow_632bb50c`
   - cleaned: x2: advise pregnant women of the potential risk to a fetus
   - raw: (match not found in raw: this text is not in the raw download)
10. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_gemcitabine_avgemsi_gemcitabine_injection_soluti_e11eeff7` · chunk `clinical_reference/label_gemcitabine_avgemsi_gemcitabine_injection_soluti_e11eeff7::32`
   - cleaned: 3 chunks in 3 documents: 'In clinical studies which enrolled 979 patients with various malignancies who received single agent gemcitabin'
   - raw:  with cisplatin, for the treatment of non-small cell lung cancer. ( 1.3 ) as a single agent for the treatment of pancreatic cancer. ( 1.4 ) 

## structure

empty sections, orphan markers, ragged or flattened tables, orphan lead-ins

Hits 1,162 in 620 documents. By kind: `orphan_lead_in_at_chunk_end` 1,134, `ragged_table` 27, `orphan_marker` 1

- tables_checked: 470
- long_numeric_lines_informational_precision_0_of_10: 992

Examples (cleaned text beside the raw source):

1. `ragged_table` · `clinical_reference/pdq_bone_osteosarcoma_treatment`
   - cleaned: 25 rows with column counts [2, 4]: | Treatment Group | Treatment Group | Treatment Options |
   - raw: on of patients with lower-grade tumors in the cohorts reported.[ 23 - 25 ] A meta-analysis concluded that systemic adjuvant chemotherapy improves the prognosis for patients with 
2. `orphan_marker` · `clinical_reference/label_amifostine_ethyol_amifostine_injection_a17563f2`
   - cleaned: '-'
   - raw: (no word to anchor on)
3. `orphan_lead_in_at_chunk_end` · `clinical_trials/lung_local_injection_and_systemic_therapy_in_the_treatment_nct06618391` · chunk `clinical_trials/lung_local_injection_and_systemic_therapy_in_the_treatment_nct06618391::17`
   - cleaned: d Cycle2 (each cycle is 281days).)⏎⏎Secondary outcome measures the record lists: ‖ - lung recruitment rate - Imaging studies showed t
   - raw: intratumoral treatment in the first two cycles,At the end of Cycle 1and Cycle2 (each cycle is 281days). ORR（Objective response rate） ORR was defined as percentage of participants with best (confirmed)
4. `ragged_table` · `clinical_reference/pdq_myeloproliferative_myelodysplastic_treatment`
   - cleaned: 12 rows with column counts [2, 3]: | FAB (1982) | WHO (2008) |
   - raw:  hyperplasia with macrocytic anemia, associated with normal vitamin B 12 and folate levels, is frequently observed. Circulating granulocytes are often hypogranular or hypergranular
5. `orphan_lead_in_at_chunk_end` · `clinical_trials/breast_efficacy_and_safety_of_intrathecal_administration_of_t_nct07263425` · chunk `clinical_trials/breast_efficacy_and_safety_of_intrathecal_administration_of_t_nct07263425::8`
   - cleaned:  first, assessed up to 100 months)⏎⏎Secondary outcome measures the record lists: ‖ - Intracranial Overall Response Rate - Intracrania
   - raw: ocumented progression or date of death from any cause, whichever came first, assessed up to 100 months Intracranial Progression Free Survival Intracranial progression-free survival (iPFS) is defined as
6. `ragged_table` · `clinical_reference/pdq_treatment_side_effects_fatigue_fatigue`
   - cleaned: 14 rows with column counts [2, 4]: | Instrument | Description | Reference |
   - raw:  NIH Websites Are Changing Per Executive Order 14434 , federal agencies are now using "Super Intelligence" (SI) in place of "Artificial Intelligence" (AI). You
7. `orphan_lead_in_at_chunk_end` · `clinical_reference/pdq_kidney_kidney_treatment` · chunk `clinical_reference/pdq_kidney_kidney_treatment::30`
   - cleaned: Evidence (ipilimumab plus nivolumab): ‖ - A randomized controlled trial compared the combi
   - raw: gets CTLA-4. Nivolumab is an antibody that targets PD-1. Evidence (ipilimumab plus nivolumab): A randomized controlled trial compared the combination of ipilimumab and nivolumab with sunit
8. `ragged_table` · `clinical_reference/pdq_advanced_cancer_planning_hospice`
   - cleaned: 7 rows with column counts [2, 3]: | Adult Hospice | Concurrent Care Pediatric Hospice |
   - raw: er.gov, or call the NCI's Contact Center 1-800-4-CANCER (1-800-422-6237) (toll-free from the United States)."> Email 
9. `orphan_lead_in_at_chunk_end` · `clinical_trials/colorectal_randomized_phase_ii_adjuvant_chemotherapy_fang_in_colo_nct01505166` · chunk `clinical_trials/colorectal_randomized_phase_ii_adjuvant_chemotherapy_fang_in_colo_nct01505166::5`
   - cleaned: s continuous infusion every 14 days x 6 cycles (1 cycle = 4 weeks).⏎⏎Study arms: ‖ - Biological: Vigil™ Vaccine - Patients will recei
   - raw: mg/m2 IV bolus (or short infusion) D1, fluorouracil 2400 mg/m2 46 hours continuous infusion every 14 days x 6 cycles (1 cycle = 4 weeks). Vigil™ Vigil™ Vaccine (6 patient run-in) formerly known as FANG™ DRUG
10. `ragged_table` · `clinical_reference/pdq_leukemia_child_aml_treatment_pdq_myeloid_dysplastic_neoplasms_treatment`
   - cleaned: 22 rows with column counts [2, 6]: | Classification | Classification | Blasts | Cytogenetics | Variants |
   - raw: ype": "json" } } }; window.ncidsNavInfo = { nav: { id: "11922", menu_type: "section-nav"}, item_id: 947382}; { "@context": "

## metadata

missing or inconsistent licence, URL, title, tier, cancer type; source type

Hits 0 in 0 documents. By kind: none


## truncation

documents or chunks ending mid-sentence

Hits 7,421 in 2,683 documents. By kind: `chunk_ends_mid_sentence` 7,215, `document_ends_mid_sentence` 206


Examples (cleaned text beside the raw source):

1. `document_ends_mid_sentence` · `clinical_reference/label_carmustine_carmustine_carmustine_kit_0bdd91e1`
   - cleaned: …30140518 R9
   - raw: ington, NJ 08534 Rev: 03/2025 30140518 R9 
2. `chunk_ends_mid_sentence` · `research_literature/prostate_validating_clinical_assumptions_for_characterizing_p_pmc13437071` · chunk `research_literature/prostate_validating_clinical_assumptions_for_characterizing_p_pmc13437071::19`
   - cleaned: …cteristics with demonstrated prognostic importance in many different patient populations. In US-based studies,
   - raw: r assumptions are largely based on common international clinical characteristics with demonstrated prognostic importance in many different patient populations. In US-based studies, for example, the SEER summary stage is
3. `document_ends_mid_sentence` · `clinical_reference/label_fluorouracil_fluorouracil_injection_solution_6b34cbf2`
   - cleaned: …Revised: 01/2026
   - raw: v – 389 350, Gujarat, India. Revised: 01/2026 
4. `chunk_ends_mid_sentence` · `research_literature/sarcoma_high_grade_temporal_bone_sarcoma_mimicking_cholestea_pmc13242600` · chunk `research_literature/sarcoma_high_grade_temporal_bone_sarcoma_mimicking_cholestea_pmc13242600::1`
   - cleaned: …steatome, craniofacial osteosarcoma, osteosarcoma (os), pregnant patient, spindle cell and epithelioid sarcoma
   - raw: itical importance of a multidisciplinary approach. Keywords: cholesteatome, craniofacial osteosarcoma, osteosarcoma (os), pregnant patient, spindle cell and epithelioid sarcoma status released display-pdf yes is-
5. `document_ends_mid_sentence` · `clinical_reference/label_crizotinib_xalkori_crizotinib_capsule_xalkori_c_2a51b0de`
   - cleaned: …Description of Selected Adverse Reactions in Patients with Metastatic NSCLC
   - raw:  Description of Selected Adverse Reactions in Patients with Metastatic NSCLC 
6. `chunk_ends_mid_sentence` · `clinical_reference/label_tretinoin_tretinoin_capsule_9c4ae9d9` · chunk `clinical_reference/label_tretinoin_tretinoin_capsule_9c4ae9d9::16`
   - cleaned: …ome of these abnormalities were fatal. IQ scores less than 85, with or without obvious CNS abnormalities, have
   - raw: facial dysmorphia, cleft palate, and parathyroid hormone deficiency. Some of these abnormalities were fatal. IQ scores less than 85, with or without obvious CNS abnormalities, hav
7. `document_ends_mid_sentence` · `clinical_reference/label_idarubicin_idamycin_pfs_idarubicin_hydrochlorid_0a5a6d93`
   - cleaned: …LAB-0131-10.0
   - raw: lease visit www.pfizer.com . LAB-0131-10.0 Logo 
8. `chunk_ends_mid_sentence` · `clinical_trials/general_adipose_tissue_content_of_fatty_acids_present_in_dairy_nct03220568` · chunk `clinical_trials/general_adipose_tissue_content_of_fatty_acids_present_in_dairy_nct03220568::5`
   - cleaned: …\-
   - raw: (no word to anchor on)
9. `document_ends_mid_sentence` · `clinical_trials/lung_lmb_9_immunotoxin_in_treating_patients_with_advanced_s_nct00019435`
   - cleaned: … hormonal therapy Radiotherapy: At least 3 weeks since prior radiotherapy and recovered Surgery: Not specified
   - raw: sourea) and recovered Endocrine therapy: At least 3 weeks since prior hormonal therapy Radiotherapy: At least 3 weeks since prior radiotherapy and recovered Surgery: Not specified ALL 18 Years ADULT OLDER_ADULT Ir
10. `chunk_ends_mid_sentence` · `research_literature/prostate_clinical_characteristics_long_term_outcomes_and_prog_pmc13482177` · chunk `research_literature/prostate_clinical_characteristics_long_term_outcomes_and_prog_pmc13482177::3`
   - cleaned: …ds: biochemical recurrence, ECOG performance status, high-risk prostate cancer, very high-risk prostate cancer
   - raw: risk stratification and individualized treatment selection. Keywords: biochemical recurrence, ECOG performance status, high-risk prostate cancer, very high-risk prostate cancer status released displa

## overlap

chunks of one document sharing more than 60% of their words (measure only)

Hits 35,271 in 3,727 documents. By kind: `adjacent_pair` 20,270, `distant_pair` 15,001

- pairs: 35,271
- adjacent_pairs: 20,270

Examples (cleaned text beside the raw source):

1. `adjacent_pair` · `research_literature/breast_variations_in_histopathological_and_molecular_subtyp_pmc13485573` · chunk `research_literature/breast_variations_in_histopathological_and_molecular_subtyp_pmc13485573::7`
   - cleaned: 7 & 8: 1.00
   - raw: archivearticle1-4-mathml3.dtd"> pmc Front Oncol Front Oncol 1755 frontonco 101568867 Front. Oncol. Frontiers in Oncology 2234-943X <?publisher_abbrev frontiers?> Fr
2. `distant_pair` · `clinical_reference/label_eribulin_eribulin_mesylate_injection_311a12f4` · chunk `clinical_reference/label_eribulin_eribulin_mesylate_injection_311a12f4::10`
   - cleaned: 10 & 21: 0.62
   - raw: jection, for intravenous use Initial U.S. Approval: 2010 Meitheal Pharmaceuticals Inc.
3. `adjacent_pair` · `research_literature/colorectal_comparative_efficacy_of_fruquintinib_regorafenib_or_pmc13719336` · chunk `research_literature/colorectal_comparative_efficacy_of_fruquintinib_regorafenib_or_pmc13719336::11`
   - cleaned: 11 & 12: 0.67
   - raw: logy, Wuhan, Hubei, China * Correspondence: Zhenan Wu, wuzhenan3011@163.com ; Dong Zang, zangdmail@163.com ; Wenzhe Si, wenzhesi@bjmu.edu.cn †These authors have contribute
4. `distant_pair` · `clinical_reference/label_rituximab_ruxience_rituximab_pvvr_injection_so_f941fc61` · chunk `clinical_reference/label_rituximab_ruxience_rituximab_pvvr_injection_so_f941fc61::10`
   - cleaned: 10 & 15: 0.66
   - raw: al evaluation, but not sooner than every 16 weeks. Methylprednisolone 100 mg intravenous or equivalent glucocorticoid is recommended 30 minutes prior to each infusion ( 2.5 ). 
5. `adjacent_pair` · `clinical_reference/pdq_retinoblastoma_retinoblastoma_treatment` · chunk `clinical_reference/pdq_retinoblastoma_retinoblastoma_treatment::48`
   - cleaned: 48 & 49: 0.67
   - raw: le form, even though only 25% have an affected parent. In a series of 482 patients with unilateral retinoblastoma, germline pathogenic variants were identified in 33% of infants youn
6. `distant_pair` · `clinical_trials/lung_attenuation_of_the_hemodynamic_response_to_double_lume_nct05850702` · chunk `clinical_trials/lung_attenuation_of_the_hemodynamic_response_to_double_lume_nct05850702::2`
   - cleaned: 2 & 5: 0.62
   - raw: NCT05850702 IIT-2022-0250 RenJi Hospital OTHER Attenuation of the Hemodynamic Response to Double-lumen Endotracheal Intub
7. `adjacent_pair` · `clinical_trials/leukemia_effectiveness_and_safety_study_of_generic_imatinib_in_nct03454503` · chunk `clinical_trials/leukemia_effectiveness_and_safety_study_of_generic_imatinib_in_nct03454503::7`
   - cleaned: 7 & 8: 1.00
   - raw:  patients Tyrosine kinase inhibitor OBSERVATIONAL COHORT PROSPECTIVE 173 ACTUAL First cohort Newly diagnosed patients Drug: Imatinib Second cohort Patients switched from reference p
8. `distant_pair` · `clinical_trials/ovarian_methylation_profiling_in_self_samples_for_identificati_nct07902375` · chunk `clinical_trials/ovarian_methylation_profiling_in_self_samples_for_identificati_nct07902375::4`
   - cleaned: 4 & 7: 0.61
   - raw: collected cervical/vulvar samples, blood samples, and tissue samples. 48 months Comparison of the biomarkers in different sample types The secondary objective is to compare the pres
9. `adjacent_pair` · `clinical_reference/label_glofitamab_columvi_glofitamab_concentrate_colum_3516e753` · chunk `clinical_reference/label_glofitamab_columvi_glofitamab_concentrate_colum_3516e753::18`
   - cleaned: 18 & 19: 1.00
   - raw:  Steady state Steady state values are approximated at Cycle 6 (week 18). 30 mg dose 48.6 (33%) 9.44 (26%) 
10. `distant_pair` · `clinical_reference/pdq_treatment_side_effects_cancer_symptom_clusters` · chunk `clinical_reference/pdq_treatment_side_effects_cancer_symptom_clusters::22`
   - cleaned: 22 & 24: 1.00
   - raw: p.cancer.gov, or call the NCI's Contact Center 1-800-4-CANCER (1-800-422-6237) (toll-free from the United States)."> Email 

## preservation

cleaned words absent from the raw text (inserted or altered)

Hits 4 in 4 documents. By kind: `suspect_inserted_words` 4

- located_by_source: `{"dailymed": 719, "pdq_catalog": 317, "clinicaltrials": 1400, "medlineplus": 65, "europepmc": 1401, "wikipedia": 245}`
- not_located_by_source: `{"legacy_header": 23, "wikipedia": 2}`
- not_located_reasons: `{"legacy_header: no locator for source 'legacy_header'": 23, "wikipedia: no revision cache entry": 2}`
- template_vocabulary: `{"dailymed": ["lactation", "nonclinical", "populations"], "pdq_catalog": ["notes", "truncated"], "clinicaltrials": ["accepted", "age", "allocation", "arms", "completion", "conditions", "criteria", "date", "design", "eligibility", "eligible", "enrollment", "following", "frame", "healthy", "interventions", "keywords", "lists", "masking", "maximum", "measures", "minimum", "not", "outcome", "overall", "phase", "primary", "purpose", "record", "registry", "secondary", "sex", "start", "status", "summary", "these", "this", "time", "type", "volunteers"], "medlineplus": ["overview"], "europepmc": ["abstract", "conclusions"], "wikipedia": []}`
- template_vocabulary_sizes: `{"dailymed": 3, "pdq_catalog": 2, "clinicaltrials": 40, "medlineplus": 1, "europepmc": 2, "wikipedia": 0}`

Examples (cleaned text beside the raw source):

1. `suspect_inserted_words` · `research_literature/colorectal_association_between_red_and_processed_meat_consumpti_pmc12181564`
   - cleaned: fg
   - raw: (match not found in raw: this text is not in the raw download)
2. `suspect_inserted_words` · `wikipedia_general/odds_ratio`
   - cleaned: px
   - raw: he marginal probabilities. ==Example== [[Image:odds ratio map.svg|300px|right|thumb|A graph showing how the log odds ratio relates to the underlying probabilities of the outcome ''X
3. `suspect_inserted_words` · `clinical_reference/pdq_thyroid_child_thyroid_treatment`
   - cleaned: cytopathologybethesda
   - raw: (match not found in raw: this text is not in the raw download)
4. `suspect_inserted_words` · `wikipedia_general/kaplanmeier_estimator`
   - cleaned: di
   - raw: 1383113000 3168650 Kaplan–Meier estimator https://en.wikipedia.org/wiki/Kaplan%E2%80%93Meier_estimator 2026-11-01T01:33:48Z {{Short description|Non-parametric statistic us
