# Graph attention network-driven single-cell omics analysis reveals how B4GALNT1-mediated glycosylation remodelling of the ferroptosis–pyroptosis network promotes drug resistance in hepatocellular carcinoma

> Source: https://europepmc.org/article/PMC/PMC13670205
> Open-access research article, full text from Europe PMC / PMC OA.
> License: cc by (https://creativecommons.org/licenses/by/4.0/)
> Journal: Clinical and Translational Medicine; published 2026
> DOI: 10.1002/ctm2.70873
> Curated excerpt: abstract, introduction, results, discussion and conclusions only. Methods, references, figures, tables, acknowledgements, author lists and funding statements removed.
> Research findings, not clinical guidance. Not medical advice.
> Trimmed to ~3200 words.

## Abstract

**Background.** Acquired resistance to sorafenib in hepatocellular carcinoma (HCC) is accompanied by coordinated changes in oxidative-stress handling and regulated cell-death pathways, yet how membrane organisation connects these adaptations is not fully resolved. We therefore examined whether B4GALNT1, a ganglioside biosynthetic glycosyltransferase, couples changes in ganglioside composition and lipid-raft architecture to ferroptosis regulation and caspase-1/GSDMD-associated signalling in sorafenib-resistant HCC.

**Methods.** We combined TCGA-LIHC analysis, single-cell transcriptomics, pathway-level analyses, and graph attention network modelling with a treatment-annotated local cohort of 92 patients with HCC who received sorafenib. Functional experiments were conducted in Huh7/Huh7-SR cells and additional liver-tumour models using B4GALNT1 gain- and loss-of-function, an independent second-sgRNA knockout clone, GM1 rescue, and re-expression of either wild-type B4GALNT1 or the catalytic-loss D358A variant. Validation included ganglioside profiling, detergent-resistant membrane isolation, lipid-raft disruption/repletion, ferroptosis-directed pharmacology, cell-death measurements, and xenograft studies.

**Results.** B4GALNT1 was enriched in tumour-associated hepatocyte populations and was upregulated in Huh7-SR cells. In the local cohort, higher B4GALNT1 protein abundance tracked with less favourable response to sorafenib and poorer survival outcomes. Increasing B4GALNT1 shifted ganglioside abundance toward GM2/GM1/GD2 and increased GM1-enriched raft-associated fractions, whereas knockout produced reciprocal changes. B4GALNT1-high cells showed increased GPX4 and SLC7A11, reduced lipid peroxidation and labile Fe2
+, and lower ferroptotic injury. At the same time, caspase-1/GSDMD-associated signalling and IL-1β/IL-18 release increased without widespread terminal membrane lysis. Exogenous GM1 partially rescued knockout-associated changes, and wild-type B4GALNT1 restored the phenotype more effectively than the D358A mutant. Concordant directional effects were observed in additional cell models and in xenografts.

**Conclusions.** The data are consistent with a model in which B4GALNT1 reshapes ganglioside composition and GM1-enriched membrane microdomains, thereby supporting a drug-adapted state that combines greater ferroptosis resistance with restricted caspase-1/GSDMD-associated membrane permeabilisation. This integrated phenotype accompanies reduced sorafenib responsiveness and offers a mechanistic basis for acquired resistance in HCC.

**HIGHLIGHTS.** B4GALNT1 is associated with sorafenib resistance and poorer outcomes in treated HCC.B4GALNT1 remodels gangliosides and lipid rafts, limiting ferroptotic injury.Caspase-1/GSDMD signalling increases without widespread terminal membrane lysis.Genetic rescue and cross-model studies support B4GALNT1 specificity.

## Introduction

Hepatocellular carcinoma (HCC) contributes substantially to global cancer mortality, with liver cancer showing marked geographic variation in both incidence and death rates according to GLOBOCAN 2022., For advanced or unresectable disease, systemic treatment remains central to disease control. Sorafenib, a multikinase inhibitor, has long been used in advanced HCC and has produced an overall-survival benefit in randomised studies. Its clinical activity, however, is limited by modest response rates and the frequent emergence of acquired resistance during prolonged exposure. Loss of drug sensitivity shortens the duration of benefit and facilitates subsequent progression. Mechanistically, sorafenib resistance is multifactorial and has been linked to altered drug handling, compensatory signalling, microenvironmental adaptation, and rewiring of regulated cell-death pathways., A better understanding of upstream regulators that coordinate several of these adaptive processes may reveal how resistant states are established and maintained.

Drug-exposed tumour cells can survive by resetting the thresholds that govern regulated cell death. Ferroptosis is defined by iron-dependent accumulation of damaging lipid peroxides and has become an important component of the sorafenib-resistance framework in HCC.,, Pyroptosis, in contrast, is an inflammatory membrane-permeabilising program in which inflammatory caspases cleave gasdermins such as GSDMD to generate pore-forming fragments. Structural and biochemical work has clarified how CASP1 recognises and processes GSDMD, establishing a molecular basis for this execution step. In cancer, however, the consequences of pyroptotic signalling can vary with context and signal intensity, and several reports discuss a continuum between fully lytic and sublethal states.,, These observations raise the possibility that drug resistance may involve coordinated adjustment of ferroptotic defence, inflammatory-caspase activity, and the extent of membrane permeabilisation rather than isolated changes in a single death pathway.

Cancer-associated glycosylation changes can influence receptor trafficking, cell surface interactions, metabolism, and signal organisation, thereby contributing to tumour progression and treatment adaptation.,, Membrane glycosphingolipids add another regulatory layer because their composition affects the physical and signalling properties of the plasma membrane. Cholesterol- and sphingolipid-rich lipid rafts act as dynamic membrane domains that concentrate selected receptors and signalling proteins and can alter pathway efficiency or partner availability., Gangliosides are prominent raft-associated glycosphingolipids, and GM1 in particular can modulate receptor organisation within these domains., In liver cancer models, interference with ganglioside biosynthesis has been reported to reduce proliferation and spheroid growth, while broader reviews of HCC highlight potential links among glycosphingolipids, stem-like traits, and therapy resistance. On this basis, altered ganglioside synthesis may influence drug adaptation by reshaping membrane microdomains that control stress and cell-death signalling.

## Results

**B4GALNT1 expression in HCC and its association with clinical features and outcome.** Within TCGA-LIHC, B4GALNT1 transcript levels were higher in HCC than in adjacent or other non-tumour liver samples (Figure). A separate comparison based on tumour status showed the same overall direction (Figure), supporting a tumour-associated increase in B4GALNT1 expression.

B4GALNT1 abundance also differed across clinicopathological categories. Expression generally rose with advancing pathological T stage and overall stage (Figure and), and N1 cases showed higher values than N0 cases (Figure). No clear M-stage trend was inferred because the metastatic subgroup was small; the comparison involving M1 was therefore treated cautiously (Figure).

Patients in the B4GALNT1-high stratum had shorter overall survival than those in the low-expression stratum (Figure). Expression was likewise higher among patients who experienced an overall-survival event than among censored patients (Figure). ROC analysis further showed that B4GALNT1 separated tumour from non-tumour samples with an AUC of approximately.915 (Figure). These cohort-level observations indicate association with HCC status and outcome but do not, by themselves, establish diagnostic or prognostic performance in an independent population.

**Single-cell transcriptome reveals enrichment of B4GALNT1 in hepatocyte populations and its association with ferroptosis/pyroptosis-related phenotypes.** Single-cell RNA-sequencing data were next used to map B4GALNT1 across the cellular compartments represented in HCC. UMAP clustering followed by canonical-marker annotation resolved the principal parenchymal and immune populations in the dataset (Figure and). Comparison of normal-adjacent and tumour specimens also revealed shifts in the relative abundance of hepatocyte-associated and immune-cell populations (Figure).

B4GALNT1 expression localised mainly to hepatocyte-associated regions of the atlas and was comparatively low in most non-parenchymal populations (Figure). Reanalysis of the hepatocyte compartment separated differentiated, stem-like malignant, and proliferative malignant subclusters (Figure), highlighting transcriptional heterogeneity within the hepatocyte lineage.

Tumour-derived hepatocytes had higher anti-ferroptosis and pyroptosis-susceptibility scores than hepatocytes from adjacent-normal tissue (Figure and). Because these metrics were derived from gene-expression signatures, they were interpreted as pathway-related transcriptional states rather than direct evidence that either death program had been executed.

Within hepatocytes, B4GALNT1 expression correlated positively with GPX4, GSDMD, and IL1B (r =.29,.34, and.41, respectively; all p <.001; Figure). These single-cell correlations support co-variation among the measured genes but are not sufficient to infer direct regulatory relationships.

**Local clinical cohort analysis supports the association between B4GALNT1 expression and sorafenib response in HCC.** To extend the public dataset observations into a treatment-annotated clinical setting, B4GALNT1 protein was evaluated in tumour specimens from 92 patients with HCC who received sorafenib between 2022 and 2023. Immunohistochemical H-scores were used for quantification, and the cohort was divided at the median into B4GALNT1-high and B4GALNT1-low groups (46 patients each; Figure).

B4GALNT1 H-scores were greater in patients categorised as poor responders or with progressive disease than in patients with disease control (Figure). Consistently, poor response/progression accounted for 60.9% of the B4GALNT1-high group but 28.3% of the low-expression group, whereas disease-control status was more frequent in the low-expression group (71.7% vs. 39.1%; Figure). Kaplan–Meier curves showed shorter progression-free and overall survival in the high-expression group (log-rank p =.0018 and p =.0015, respectively; Figure). In multivariable Cox analysis, high B4GALNT1 expression remained associated with overall survival (HR = 1.97, 95% CI 1.07–3.61, p =.028; Figure).

Thus, the local treatment-annotated cohort independently supported an association between elevated B4GALNT1 protein and less favourable sorafenib response and clinical outcome. Given the retrospective design and cohort size, these findings were treated as exploratory clinical validation rather than as establishment of a predictive biomarker.

**Pathway enrichment and GAT prioritisation link B4GALNT1 to glycosphingolipid and regulated cell-death programs.** We then positioned B4GALNT1 within broader HCC molecular programs by dividing TCGA-LIHC tumours according to B4GALNT1 expression and examining differential expression, gene-set enrichment, and gene-level correlations.

The transcriptomic contrast between B4GALNT1-high and B4GALNT1-low tumours revealed widespread expression differences (Figure), indicating that the two strata occupy distinct transcriptional states.

Pathway analysis showed enrichment of several glycan- and lipid-associated programs in tumours with higher B4GALNT1. O-glycan biosynthesis was significantly enriched (Figure), while ganglio-series glycosphingolipid biosynthesis and sphingolipid metabolism showed concordant enrichment trends (Figure and). These pathway-level associations were not interpreted as evidence that B4GALNT1 directly catalyses protein O-glycosylation.

Gene sets related to ferroptosis and pyroptosis also differed between the B4GALNT1 expression strata (Figure), and glutathione-metabolism genes were enriched in the high-expression group (Figure). Together, these findings linked B4GALNT1 abundance to redox- and regulated-cell-death-associated transcriptional programs.

Within TCGA-LIHC, B4GALNT1 showed positive Spearman's associations with GSDMD, SLC7A11, CASP1, and GCNT2 (Figure). These analyses were used to identify genes that vary with B4GALNT1 expression and were not considered evidence of direct molecular regulation.

Taken together, the population-level data placed B4GALNT1 within a transcriptional context that includes glycosphingolipid/sphingolipid metabolism, glutathione handling, and ferroptosis- and pyroptosis-related programs.

To evaluate network-level relationships, expression features were integrated with gene-interaction topology in a graph attention network (GAT), and its classification performance was compared with support vector machine and random forest models (Figure).

The GAT produced a higher ROC performance than the SVM and RF comparators (Figure). Its confusion matrix also showed good agreement between predicted and observed classes for B4GALNT1-high versus B4GALNT1-low status (Figure), indicating stable discrimination in the analysed dataset.

Model-derived feature rankings placed B4GALNT1 among the highest-priority nodes and assigned it the largest normalised importance score. Other highly ranked genes included GPX4, SLC7A11, GSDMD, NLRP3, TFRC, SLC3A2, ALOX15, NFE2L2, IL1B, PYCARD, CASP4, and ST6GAL1 (Figure). The functions represented by these genes span ferroptosis, lipid-peroxide control, inflammasome signalling, and glycosylation.

A Circos representation was then used to visualise cross-module connectivity in the integrated glycosylation–ferroptosis–pyroptosis network (Figure). B4GALNT1 connected with glycosylation-associated genes including ST6GAL1, GCNT2, and MGAT5, as well as with regulators of ferroptosis and inflammatory cell-death signalling such as GPX4, SLC7A11, TFRC, ALOX15, GSDMD, NLRP3, CASP1, CASP4, IL1B, and PYCARD.

Overall, the network analysis prioritised B4GALNT1 as a cross-module node associated with glycosylation, ferroptosis, and pyroptosis-related gene programs in HCC.

**B4GALNT1 is significantly upregulated in the acquired-resistant Huh7-SR cell line.** We next compared parental Huh7 cells with the long-term sorafenib-resistant derivative Huh7-SR to determine whether acquisition of resistance was accompanied by altered B4GALNT1 expression.

B4GALNT1 protein abundance was higher in Huh7-SR than in Huh7 cells (Figure), and RT-qPCR showed a concordant increase in transcript abundance (Figure). Relative to parental cells, Huh7-SR cells retained a higher JC-1 red/green ratio and ATP content, released less LDH after sorafenib exposure, and exhibited a larger resistance index (Figure). During continued drug exposure, Huh7-SR cells also maintained viability more effectively than Huh7 cells (Figure).

These measurements confirmed the acquired-resistant phenotype of Huh7-SR and showed that increased B4GALNT1 expression accompanied the resistant state.

**B4GALNT1 upregulation drives resistance, whereas KO restores sorafenib sensitivity.** Stable gain- and loss-of-function models were used to test how B4GALNT1 abundance influences the response to sorafenib (Figure). Western blotting and RT-qPCR verified increased expression in Oe-B4GALNT1 cells and effective depletion in KO-B4GALNT1 cells (Figure).

Immunofluorescence showed the expected increase in B4GALNT1 signal after overexpression and decrease after knockout (Figure). Morphologically, Oe-B4GALNT1 cultures appeared denser, whereas KO-B4GALNT1 cultures were less compact (Figure). Under drug-free conditions, proliferation was modestly higher after B4GALNT1 overexpression and lower after knockout (Figure).

Sorafenib-response measurements showed reciprocal effects of B4GALNT1 manipulation. Oe-B4GALNT1 shifted the dose–response curve toward lower sensitivity, while KO-B4GALNT1 increased sensitivity (Figure). Colony formation and EdU incorporation were greater in Oe-B4GALNT1 cells and lower in KO cells during sorafenib treatment (Figure). Annexin V/PI analysis showed the largest drug-associated death fraction after knockout and the smallest after overexpression (Figure). Time-course measurements likewise showed sustained protection in Oe-B4GALNT1 cells and the greatest viability loss in KO cells (Figure). Relative IC50 values followed the same ordering (Figure).

Across these functional assays, increasing B4GALNT1 reduced sorafenib responsiveness, whereas B4GALNT1 loss increased drug sensitivity.

**B4GALNT1 suppresses ferroptotic injury while promoting restricted caspase-1/GSDMD signalling.** Multiple biochemical and imaging endpoints were used to define the ferroptosis-associated phenotype after B4GALNT1 manipulation. Oe-B4GALNT1 cells showed lower C11-BODIPY oxidation (Figure) and less FerroOrange-detectable labile Fe2
+ (Figure and left subpanel of Figure). The GSH/GSSG ratio was higher in the overexpression condition (right subpanel of Figure), consistent with a more reducing intracellular environment. MDA and DCF-DA measurements likewise showed reduced lipid-peroxidation products and total ROS (Figure). Transmission electron microscopy documented corresponding mitochondrial changes (Figure). GPX4 and SLC7A11 protein abundance increased with B4GALNT1 overexpression and declined after knockout (Figure), while PI staining showed fewer membrane-compromised cells under the tested stress condition (Figure). Figure summarises the integrated phenotype.

At the same time, cleaved caspase-1 and GSDMD-N increased with B4GALNT1 overexpression (Figure), together with greater IL-1β and IL-18 secretion (Figure). Annexin V/PI was used as a general death-status measurement rather than as a pyroptosis-specific classifier (Figure). Immunofluorescence showed increased membrane-associated GSDMD-N in the overexpression condition (Figure).

Taken together, B4GALNT1-high cells displayed reduced ferroptosis-associated injury while simultaneously showing stronger caspase-1/GSDMD signalling and cytokine release. The membrane-permeability kinetics remained restricted and did not indicate widespread terminal lysis.

**B4GALNT1 drives ganglioside metabolic reprogramming and promotes lipid-raft remodelling enriched with GM1/GM2.** We next examined whether B4GALNT1 alters ganglioside composition and membrane-domain organisation by comparing WT, Oe-NC, Oe-B4GALNT1, and KO-B4GALNT1 cells.

TLC resolved distinct GM3, GM2, and GM1 patterns across the four groups (Figure). Oe-B4GALNT1 increased GM2 and GM1 band intensity, whereas knockout reduced these signals; WT and Oe-NC were similar. Densitometric analysis confirmed the same pattern (Figure). GM2 immunofluorescence increased after overexpression and decreased after knockout (Figure), and GM1 staining changed in the same direction (Figure).

Targeted quantification further showed greater GM2, GM1, and GD2 abundance in Oe-B4GALNT1 cells and lower values after knockout (Figure). In detergent-resistant membrane fractions, GM1 enrichment was greatest with B4GALNT1 overexpression and lowest after knockout, with WT and Oe-NC at intermediate levels (Figure). These data demonstrate changes in ganglioside composition and raft-associated GM1 enrichment but do not constitute a direct metabolic-flux measurement.

Orthogonal membrane-domain assays provided additional support for the B4GALNT1–ganglioside–raft relationship. Acute MβCD exposure reduced DRM-associated GM1 enrichment across genetic backgrounds (Figure), whereas cholesterol replenishment partially recovered the phenotype (Figure). DRM fractions showed corresponding changes in Flotillin-1, Caveolin-1, and CTxB-detected GM1 (Figure). In a separate ferroptosis-focused module, erastin increased PI-positive cells and ferrostatin-1 blunted this effect (Figure).

Thus, higher B4GALNT1 shifted ganglioside abundance toward GM2/GM1/GD2 and increased the GM1-enriched raft-associated fraction, whereas B4GALNT1 loss caused the reverse pattern.

**B4GALNT1 perturbation is associated with secondary changes in cell surface glycan readouts.** To determine whether ganglioside remodelling was accompanied by broader changes in surface glycan readouts, lectin-based measurements and O-glycoproteomic profiles were compared among WT, KO-B4GALNT1, Oe-NC, and Oe-B4GALNT1 cells.

VVA and SBA immunofluorescence was stronger and more continuous at the cell surface after B4GALNT1 overexpression and weaker after knockout (Figure), corresponding to altered O-GalNAc- and T-antigen-reactive lectin binding. Flow-cytometric histograms and mean fluorescence intensity measurements showed increased binding of VVA, SBA, and RCA-I in Oe-B4GALNT1 cells and lower binding after knockout (Figure).

Lectin blots similarly showed stronger VVA- and SBA-reactive bands across several molecular-weight regions after B4GALNT1 overexpression and weaker signals after knockout, while Ponceau S staining indicated comparable total protein loading (Figure).

Representative O-glycopeptide MS/MS spectra and Tn/T annotations are presented in Figure. Quantitative O-glycoproteomics showed higher relative abundance of Tn/T-antigen-associated structures and total O-glycan signal in Oe-B4GALNT1 cells and lower abundance in KO-B4GALNT1 cells (Figure). Because B4GALNT1 is a ganglioside biosynthetic enzyme, these glycan changes were interpreted as secondary consequences of altered ganglioside/membrane organisation rather than as direct protein O-GalNAc catalysis by B4GALNT1.

**GM1 supplementation partially reverses ferroptosis-associated changes and restores caspase-1/GSDMD-related signalling.** After establishing B4GALNT1-dependent changes in gangliosides and raft organisation, exogenous GM1 was used to test whether the cell-death-associated phenotype of B4GALNT1-deficient cells could be partially reversed. The Huh7-SR-derived Vector, Oe-B4GALNT1, KO-B4GALNT1, and KO-B4GALNT1 + GM1 groups used for these assays are summarised in Figure.

C11-BODIPY showed the lowest lipid ROS in Oe-B4GALNT1 cells and the highest signal after B4GALNT1 knockout; GM1 addition reduced the knockout-associated increase (Figure). GPX4 and SLC7A11 were increased with B4GALNT1 overexpression and decreased after knockout, whereas GM1 partially restored both proteins; ACSL4 and PTGS2 changed in the reciprocal direction (Figure).

In the same rescue series, cleaved CASP1/CASP1 and GSDMD-N increased after B4GALNT1 overexpression and fell after knockout, with partial restoration following GM1 supplementation (Figure). IL-1β and IL-18 secretion followed a similar pattern (Figure). CASP1–GM1 colocalisation was strongest in Oe-B4GALNT1 cells, weakest in KO cells, and partly restored by GM1 in the knockout background (Figure).

Overall, exogenous GM1 partially reversed the ferroptosis-associated changes and restored several caspase-1/GSDMD-related readouts in B4GALNT1-deficient cells, supporting a functional contribution of ganglioside-dependent membrane organisation.

**GM1 supplementation partially restores sorafenib tolerance in B4GALNT1-deficient cells.** To assess whether GM1 also affected drug tolerance in B4GALNT1-deficient cells, KO-B4GALNT1 + Sorafenib and KO-B4GALNT1 + GM1 + Sorafenib groups were compared using viability, cell-death, dose–response, colony-formation, and redox measurements (Figure).

CCK-8 measurements showed higher viability after GM1 rescue in KO cells (Figure). Annexin V/PI flow cytometry indicated a lower drug-associated death fraction after GM1 supplementation (Figure). Dose–response analysis showed a higher IC50 after GM1 addition (Figure), and colony growth under prolonged drug exposure was also increased (Figure). Cellular GSH measurements changed in the same direction as the functional recovery after GM1 supplementation (Figure).

Together, these findings indicate that GM1 partially restores sorafenib tolerance after B4GALNT1 loss, consistent with a functional role for ganglioside-dependent membrane organisation.

**Cross-model, genetic specificity, and pharmacological validation.** Cross-model validation in HepG2, a hepatoblastoma-derived liver-tumour model, and MHCC97H, an HCC model, together with their sorafenib-resistant derivatives, reproduced the principal directional changes associated with B4GALNT1 manipulation in sorafenib response, ferroptosis-associated readouts, and caspase-1/GSDMD-related signalling (Figure).

To assess guide and clone specificity, an independent KO-2 clone generated with a second sgRNA targeting a distinct B4GALNT1 exon was examined in both Huh7 and Huh7-SR cells. WT and sgNC controls showed comparable profiles, whereas KO-2 reduced B4GALNT1, GPX4, and SLC7A11 protein abundance and lowered GPX4/SLC7A11 mRNA (Figure). Cleaved CASP1, GSDMD-N, and IL-1β/IL-18 secretion were likewise decreased (Figure). The 72-h sorafenib dose–response curve remained right-shifted in Huh7-SR relative to Huh7, while KO-2 shifted the response leftward within each background (Figure). KO-2 also increased MDA, DCF-DA-detected ROS, PI-positive cells, and MitoSOX-detected mitochondrial ROS (Figure).

Functional specificity was further examined in Huh7-SR cells using time-resolved membrane-permeability and pharmacological rescue assays. PI/YO-PRO-1 uptake kinetics, LDH release, cleaved caspase-3 measurements, and caspase-inhibitor experiments characterised restricted caspase-1/GSDMD-associated membrane permeabilisation (Figure). Oe-B4GALNT1 cells reached the first detectable YO-PRO-1-positive event earlier, whereas KO

-B4GALNT1 cells reached this endpoint later (Figure); a measurable fraction of YO-PRO-1-positive cells continued to exclude PI at 24 h (Figure). In parallel ferrostatin-1 rescue modules, KO-B4GALNT1 + Sorafenib produced higher lipid ROS and LDH release and lower viability and ATP, whereas ferrostatin-1 reversed these changes. Oe-B4GALNT1 + Sorafenib showed the opposite profile, which was maintained or further improved by ferrostatin-1 (Figure).
