# Corpus lint report

4,172 indexed documents, 81,329 chunks (archived documents are not indexed and are not linted). Counts are hits; the rate is documents with at least one hit over documents in that tier or source.

## Defect class by tier (documents affected / documents, hits)

| Class | clinical_reference | clinical_trials | patient_facing | research_literature | wikipedia_general | Total hits |
|---|---:|---:|---:|---:|---:|---:|
| boilerplate | 0/920 (0.0%), 0 | 0/1400 (0.0%), 0 | 1/197 (0.5%), 1 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 1 |
| encoding | 2/920 (0.2%), 20 | 3/1400 (0.2%), 4 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 24 |
| unit_spacing | 18/920 (2.0%), 19 | 1/1400 (0.1%), 1 | 0/197 (0.0%), 0 | 5/1401 (0.4%), 5 | 0/254 (0.0%), 0 | 25 |
| dashes | 159/920 (17.3%), 175 | 0/1400 (0.0%), 0 | 7/197 (3.6%), 7 | 284/1401 (20.3%), 296 | 23/254 (9.1%), 23 | 501 |
| word_damage | 7/920 (0.8%), 9 | 6/1400 (0.4%), 7 | 0/197 (0.0%), 0 | 14/1401 (1.0%), 19 | 0/254 (0.0%), 0 | 35 |
| duplicates | 779/920 (84.7%), 6,185 | 499/1400 (35.6%), 1,177 | 90/197 (45.7%), 391 | 111/1401 (7.9%), 154 | 6/254 (2.4%), 8 | 7,915 |
| structure | 147/920 (16.0%), 370 | 420/1400 (30.0%), 572 | 55/197 (27.9%), 91 | 0/1401 (0.0%), 0 | 5/254 (2.0%), 7 | 1,040 |
| metadata | 0/920 (0.0%), 0 | 0/1400 (0.0%), 0 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 0 |
| truncation | 772/920 (83.9%), 5,106 | 296/1400 (21.1%), 440 | 15/197 (7.6%), 26 | 1177/1401 (84.0%), 3,270 | 46/254 (18.1%), 51 | 8,893 |
| overlap | 911/920 (99.0%), 17,805 | 1162/1400 (83.0%), 5,264 | 129/197 (65.5%), 1,374 | 1376/1401 (98.2%), 11,543 | 178/254 (70.1%), 338 | 36,324 |
| budget_trim | 84/920 (9.1%), 563 | 0/1400 (0.0%), 0 | 77/197 (39.1%), 277 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 840 |
| table_spanning_cells | 127/920 (13.8%), 1,189 | 0/1400 (0.0%), 0 | 1/197 (0.5%), 1 | 0/1401 (0.0%), 0 | 0/254 (0.0%), 0 | 1,190 |
| empty_brackets | 8/920 (0.9%), 10 | 29/1400 (2.1%), 29 | 0/197 (0.0%), 0 | 0/1401 (0.0%), 0 | 17/254 (6.7%), 34 | 73 |
| preservation | 1/920 (0.1%), 1 | 0/1400 (0.0%), 0 | 0/197 (0.0%), 0 | 1/1401 (0.1%), 1 | 2/254 (0.8%), 2 | 4 |

## Defect class by source (documents affected / documents)

| Class | clinicaltrials | dailymed | europepmc | legacy_header | medlineplus | pdq_catalog | wikipedia |
|---|---:|---:|---:|---:|---:|---:|---:|
| boilerplate | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/247 (0.0%) |
| encoding | 3/1400 (0.2%) | 1/719 (0.1%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/247 (0.0%) |
| unit_spacing | 1/1400 (0.1%) | 17/719 (2.4%) | 5/1401 (0.4%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/247 (0.0%) |
| dashes | 0/1400 (0.0%) | 116/719 (16.1%) | 284/1401 (20.3%) | 8/23 (34.8%) | 0/65 (0.0%) | 42/317 (13.2%) | 23/247 (9.3%) |
| word_damage | 6/1400 (0.4%) | 5/719 (0.7%) | 14/1401 (1.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 2/317 (0.6%) | 0/247 (0.0%) |
| duplicates | 499/1400 (35.6%) | 640/719 (89.0%) | 111/1401 (7.9%) | 16/23 (69.6%) | 3/65 (4.6%) | 210/317 (66.2%) | 6/247 (2.4%) |
| structure | 420/1400 (30.0%) | 12/719 (1.7%) | 0/1401 (0.0%) | 9/23 (39.1%) | 3/65 (4.6%) | 178/317 (56.2%) | 5/247 (2.0%) |
| metadata | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 0/317 (0.0%) | 0/247 (0.0%) |
| truncation | 296/1400 (21.1%) | 712/719 (99.0%) | 1177/1401 (84.0%) | 6/23 (26.1%) | 2/65 (3.1%) | 69/317 (21.8%) | 44/247 (17.8%) |
| overlap | 1162/1400 (83.0%) | 712/719 (99.0%) | 1376/1401 (98.2%) | 21/23 (91.3%) | 5/65 (7.7%) | 307/317 (96.8%) | 173/247 (70.0%) |
| budget_trim | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 16/23 (69.6%) | 0/65 (0.0%) | 145/317 (45.7%) | 0/247 (0.0%) |
| table_spanning_cells | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 8/23 (34.8%) | 0/65 (0.0%) | 120/317 (37.9%) | 0/247 (0.0%) |
| empty_brackets | 29/1400 (2.1%) | 8/719 (1.1%) | 0/1401 (0.0%) | 0/23 (0.0%) | 0/65 (0.0%) | 0/317 (0.0%) | 17/247 (6.9%) |
| preservation | 0/1400 (0.0%) | 0/719 (0.0%) | 1/1401 (0.1%) | 0/23 (0.0%) | 0/65 (0.0%) | 1/317 (0.3%) | 2/247 (0.8%) |

## boilerplate

link/footer/navigation text and repeated no-claim lines

Hits 1 in 1 documents. By kind: `learn_more` 1


Examples (cleaned text beside the raw source):

1. `learn_more` · `patient_facing/pdq_coping_adjusting_to_cancer_communication`
   - cleaned: …heir doctors are more likely to receive the care they want.⏎⏎## Learn More About Communicating When a Family Member Has Cancer⏎⏎For more information from the National Cancer Institute ab…
   - raw:  Cancer Care Communication at End of Life Learn More About Communicating When a Family Member Has Cancer Current Clinical Trials About This PDQ Summary 

## encoding

mojibake, U+FFFD, lost-symbol question marks, entities, ligatures, control characters

Hits 24 in 5 documents. By kind: `replacement_char` 16, `ligature` 7, `mojibake` 1

- ascii_comparators_informational_not_damage: 495

Examples (cleaned text beside the raw source):

1. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …l bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe h…
   - raw: (no word to anchor on)
2. `ligature` · `clinical_trials/liver_haic_combined_with_sintilimab_plus_bevacizumab_biosimi_nct06860490`
   - cleaned: …ot amenable to curative or locoregional therapies.⏎- HCC conﬁrmed by radiology, histology or cytology.⏎- No prior systemi…
   - raw:  stage B not amenable to curative or locoregional therapies. * HCC conﬁrmed by radiology, histology or cytology. * No prior systemic therapy for HCC. * At least one measurable site 
3. `mojibake` · `clinical_trials/prostate_shorter_duration_radiotherapy_to_treat_prostate_cancer_nct01868386`
   - cleaned: …actionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a co…
   - raw: st dose-fractionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a constant, high BED for prostate cancer response whi
4. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …c impairment (Child-Pugh B to C) with total bilirubin < 1.5 ���� ULN. The effect of moderate to severe hepatic impairment…
   - raw: (no word to anchor on)
5. `ligature` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …o occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid …
   - raw:  gland hypofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from
6. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …ilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe hepa…
   - raw: (no word to anchor on)
7. `ligature` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …pofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the …
   - raw:  gland hypofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from
8. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …nction. In subjects with cirrhosis and total bilirubin >1.5���� ULN, mean unbound futibatinib AUC and Cmax increased by 3…
   - raw: (no word to anchor on)
9. `ligature` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: … of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from the oral cavity.(Level of evidence: IV)…
   - raw:  gland hypofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from
10. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …unction. In subjects with cirrhosis and total bilirubin >1.5���� ULN, mean unbound futibatinib AUC and Cmax increased by …
   - raw: (no word to anchor on)

## unit_spacing

lost superscripts, split units, number-unit separation, chunk-boundary splits

Hits 25 in 24 documents. By kind: `boundary_number_unit_split` 25


Examples (cleaned text beside the raw source):

1. `boundary_number_unit_split` · `clinical_reference/label_palifermin_kepivance_palifermin_injection_powde_426f6e64` · chunk `clinical_reference/label_palifermin_kepivance_palifermin_injection_powde_426f6e64::18`
   - cleaned: ted adverse events was highest in the 80 ‖ μg/kg cohort.⏎⏎The overall inc
   - raw: r to those reported in adult studies. The incidence of palifermin related adverse events was highest in the 80 μg/kg cohort. The overall incidence of WHO grade 3 and 4 oral mucositis was 10/27 (37%). 
2. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_5d330416` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_5d330416::4`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
3. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_156d743c` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_156d743c::4`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
4. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_bb1cb8ea` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_bb1cb8ea::4`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
5. `boundary_number_unit_split` · `clinical_reference/label_letrozole_letrozole_tablet_3baa3912` · chunk `clinical_reference/label_letrozole_letrozole_tablet_3baa3912::25`
   - cleaned:  treated with daily doses of 0.1 mg to 5 ‖ mg.⏎⏎This indicates that the b
   - raw: lasma concentrations of androstenedione among postmenopausal patients treated with daily doses of 0.1 mg to 5 mg. This indicates that the blockade of estrogen biosynthesis does not lead to accumulation of
6. `boundary_number_unit_split` · `clinical_reference/label_letrozole_letrozole_tablet_63e54b62` · chunk `clinical_reference/label_letrozole_letrozole_tablet_63e54b62::25`
   - cleaned:  treated with daily doses of 0.1 mg to 5 ‖ mg.⏎⏎This indicates that the b
   - raw: lasma concentrations of androstenedione among postmenopausal patients treated with daily doses of 0.1 mg to 5 mg. This indicates that the blockade of estrogen biosynthesis does not lead to accumulation of
7. `boundary_number_unit_split` · `research_literature/lung_evaluation_of_antitumor_potential_of_an_anti_glypica_pmc11220310` · chunk `research_literature/lung_evaluation_of_antitumor_potential_of_an_anti_glypica_pmc11220310::13`
   - cleaned:  Treatment with 5 μg/mL, 10 μg/mL and 20 ‖ μg/mL of anti-GPC1 mAb signifi
   - raw: ompared with the vehicle treatment ( P < 0.01 for all; Figure 2B ). Treatment with 5 μg/mL, 10 μg/mL and 20 μg/mL of anti-GPC1 mAb significantly decreased the colony areas (%) as compared with trea
8. `boundary_number_unit_split` · `clinical_reference/label_allopurinol_allopurinol_tablet_71fd88d2` · chunk `clinical_reference/label_allopurinol_allopurinol_tablet_71fd88d2::4`
   - cleaned: in patients with mild gout, and with 400 ‖ mg to 600 mg daily in patients
   - raw: ase. In general, gout control is achieved with 200 mg to 300 mg daily in patients with mild gout, and with 400 mg to 600 mg daily in patients with moderate to severe tophaceous gout. Gout attacks usual
9. `boundary_number_unit_split` · `clinical_reference/label_mitoxantrone_mitoxantrone_injection_solution_1634528a` · chunk `clinical_reference/label_mitoxantrone_mitoxantrone_injection_solution_1634528a::19`
   - cleaned: ceived a cumulative lifetime dose of 140 ‖ mg/m2.⏎⏎MS patients should hav
   - raw: ce a clinically significant reduction in LVEF, or to those who have received a cumulative lifetime dose of 140 mg/m 2 . MS patients should have yearly quantitative LVEF evaluation after stopping mitoxantrone 
10. `boundary_number_unit_split` · `research_literature/leukemia_acute_pancreatitis_as_the_initial_manifestation_of_a_pmc13472795` · chunk `research_literature/leukemia_acute_pancreatitis_as_the_initial_manifestation_of_a_pmc13472795::8`
   - cleaned:  was 159.48 mg/L (reference range: 0–6.0 ‖ mg/dL), and the total bilirubi
   - raw: /L (reference range: 100–350 × 10 9 /L). The C-reactive protein level was 159.48 mg/L (reference range: 0–6.0 mg/dL), and the total bilirubin level increased to 32.38 μmol/L (reference range: 0

## dashes

dash/hyphen/space variants; documents mixing range dashes

Hits 501 in 473 documents. By kind: `mixed_range_dashes` 324, `rare_non-breaking_hyphen` 106, `rare_narrow_no-break_space` 44, `rare_figure_dash` 20, `rare_hyphen_U+2010` 7

- character_counts: `{"en dash": 17613, "minus sign": 2065, "thin space": 10181, "em dash": 2655, "figure dash": 90, "non-breaking hyphen": 715, "hyphen U+2010": 16, "narrow no-break space": 1361}`
- per_source: `{"legacy_header": {"en dash": 291, "minus sign": 25, "thin space": 7, "em dash": 8, "figure dash": 5, "narrow no-break space": 2}, "dailymed": {"em dash": 200, "en dash": 1135, "minus sign": 16, "non-breaking hyphen": 427, "hyphen U+2010": 12}, "pdq_catalog": {"en dash": 3675, "em dash": 253, "minus sign": 108, "thin space": 74, "figure dash": 57, "narrow no-break space": 11}, "europepmc": {"en dash": 12084, "minus sign": 1903, "em dash": 2091, "thin space": 10095, "narrow no-break space": 1348, "non-breaking hyphen": 284, "figure dash": 28}, "wikipedia": {"en dash": 428, "em dash": 103, "minus sign": 13, "thin space": 5, "hyphen U+2010": 4, "non-breaking hyphen": 4}}`

Examples (cleaned text beside the raw source):

1. `mixed_range_dashes` · `research_literature/colorectal_clinical_characteristics_treatment_patterns_and_surv_pmc13605574`
   - cleaned: …t are summarized in. The median age was 61.5 years (range, 26–84), and 137 patients (64.3%) were male. Most patients had sy…
   - raw:  in 40.8%. Among evaluable patients, the objective response rate was 46.8% and the disease control rate was 79.2%. Median progression-free survival was 10.0 months, and median overall
2. `rare_figure_dash` · `research_literature/head_and_neck_urgent_and_emergency_tracheostomy_in_head_and_neck_c_pmc13446320`
   - cleaned: …wer technical risk.⏎⏎## Clinical criteria⏎⏎Recommendation 1 ‒ Immediate tracheostomy is strongly recommended in the prese…
   - raw: (no word to anchor on)
3. `rare_non-breaking_hyphen` · `research_literature/colorectal_research_trends_and_hotspots_in_colorectal_cancer_sc_pmc13681169`
   - cleaned: …e the most frequently cited journals in this field. Lansdorp‑Vogelaar I was among the most prolific authors. The most cit…
   - raw: (no word to anchor on)
4. `rare_hyphen_U+2010` · `clinical_reference/label_mechlorethamine_valchlor_mechlorethamine_hydrochlori_6a52e4c2`
   - cleaned: …ant rats and ferrets during organogenesis resulted in embryo‐fetal mortality, alterations to growth, and structural abnor…
   - raw: (no word to anchor on)
5. `rare_narrow_no-break_space` · `clinical_reference/pdq_soft_tissue_sarcoma_child_soft_tissue_treatment`
   - cleaned: …gn |⏎| Lipoma | 64%–70% (including variants) | • Solitary: M = F | Trunk. | Monotonous sheets of mature adipocytes. | Chr…
   - raw: (no word to anchor on)
6. `mixed_range_dashes` · `clinical_reference/pdq_treatment_types_agnostic_cancer_therapies`
   - cleaned: …imable in the TKI-naïve group and was 9.9 months (95% CI, 7.4–13.0) in the TKI-pretreated group. The median follow-up was 2…
   - raw: lecular alterations as pan-cancer tissue-agnostic targets. Nat Cancer 4 (12): 1622-1626, 2023. [PUBMED Abstract] Tateo V, Marchese PV, Mollica V, et al.: Agnostic Approvals in Oncol
7. `rare_figure_dash` · `research_literature/genitourinary_nicotinamide_n_methyltransferase_epigenetically_acti_pmc13334132`
   - cleaned: …he FN1 promoter region relative to Mock cells (Figure). ChIP‒qPCR primers targeting the FN1 promoter (Figure) were used t…
   - raw: (no word to anchor on)
8. `rare_non-breaking_hyphen` · `clinical_reference/label_mesna_mesna_injection_solution_a880160b`
   - cleaned: …p in the detoxification process is the binding of mesna to 4‑hydroxy-ifosfamide forming a non-urotoxic 4-sulfoethylthioif…
   - raw: (no word to anchor on)
9. `rare_hyphen_U+2010` · `clinical_reference/label_pomalidomide_pomalidomide_capsule_84678d19`
   - cleaned: …PomalidomideREMS.com or by calling the REMS Call Center at 1‐866‐245‐7925.⏎Venous and Arterial Thromboembolism⏎Deep venou…
   - raw: (no word to anchor on)
10. `rare_narrow_no-break_space` · `research_literature/brain_cytokine_induced_killer_cells_combined_with_temozolo_pmc13662175`
   - cleaned: …by-time interaction among the three groups through Week 4 (p = 0.0054). At Week 4, both TMZ and TMZ+CIK showed significan…
   - raw: (no word to anchor on)

## word_damage

line-break hyphenation, fused or split words

Hits 35 in 27 documents. By kind: `fused_camel` 34, `letter_split` 1


Examples (cleaned text beside the raw source):

1. `fused_camel` · `clinical_trials/leukemia_vaccination_by_leukemic_apoptotic_corpse_autologous_pu_nct01146262`
   - cleaned: … disease⏎- Bone marrow and/or peripheral blasts >50% before chemotherapyBlasts >=2.4 10*8 (collected prior to chemotherapy) available No c…
   - raw: ogressive disease * Bone marrow and/or peripheral blasts \>50% before chemotherapyBlasts \>=2.4 10\*8 (collected prior to chemotherapy) available No contraindication to cytapheresis * AML in CR2, ex
2. `letter_split` · `clinical_reference/label_everolimus_zortress_everolimus_tablet_e082a024`
   - cleaned: …s⏎Serious Infections⏎Kidney Graft Thrombosis [ see Warnings an d Precautions]⏎Hepatic Artery Thrombosis [ see Warnings and P…
   - raw: ghts do not include all the information needed to use ZORTRESS safely and effectively. See full prescribing information for ZORTRESS. ZORTRESS ® (everolimus) tablets, for 
3. `fused_camel` · `clinical_reference/pdq_soft_tissue_sarcoma_rhabdomyosarcoma_treatment`
   - cleaned: …eFavorable Any IWild-typeLow RiskNegativeFavorableAnyIIWild-typeUnfavorable >5 cmI, IIOrbit AnyIII⏎⏎## Treatment of Progressive or Recu…
   - raw: (match not found in raw: this text is not in the raw download)
4. `fused_camel` · `clinical_reference/pdq_soft_tissue_sarcoma_rhabdomyosarcoma_treatment`
   - cleaned: … ARST2032 Risk Assignment for Low-Risk PatientsSubsetFusion statusTumor Site Tumor Size Surgical-pathological Group MYOD1 or TP53 S…
   - raw: (match not found in raw: this text is not in the raw download)
5. `fused_camel` · `research_literature/brain_an_orthotopic_xenograft_model_for_preclinical_evalua_pmc13721890`
   - cleaned: …mpuwa®, Fresenius Kabi, 40676.00.00)Sterilize using 0.22-µm syringeAliquot and store ≤6 months at −20°CStore thawed aliquots at 4°C an…
   - raw: (match not found in raw: this text is not in the raw download)
6. `fused_camel` · `clinical_reference/label_rituximab_truxima_rituximab_abbs_injection_sol_9af3ddc7`
   - cleaned: …hs thereafter or based on clinical evaluation.⏎Treatment of relapseAdminister TRUXIMA as a 1,000 mg intravenous infusion on relapse, and …
   - raw: (match not found in raw: this text is not in the raw download)
7. `fused_camel` · `research_literature/brain_tunneling_nanotubes_regulate_mitochondrial_homeostas_pmc13578765`
   - cleaned: …ochondrial functionality was assessed by labeling them with mitoTracker RED CMXRos or tetramethylrhodamine methyl ester (TMRM), whi…
   - raw:  which mitochondrial functionality was assessed by labeling them with mitoTracker RED CMXRos or tetramethylrhodamine methyl ester (TMRM), which are retained by energetically active mitochondr
8. `fused_camel` · `research_literature/sarcoma_targeting_sqle_mediated_cholesterol_metabolism_to_pr_pmc13603089`
   - cleaned: …andidate genes within this cluster were evaluated using the cytoHubba plugin in Cytoscape to identify key functional hubs. To ide…
   - raw: ive core candidate genes within this cluster were evaluated using the cytoHubba plugin in Cytoscape to identify key functional hubs. To identify the key hub gene, the five candidates were e
9. `fused_camel` · `research_literature/breast_cervical_metastasis_from_primary_breast_carcinoma_a_pmc13286867`
   - cleaned: …trial neoplasia: excluded as the patient had never received tamoxifenMetastasis from primary breast carcinoma: confirmed by concordance of …
   - raw: (match not found in raw: this text is not in the raw download)
10. `fused_camel` · `research_literature/pancreatic_esco1_stabilizes_nufip2_through_acetylation_ubiquiti_pmc13672342`
   - cleaned: …Genomes (KEGG) enrichment analyses were performed using the clusterProfiler package. NUFIP2-related differentially expressed genes were…
   - raw: Genes and Genomes (KEGG) enrichment analyses were performed using the clusterProfiler package. NUFIP2-related differentially expressed genes were predominantly enriched in biological processes as

## duplicates

repeated sentences/paragraphs inside a document; near-duplicate chunks across documents

Hits 7,915 in 1,485 documents. By kind: `repeated_sentence_in_document` 4,204, `exact_duplicate_chunk_across_documents` 3,711

- exact_duplicate_chunk_groups: 3,711
- exact_duplicate_chunks: 10,202
- near_duplicate_pairs: 15,708

Examples (cleaned text beside the raw source):

1. `repeated_sentence_in_document` · `clinical_reference/pdq_head_and_neck_adult_nasopharyngeal_treatment`
   - cleaned: x2: table notes t primary tumor n regional lymph node m distant metastasis
   - raw: (match not found in raw: this text is not in the raw download)
2. `exact_duplicate_chunk_across_documents` · `clinical_reference/pancreatic_cancer` · chunk `clinical_reference/pancreatic_cancer::7`
   - cleaned: 2 chunks in 2 documents: 'Palliation of symptoms may be achieved with conventional treatment (systemic chemotherapy).\n\nPalliative measur'
   - raw: (raw not located: no locator for source 'legacy_header')
3. `repeated_sentence_in_document` · `clinical_reference/label_cladribine_cladribine_tablet_e0b363cb`
   - cleaned: x2: in patients with prior malignancy or with increased risk of malignancy evaluate the benefits and risks of the use of cladribine on an indivi
   - raw: (match not found in raw: this text is not in the raw download)
4. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_temozolomide_temozolomide_capsule_28fae355` · chunk `clinical_reference/label_temozolomide_temozolomide_capsule_28fae355::2`
   - cleaned: 5 chunks in 5 documents: '**2.2 Recommended Dosage and Dosage Modifications for Newly Diagnosed Glioblastoma.** Administer Temozolomide '
   - raw:  Warnings and Precautions (5.1 , 5.2 , 5.4 , 5.5 , 5.6) 
5. `repeated_sentence_in_document` · `clinical_trials/sarcoma_radiation_therapy_to_treat_musculoskeletal_tumors_nct00186992`
   - cleaned: x2: range of motion occurrence of organ specific e g
   - raw: (match not found in raw: this text is not in the raw download)
6. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_mercaptopurine_mercaptopurine_tablet_4bae5ffb` · chunk `clinical_reference/label_mercaptopurine_mercaptopurine_tablet_4bae5ffb::10`
   - cleaned: 2 chunks in 2 documents: '**5.5 Macrophage Activation Syndrome.** Macrophage activation syndrome (MAS) (hemophagocytic lymphohistiocytos'
   - raw:  54;420 
7. `repeated_sentence_in_document` · `clinical_reference/label_lurbinectedin_zepzelca_lurbinectedin_injection_pow_632bb50c`
   - cleaned: x2: withhold reduce the dose or permanently discontinue zepzelca based on severity
   - raw: (match not found in raw: this text is not in the raw download)
8. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_flutamide_eulexin_flutamide_capsule_0a905e25` · chunk `clinical_reference/label_flutamide_eulexin_flutamide_capsule_0a905e25::5`
   - cleaned: 2 chunks in 2 documents: '**Stage B2-C Prostatic Carcinoma.** Treatment with Eulexin capsules and the goserelin acetate implant did not '
   - raw: ess. If at any time, a patient has jaundice, or their ALT rises above 2 times the upper limit of normal, Eulexin ® should be immediately discontinued with close follow-up of liver 
9. `repeated_sentence_in_document` · `clinical_reference/label_everolimus_everolimus_tablet_59cb86d5`
   - cleaned: x2: patients receiving the drug should be managed in facilities equipped and staffed with adequate laboratory and supportive medical resources
   - raw: (match not found in raw: this text is not in the raw download)
10. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_methotrexate_methotrexate_injection_solution_0d63ba29` · chunk `clinical_reference/label_methotrexate_methotrexate_injection_solution_0d63ba29::17`
   - cleaned: 3 chunks in 3 documents: '**5.2 Hypersensitivity Reactions.** Hypersensitivity reactions, including anaphylaxis, can occur with methotre'
   - raw: muscular, subcutaneous, or intrathecal use Initial U.S. Approval: 1953 Hospira, Inc. 

## structure

empty sections, orphan markers, ragged or flattened tables, orphan lead-ins

Hits 1,040 in 627 documents. By kind: `orphan_lead_in_at_chunk_end` 1,012, `ragged_table` 27, `orphan_marker` 1

- tables_checked: 470
- long_numeric_lines_informational_precision_0_of_10: 992

Examples (cleaned text beside the raw source):

1. `ragged_table` · `clinical_reference/pdq_head_and_neck_adult_laryngeal_treatment`
   - cleaned: 27 rows with column counts [2, 3]: | T Category | T Criteria |
   - raw: ation therapy (IMRT) had higher subclinical hypothyroidism (51.1% vs. 27.3%; P = .021), peaking around 1 year after radiation therapy. Younger age, hypopharynx/larynx primary, no
2. `orphan_marker` · `clinical_reference/label_amifostine_ethyol_amifostine_injection_a17563f2`
   - cleaned: '-'
   - raw: (no word to anchor on)
3. `orphan_lead_in_at_chunk_end` · `clinical_trials/leukemia_study_of_ct071_injection_in_rrmm_or_ppcl_nct05838131` · chunk `clinical_trials/leukemia_study_of_ct071_injection_in_rrmm_or_ppcl_nct05838131::12`
   - cleaned: nd of treatment (up to 12 months))⏎⏎Secondary outcome measures the record lists: ‖ - DLT after CT071 infusion - Evaluate DLT and adve
   - raw: mean a worse outcome. From first dose of study drug adminisration to end of treatment (up to 12 months) Adverse Events (AE) after CT071 infusion An assessment of severity grade will be made according
4. `ragged_table` · `clinical_reference/pdq_coping_feelings_depression`
   - cleaned: 14 rows with column counts [2, 3]: | Question | Symptom |
   - raw:  NIH Websites Are Changing Per Executive Order 14434 , federal agencies are now using "Super Intelligence" (SI) in place of "Artificial Intelligence" (AI). You
5. `orphan_lead_in_at_chunk_end` · `clinical_trials/lymphoma_polymorphism_of_the_igh_locus_regulatory_region_as_a_p_nct01715623` · chunk `clinical_trials/lymphoma_polymorphism_of_the_igh_locus_regulatory_region_as_a_p_nct01715623::3`
   - cleaned: ld thus finally provide answers to 5 questions which are currently un-addressed: ‖ * IgH 3'RR genotypes⏎* The serum accumulation of t
   - raw: vels of IgG and IgE production in normal individuals). This study should thus finally provide answers to 5 questions which are currently un-addressed: * How the 3'RR alleles are linked to IgG allotypes 
6. `ragged_table` · `clinical_reference/pdq_bone_osteosarcoma_treatment`
   - cleaned: 25 rows with column counts [2, 4]: | Treatment Group | Treatment Group | Treatment Options |
   - raw: on of patients with lower-grade tumors in the cohorts reported.[ 23 - 25 ] A meta-analysis concluded that systemic adjuvant chemotherapy improves the prognosis for patients with 
7. `orphan_lead_in_at_chunk_end` · `clinical_reference/pdq_advanced_cancer_planning_hospice` · chunk `clinical_reference/pdq_advanced_cancer_planning_hospice::4`
   - cleaned: y benefits to patients, their families, and caregivers, including the following: ‖ - A holistic approach to care by an interdisciplin
   - raw: ow. Benefits of Hospice Hospice care offers many benefits to patients, their families, and caregivers, including the following: A holistic approach to care by an interdi
8. `ragged_table` · `clinical_reference/pdq_treatment_side_effects_fatigue_fatigue`
   - cleaned: 14 rows with column counts [2, 4]: | Instrument | Description | Reference |
   - raw:  NIH Websites Are Changing Per Executive Order 14434 , federal agencies are now using "Super Intelligence" (SI) in place of "Artificial Intelligence" (AI). You
9. `orphan_lead_in_at_chunk_end` · `clinical_reference/pdq_lymphoma_hodgkin_lymphoma_treatment_during_pregnancy` · chunk `clinical_reference/pdq_lymphoma_hodgkin_lymphoma_treatment_during_pregnancy::6`
   - cleaned: Evidence (chemotherapy during the first trimester): ‖ - Chemotherapy that is administered during the fir
   - raw: be considered.[ 15 ] Chemotherapy Evidence (chemotherapy during the first trimester): Chemotherapy that is administered during the first trimester has been associate
10. `ragged_table` · `clinical_reference/pdq_lymphoma_adult_hodgkin_treatment`
   - cleaned: 12 rows with column counts [2, 4]: | Stage | Stage Description | Illustration |
   - raw: edominant HL (NLPHL) Latest Updates to This Summary (02/12/2025) About This PDQ Summary General Informat

## metadata

missing or inconsistent licence, URL, title, tier, cancer type; source type

Hits 0 in 0 documents. By kind: none


## truncation

documents or chunks ending mid-sentence

Hits 8,893 in 2,306 documents. By kind: `chunk_ends_mid_sentence` 8,688, `document_ends_mid_sentence` 205


Examples (cleaned text beside the raw source):

1. `document_ends_mid_sentence` · `clinical_reference/label_carboplatin_kyxata_carboplatin_injection_f91c48da`
   - cleaned: …Made in Switzerland
   - raw: ma, LLC New Jersey 07054, USA Made in Switzerland 
2. `chunk_ends_mid_sentence` · `clinical_reference/label_raloxifene_raloxifene_hydrochloride_raloxifene_f5c25553` · chunk `clinical_reference/label_raloxifene_raloxifene_hydrochloride_raloxifene_f5c25553::17`
   - cleaned: …60 mg once daily) was assessed in a placebo-controlled multinational trial of 10,101 postmenopausal women (age
   - raw: Frequency ≥2.0% and in more Raloxifene Hydrochloride Tablets-Treated (60 mg Once Daily) Women than Placebo-Treated Women A: Placebo incidence greater than or equal to raloxifene hydrochloride 
3. `document_ends_mid_sentence` · `clinical_reference/label_cisplatin_cisplatin_injection_powder_508496cb`
   - cleaned: …Made in Italy
   - raw: are, LLC Paramus, NJ 07652 Made in Italy 
4. `chunk_ends_mid_sentence` · `research_literature/gastric_tumor_associated_macrophages_in_gastric_cancer_perit_pmc13579403` · chunk `research_literature/gastric_tumor_associated_macrophages_in_gastric_cancer_perit_pmc13579403::0`
   - cleaned: …munosuppressive microenvironment, macrophage polarization, peritoneal metastasis, tumor-associated macrophages
   - raw: outcomes of this devastating disease. Keywords: gastric cancer, immunosuppressive microenvironment, macrophage polarization, peritoneal metastasis, tumor-associated macrophages status released display-pdf yes is-olf no 
5. `document_ends_mid_sentence` · `clinical_reference/label_hydroxyurea_xromi_hydroxyurea_solution_4b37d336`
   - cleaned: …Part Number: D001506/1
   - raw:  U.S. Patent: 12,409,156 Part Number: D001506/1 
6. `chunk_ends_mid_sentence` · `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214` · chunk `research_literature/melanoma_association_of_braf_mutation_status_with_histopathol_pmc13410214::4`
   - cleaned: …essive behavior occurring in younger patients, with more frequent superficial spreading subtype histology, and
   - raw: mutant melanomas display different clinical features, with a more aggressive behavior occurring in younger patients, with more frequent superficial spreading subtype histology, and a higher tendency to metast
7. `document_ends_mid_sentence` · `clinical_trials/lung_lmb_9_immunotoxin_in_treating_patients_with_advanced_s_nct00019435`
   - cleaned: … hormonal therapy Radiotherapy: At least 3 weeks since prior radiotherapy and recovered Surgery: Not specified
   - raw: sourea) and recovered Endocrine therapy: At least 3 weeks since prior hormonal therapy Radiotherapy: At least 3 weeks since prior radiotherapy and recovered Surgery: Not specified ALL 18 Years ADULT OLDER_ADULT Ir
8. `chunk_ends_mid_sentence` · `research_literature/colorectal_prognostic_and_diagnostic_significance_of_annexin_a1_pmc13410380` · chunk `research_literature/colorectal_prognostic_and_diagnostic_significance_of_annexin_a1_pmc13410380::0`
   - cleaned: …Keywords: annexin 1, colorectal cancer, neoadjuvant therapy, rectal cancer diagnosis, rectal cancer prognosis
   - raw: certify ANXA1 diagnostic and therapeutic relevance in RC patients. Keywords: annexin 1, colorectal cancer, neoadjuvant therapy, rectal cancer diagnosis, rectal cancer prognosis status released displa
9. `document_ends_mid_sentence` · `clinical_reference/label_eflapegrastim_rolvedon_eflapegrastim_xnst_injectio_6e436115`
   - cleaned: …Manufactured by: Spectrum Pharmaceuticals, Inc. Lake Forest, IL 60045 U.S. License No. 2312
   - raw: equirements for proper disposal of used syringes. Manufactured by: Spectrum Pharmaceuticals, Inc. Lake Forest, IL 60045 U.S. License No. 2312 
10. `chunk_ends_mid_sentence` · `research_literature/gastric_analysis_of_differences_between_early_onset_and_late_pmc13529541` · chunk `research_literature/gastric_analysis_of_differences_between_early_onset_and_late_pmc13529541::12`
   - cleaned: …ases of EO-EGC were treated with curative ESD, whereas 4 of the 37 cases of LO-EGC required additional surgery
   - raw: en the disease is at an earlier stage. This also explains why all 37 cases of EO-EGC were treated with curative ESD, whereas 4 of the 37 cases of LO-EGC required additional surgery due to deeper

## overlap

chunks of one document sharing more than 60% of their words (measure only)

Hits 36,324 in 3,756 documents. By kind: `adjacent_pair` 21,283, `distant_pair` 15,041

- pairs: 36,324
- adjacent_pairs: 21,283

Examples (cleaned text beside the raw source):

1. `adjacent_pair` · `patient_facing/pdq_myeloma_myeloma_treatment` · chunk `patient_facing/pdq_myeloma_myeloma_treatment::19`
   - cleaned: 19 & 20: 0.82
   - raw: aType": "json" } } }; window.ncidsNavInfo = { nav: { id: "11932", menu_type: "section-nav"}, item_id: 940608}; <meta name="description" content="Treatment of plasma cell 
2. `distant_pair` · `clinical_reference/label_ifosfamide_ifosfamide_injection_powder_91e433a9` · chunk `clinical_reference/label_ifosfamide_ifosfamide_injection_powder_91e433a9::6`
   - cleaned: 6 & 31: 0.86
   - raw:  Warnings and Precautions ( 5.8 ) 10/2026 
3. `adjacent_pair` · `clinical_trials/gastric_study_of_anti_pd_l1_in_combination_with_chemo_radio_th_nct02735239` · chunk `clinical_trials/gastric_study_of_anti_pd_l1_in_combination_with_chemo_radio_th_nct02735239::10`
   - cleaned: 10 & 11: 0.81
   - raw: NCT02735239 LUD2015-005 2015-005298-19 EUDRACT_NUMBER ESR 15-10891 OTHER AstraZeneca reference number 2015 NIH https://reporter.nih.gov/quickSearch/2015 Ludwig Institute for
4. `distant_pair` · `clinical_trials/ovarian_evaluation_of_response_to_the_neoadjuvant_chemotherapy_nct02792959` · chunk `clinical_trials/ovarian_evaluation_of_response_to_the_neoadjuvant_chemotherapy_nct02792959::14`
   - cleaned: 14 & 16: 0.92
   - raw: ctional Imaging (Fusion MRI and FDG-PET-CT) IMOVA 2021-03 COMPLETED 2014-08 2017-01 ACTUAL 2017-08 ACTUAL 2016-04-26 2016-06-02 2016-06-08 ESTIMATED 2020-12-11 2021-03-25 2021-04-21 
5. `adjacent_pair` · `wikipedia_general/proton_therapy` · chunk `wikipedia_general/proton_therapy::3`
   - cleaned: 3 & 4: 0.72
   - raw: 1372383267 1164549 Proton therapy https://en.wikipedia.org/wiki/Proton_therapy 2026-08-31T13:54:54Z {{Short desc
6. `distant_pair` · `clinical_reference/label_bortezomib_bortezomib_bortezomib_injection_powd_b605b541` · chunk `clinical_reference/label_bortezomib_bortezomib_bortezomib_injection_powd_b605b541::33`
   - cleaned: 33 & 35: 1.00
   - raw:  Number of Patients (N=331) Data were missing at baseline for one patient 
7. `adjacent_pair` · `research_literature/prostate_diet_and_physical_activity_as_mediators_of_weight_lo_pmc13504590` · chunk `research_literature/prostate_diet_and_physical_activity_as_mediators_of_weight_lo_pmc13504590::18`
   - cleaned: 18 & 19: 0.69
   - raw: response to clinic advertisements. Eligibility criteria included age ≥18 years, suitability for low-to-moderate physical activity as confirmed by the study physician, ability to atte
8. `distant_pair` · `clinical_trials/gastric_s0415_cetuximab_in_treating_patients_with_metastatic_e_nct00096031` · chunk `clinical_trials/gastric_s0415_cetuximab_in_treating_patients_with_metastatic_e_nct00096031::7`
   - cleaned: 7 & 9: 0.89
   - raw: r at University of Arkansas for Medical Sciences Little Rock Arkansas 72205 United States 34.74648 -92.28959 Eden Medical Center Castro Valley California 94546 United States 37.6941
9. `adjacent_pair` · `clinical_reference/pdq_breast_breast_prevention` · chunk `clinical_reference/pdq_breast_breast_prevention::36`
   - cleaned: 36 & 37: 0.68
   - raw:  women with breast cancer and 96973 women without the disease. Lancet 360 (9328): 187-95, 2002. [PUBMED Abstract] Cuzick J, Sestak I, Bonanni B, et al.: Selective oestrogen recept
10. `distant_pair` · `clinical_reference/pdq_leukemia_child_aml_treatment_pdq_childhood_cml_treatment` · chunk `clinical_reference/pdq_leukemia_child_aml_treatment_pdq_childhood_cml_treatment::9`
   - cleaned: 9 & 34: 0.61
   - raw: Type": "json" } } }; window.ncidsNavInfo = { nav: { id: "11922", menu_type: "section-nav"}, item_id: 947382}; { "@context":

## budget_trim

list items / table rows dropped by the per-document word budget (marker left)

Hits 840 in 161 documents. By kind: `list_cut_to_ellipsis` 735, `table_truncated` 105


Examples (cleaned text beside the raw source):

1. `list_cut_to_ellipsis` · `clinical_reference/pdq_leukemia_cll_treatment`
   - cleaned: …g IGH mutational status as the gold standard for prognosis.⏎- ...⏎⏎### Follow-Up After Treatment⏎⏎CT scans have a very limite…
   - raw: (no word to anchor on)
2. `table_truncated` · `clinical_reference/pdq_breast_breast_treatment`
   - cleaned: …; T1, N1mi, M0 | G1 | Positive | Negative | Negative | IA |⏎(table truncated)⏎⏎## Surgical Treatment for Breast Cancer⏎⏎Operable breast ca…
   - raw:  in DCIS and invasive breast cancer incidence since the 1970s, attributable to the widespread adoption of both postmenopausal hormone therapy and screening mammography. In the last de
3. `list_cut_to_ellipsis` · `patient_facing/hodgkin_lymphoma`
   - cleaned: …(below 10.5).⏎- Being male.⏎- Being aged 45 years or older.⏎- ...⏎⏎### Hodgkin lymphoma can recur (come back) after it has be…
   - raw: (raw not located: no locator for source 'legacy_header')
4. `table_truncated` · `clinical_reference/pdq_head_and_neck_adult_laryngeal_treatment`
   - cleaned: …aglottic space, and/or inner cortex of thyroid cartilage. |⏎(table truncated)⏎⏎## Treatment Option Overview for Laryngeal Cancer⏎⏎### Surg…
   - raw:  online . Last accessed January 16, 2025. Spaulding CA, Hahn SS, Constable WC: The effectiveness of treatment of lymph nodes in cancers of the pyriform sinus and supraglottis. Int J Ra
5. `list_cut_to_ellipsis` · `clinical_reference/pdq_lung_small_cell_lung_treatment`
   - cleaned: …e A1) Esophagitis was increased with twice-daily treatment.⏎- ...⏎⏎**Adjuvant treatment after chemoradiation therapy.**⏎⏎Evid…
   - raw: (no word to anchor on)
6. `table_truncated` · `clinical_reference/pdq_thymus_cancer_thymoma_treatment`
   - cleaned: …- |⏎| Myasthenia gravis association. | Approximately 46%. |⏎(table truncated)⏎⏎### Thymic Carcinoma⏎⏎Thymic carcinoma is a TET that exhibi…
   - raw: oma cases, showed that disease-free survival at 10 years varied (see Table 1 ).[ 37 , 38 ] In these series, stage and complete resection were significant independent prognostic factor
7. `list_cut_to_ellipsis` · `patient_facing/pdq_thyroid_thyroid_treatment`
   - cleaned: …ibitors are being studied to treat advanced thyroid cancer.⏎- ...⏎⏎**Watchful waiting.**⏎⏎Watchful waiting is closely monitor…
   - raw: (no word to anchor on)
8. `table_truncated` · `clinical_reference/pdq_skin_melanoma_treatment`
   - cleaned: …ctive local/regional therapy including surgical resection |⏎(table truncated)⏎⏎### Excision⏎⏎Surgical excision remains the primary modalit…
   - raw:  Treatment of Stage II Melanoma Treatment of Resectable Stage III Melanoma Treatment of Unresectable Stage III, Stage IV, and Recurrent Melanoma 
9. `list_cut_to_ellipsis` · `clinical_reference/pdq_leukemia_adult_aml_treatment`
   - cleaned: …hs; hazard ratio [HR] for death, 0.78; one-sided P = .009).⏎- ...⏎⏎**Oral azacitidine.**⏎⏎Evidence (oral azacitidine):⏎⏎- The…
   - raw: (no word to anchor on)
10. `table_truncated` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …--- | --- |⏎| 0 | No findings | No findings | No findings |⏎(table truncated)⏎⏎**Xerostomia and salivary hypofunction caused by antiemetic…
   - raw:  vary by classification, intensity, and duration of cancer therapy. Table 1 shows examples of these oral complications. Table 1. Medically Necessary Oral Interventions, by Type of

## table_spanning_cells

a spanning table cell repeated once per column

Hits 1,190 in 128 documents. By kind: `adjacent_identical_cells` 1,190


Examples (cleaned text beside the raw source):

1. `adjacent_identical_cells` · `clinical_reference/pdq_lymphoma_child_hodgkin_treatment`
   - cleaned: …r bulky disease; IIB | IIIA | IVA |⏎| COG | High (AHOD0831) |   |   | IIIB | IVB |⏎| EuroNet-PHL-C1 | Low (TG1) | IA; IB | IIA | …
   - raw: (no word to anchor on)
2. `adjacent_identical_cells` · `clinical_reference/pdq_bladder_bladder_treatment`
   - cleaned: …NM Stage III**⏎| Stage | TNM | Description | Illustration |⏎| --- | --- | --- | --- |⏎| IIIA | T3a, T3b, T4a, N0, M0 | –pT3a = Micros…
   - raw: (no word to anchor on)
3. `adjacent_identical_cells` · `clinical_reference/pdq_head_and_neck_adult_oropharyngeal_treatment`
   - cleaned: … Definitions of TNM Stage 0**⏎| Stage | TNM | Description |⏎| --- | --- | --- |⏎| 0 | Tis, N0, M0 | Tis = Carcinoma in situ. |⏎| 0 | …
   - raw: (no word to anchor on)
4. `adjacent_identical_cells` · `clinical_reference/non_small_cell_lung_cancer`
   - cleaned: …ented in Table 5.⏎⏎**Table 5. Treatment Options for NSCLC**⏎| Stage (TNM Definitions) | Stage (TNM Definitions) | Treatment Options |⏎| --- | --- | --- |⏎| Occult NSCLC | Oc…
   - raw: (raw not located: no locator for source 'legacy_header')
5. `adjacent_identical_cells` · `clinical_reference/pdq_lung_small_cell_lung_treatment`
   - cleaned: …Stage SCLC**⏎| Standard treatment | Etoposide + cisplatin |⏎| --- | --- |⏎| Standard treatment | Etoposide + carboplatin |⏎| Other re…
   - raw: (no word to anchor on)
6. `adjacent_identical_cells` · `clinical_reference/pdq_skin_child_melanoma_treatment`
   - cleaned: …r 95% Confidence Interval | Upper 95% Confidence Interval |⏎| --- | --- | --- | --- |⏎| Age <1 | 85 | 63 | 94 |⏎| Ages 1–4 | 83 | 71 …
   - raw: (no word to anchor on)
7. `adjacent_identical_cells` · `clinical_reference/pdq_leukemia_child_aml_treatment_pdq_childhood_jmml_treatment`
   - cleaned: …nce of organ infiltration, most commonly splenomegaly |⏎|   | 4. Absence of the BCR::ABL1 fusion gene | 4. Absence of the BCR::ABL1 fusion gene |⏎|   | 5. Absence of a KMT2A rearrangement | 5. Absence of a…
   - raw: y splenomegaly 4. Absence of the BCR :: ABL1 fusion gene 5. Absence of a KMT2A re
8. `adjacent_identical_cells` · `clinical_reference/pdq_bone_ewing_treatment`
   - cleaned: …y Sites of Bone Disease**⏎| Primary Site | Incidence Rate |⏎| --- | --- |⏎| Skull | 5% |⏎| Spine | 7% |⏎| Rib | 11% |⏎| Sternum, scap…
   - raw: (no word to anchor on)
9. `adjacent_identical_cells` · `clinical_reference/pdq_head_and_neck_adult_laryngeal_treatment`
   - cleaned: …odes (N) for Laryngeal Cancer**⏎| N Category | N Criteria |⏎| --- | --- |⏎| NX | Regional lymph nodes cannot be assessed. |⏎| N0 | No…
   - raw: (no word to anchor on)
10. `adjacent_identical_cells` · `clinical_reference/pdq_vulvar_vulvar_treatment`
   - cleaned: … --- | --- | --- |⏎| I | I | Tumor confined to the vulva. |⏎| IA | IA | Tumor size ≤2 cm and stromal invasion ≤1 mm. |⏎| IB | IB | …
   - raw: y\/v1\/" }, "ctsConfig":{ "apiServer":"https:\/\/clinicaltrialsapi.cancer.gov\/api\/v2", "printApiBase":"https:\/\/www.cancer.gov\/CTS.Print", "zipConversionEndp

## empty_brackets

brackets left empty after a template or reference was removed

Hits 73 in 54 documents. By kind: `empty_pair` 73


Examples (cleaned text beside the raw source):

1. `empty_pair` · `wikipedia_general/apoptosis`
   - cleaned: …on with the second p silent ( ) and the second p pronounced (). In English, the p of the Greek -pt- consonant cluster is t…
   - raw: (no word to anchor on)
2. `empty_pair` · `clinical_trials/liver_safety_and_efficacy_of_doxorubicin_adsorbed_to_magneti_nct00054951`
   - cleaned: …. Allocation: Non randomized. Masking: None. Enrollment: 30 (). Start date: 2001-06.⏎⏎## Conditions⏎⏎The record lists thes…
   - raw: (no word to anchor on)
3. `empty_pair` · `wikipedia_general/lymph_node`
   - cleaned: …rm a network of lymphatic vessels () and flows into a space () underneath the capsule called the subcapsular sinus. From h…
   - raw: (no word to anchor on)
4. `empty_pair` · `wikipedia_general/carcinoma`
   - cleaned: …carcinomas⏎- () Adenocarcinoma, NOS⏎- () Linitis plastica⏎- () Vipoma⏎- () Cholangiocarcinoma⏎- () Hepatocellular carcinom…
   - raw: (no word to anchor on)
5. `empty_pair` · `wikipedia_general/erythropoietin`
   - cleaned: …⏎Exogenous erythropoietin, recombinant human erythropoietin (), is produced by recombinant DNA technology in cell culture …
   - raw: (no word to anchor on)
6. `empty_pair` · `clinical_trials/general_imatinib_in_dermatofibrosarcoma_protuberans_dfsp_nct00122473`
   - cleaned: …. Allocation: Non randomized. Masking: None. Enrollment: 30 (). Start date: 2004-01. Completion date: 2007-01.⏎⏎## Conditi…
   - raw: (no word to anchor on)
7. `empty_pair` · `clinical_trials/sarcoma_new_therapeutic_strategies_for_patients_with_ewing_s_s_nct00001335`
   - cleaned: …. Phase: Phase2. Primary purpose: Treatment. Enrollment: 90 (). Start date: 1993-04. Completion date: 2002-01.⏎⏎## Conditi…
   - raw: (no word to anchor on)
8. `empty_pair` · `clinical_trials/general_cart_19_cells_for_r_r_b_all_nct03391739`
   - cleaned: …e: Treatment. Allocation: Na. Masking: None. Enrollment: 20 (). Start date: 2016-01. Completion date: 2019-12.⏎⏎## Conditi…
   - raw: (no word to anchor on)
9. `empty_pair` · `clinical_trials/sarcoma_a_study_of_alrt1057_in_patients_with_aids_related_kapo_nct00002188`
   - cleaned: …. Phase: Phase2. Primary purpose: Treatment. Enrollment: 27 ().⏎⏎## Conditions⏎⏎The record lists these conditions: Sarcoma…
   - raw: (no word to anchor on)
10. `empty_pair` · `clinical_trials/sarcoma_seroprevalence_of_kaposi_s_sarcoma_herpes_virus_in_the_nct00026728`
   - cleaned: …us: Completed. Study type: Observational. Enrollment: 20169 (). Start date: 2001-02. Completion date: 2005-12.⏎⏎## Conditi…
   - raw: (no word to anchor on)

## preservation

cleaned words absent from the raw text (inserted or altered)

Hits 4 in 4 documents. By kind: `suspect_inserted_words` 4

- located_by_source: `{"dailymed": 719, "pdq_catalog": 317, "clinicaltrials": 1400, "medlineplus": 65, "europepmc": 1401, "wikipedia": 245}`
- not_located_by_source: `{"legacy_header": 23, "wikipedia": 2}`
- not_located_reasons: `{"legacy_header: no locator for source 'legacy_header'": 23, "wikipedia: no revision cache entry": 2}`
- template_vocabulary: `{"dailymed": ["lactation", "nonclinical", "populations"], "pdq_catalog": ["notes", "truncated"], "clinicaltrials": ["accepted", "age", "allocation", "arms", "completion", "conditions", "criteria", "date", "design", "eligibility", "eligible", "enrollment", "following", "frame", "healthy", "interventions", "keywords", "lists", "masking", "maximum", "measures", "minimum", "not", "outcome", "overall", "phase", "primary", "purpose", "record", "registry", "secondary", "sex", "start", "status", "summary", "these", "this", "time", "type", "volunteers"], "medlineplus": ["overview"], "europepmc": ["abstract", "conclusions"], "wikipedia": []}`
- template_vocabulary_sizes: `{"dailymed": 3, "pdq_catalog": 2, "clinicaltrials": 40, "medlineplus": 1, "europepmc": 2, "wikipedia": 0}`

Examples (cleaned text beside the raw source):

1. `suspect_inserted_words` · `wikipedia_general/odds_ratio`
   - cleaned: px
   - raw: he marginal probabilities. ==Example== [[Image:odds ratio map.svg|300px|right|thumb|A graph showing how the log odds ratio relates to the underlying probabilities of the outcome ''X
2. `suspect_inserted_words` · `wikipedia_general/kaplanmeier_estimator`
   - cleaned: di
   - raw: 1383113000 3168650 Kaplan–Meier estimator https://en.wikipedia.org/wiki/Kaplan%E2%80%93Meier_estimator 2026-11-01T01:33:48Z {{Short description|Non-parametric statistic us
3. `suspect_inserted_words` · `research_literature/colorectal_association_between_red_and_processed_meat_consumpti_pmc12181564`
   - cleaned: fg
   - raw: (match not found in raw: this text is not in the raw download)
4. `suspect_inserted_words` · `clinical_reference/pdq_thyroid_child_thyroid_treatment`
   - cleaned: cytopathologybethesda
   - raw: (match not found in raw: this text is not in the raw download)
