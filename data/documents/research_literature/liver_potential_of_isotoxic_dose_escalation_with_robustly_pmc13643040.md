# Potential of isotoxic dose escalation with robustly optimized VMAT and IMPT for large hepatocellular carcinoma according to baseline liver function

> Source: https://europepmc.org/article/PMC/PMC13643040
> Open-access research article, full text from Europe PMC / PMC OA.
> License: cc by
> Journal: Journal of Applied Clinical Medical Physics; published 2026
> DOI: 10.1002/acm2.70846
> Curated excerpt: abstract, introduction, results, discussion and conclusions only. Methods, references, figures, tables, acknowledgements, author lists and funding statements removed.
> Research findings, not clinical guidance. Not medical advice.

## Abstract

**Background.** Large hepatocellular carcinoma (HCC) adjacent to gastrointestinal (GI) organs presents a constrained radiotherapy problem because dose escalation is limited by both hepatic reserve and serial-organ tolerance. Although intensity-modulated proton therapy (IMPT) can reduce uninvolved liver irradiation, its achievable advantage over volumetric modulated arc therapy (VMAT) may depend on baseline liver function and robustness to treatment uncertainties.

**Purpose.** To present and demonstrate a robust isotoxic dose-escalation framework for evaluating IMPT and VMAT in large HCC adjacent to GI organs while accounting for baseline liver function and treatment uncertainty.

**Methods.** Thirteen patients with HCC (equivalent tumor diameter, 3.0–20.9 cm) underwent comparative IMPT and VMAT treatment planning. Robust optimization incorporated 5-mm setup uncertainty for both modalities and 3% range uncertainty for IMPT. Dose escalation was performed using a fixed dose per fraction of 3.87 Gy while varying the maximum acceptable number of fractions, N
max, under non-cirrhotic, Child-Pugh A (CP-A), and Child-Pugh B (CP-B) liver-function assumptions. Liver mean dose constraints were evaluated on nominal dose, while serial-organ constraints were assessed using both nominal dose and voxel-wise maximum dose across uncertainty scenarios. Unirradiated liver volume normalized to standard liver volume (ULV/SLV) was used to estimate the relative hazard of radiation-induced liver disease (RILD).

**Results.** In the nominal-dose analysis, IMPT achieved a higher N
max than VMAT in 5 of 13, 8 of 13, and 8 of 13 patients under non-cirrhotic, CP-A, and CP-B assumptions, respectively, with mean ΔN
max values of 0.38, 1.23, and 1.69 fractions. Similar trends were observed in the voxel-wise maximum-dose analysis, where mean ΔN
max values were 0.00, 1.08, and 1.77 fractions, respectively. VMAT dose escalation was predominantly limited by mean liver dose, whereas IMPT was more frequently constrained by GI maximum-dose limits, indicating a shift from liver reserve to serial-organ tolerance as the primary limiting factor. Among patients with an IMPT dose-escalation advantage, IMPT maintained higher ULV/SLV and correspondingly lower estimated RILD hazard despite treatment escalation.

**Conclusions.** IMPT provides greater isotoxic dose-escalation potential than VMAT for selected patients with large HCC, particularly when impaired baseline liver function causes photon therapy to be limited by mean liver dose. The proton advantage is ultimately constrained by robust GI organ-at-risk tolerances, emphasizing the importance of integrating baseline liver function, liver reserve, and uncertainty-aware serial-organ evaluation into modality selection and treatment planning.

Keywords: dose escalation, hepatocellular Carcinoma; Liver baseline function, intensity-modulated proton and photon therapy, robust optimization and evaluation

## Introduction

Large hepatocellular carcinoma (HCC) adjacent to gastrointestinal (GI) organs presents a constrained radiotherapy problem: tumor dose escalation must be balanced against residual hepatic reserve and serial-organ tolerance. This balance is particularly difficult in patients with underlying liver disease, where baseline liver function may determine the safe prescription as much as tumor size or geometry.,,

The ASTRO clinical practice guideline supports external beam radiotherapy for appropriately selected patients with primary liver cancer and emphasizes a risk-adaptive, individualized approach to dose and fractionation based on tumor extent, organ-at-risk proximity, and baseline liver function. In this context, the clinically relevant question is not only whether a plan can meet a fixed prescription, but how far dose can be escalated while respecting liver-function-specific and serial-organ constraints.

Intensity-modulated proton therapy (IMPT) may improve this therapeutic window by reducing low- and intermediate-dose exposure to uninvolved liver compared with photon therapy. Proton-specific RILD studies further suggest that unirradiated liver volume normalized to standard liver volume (ULV/SLV) provides liver-reserve information beyond mean liver dose (MLD) alone., However, the benefit of liver sparing may be limited when large tumors abut stomach, duodenum, bowel, or heart, where focal maximum-dose constraints can become the dominant barrier to escalation.

Prior proton-versus-photon comparisons in HCC have used dosimetric, model-based, iso-TCP, or iso-NTCP approaches, but many were performed at fixed prescription levels, relied on nominal or PTV-based evaluation, or did not fully address uncertainty-sensitive GI constraints.,,,,,,,, For large HCC near GI mucosa, such comparisons may bias modality selection because setup and range uncertainties can materially affect near-maximum serial-organ dose.

We therefore evaluated IMPT and VMAT using an isotoxic robust dose-escalation framework for large HCCs near GI organs. Dose escalation was assessed separately under non-cirrhotic, Child-Pugh A, and Child-Pugh B liver-function assumptions using a fixed dose per fraction and variable maximum fraction number, N
max. Serial-organ constraints were evaluated using both nominal dose and voxel-wise maximum dose across uncertainty scenarios, and ULV/SLV was used to estimate residual RILD hazard at the respective modality-specific N
max.

## Results

**Achievable maximum fraction number.** The equivalent tumor diameter ranged from 3.0 to 20.9 cm, and tumor volume ranged from 14.6 to 4768.5 cm3. For patient-level visualization, patients were ranked from 1 to 13 by increasing equivalent tumor diameter.

In the nominal-dose analysis, IMPT achieved a higher maximum fraction number, N
max, than VMAT in 5 of 13, 8 of 13, and 8 of 13 patients under the non-cirrhotic, CP-A, and CP-B assumptions, respectively (Figure). The corresponding mean ∆N
max, defined as N
max,IMPT—N
max,VMAT, was 0.38, 1.2, and 1.7 fractions. Equal N
max was observed in 5, 4, and 4 patients, respectively, while VMAT achieved a higher N
max in 3, 1, and 1 patients, respectively.

In the voxel-wise maximum-dose analysis, with MLD evaluated using the nominal dose, IMPT achieved a higher N
max than VMAT in 4 of 13, 7 of 13, and 8 of 13 patients under the non-cirrhotic, CP-A, and CP-B assumptions, respectively (Figure). The mean ∆N
max was 0.0, 1.1, and 1.8 fractions for the corresponding liver-function assumptions. Equal N
max was observed in 5, 5, and 4 patients, respectively, while VMAT achieved a higher N
max in 4, 1, and 1 patients, respectively.

**Dose-limiting factors.** The distribution of recorded dose-limiting factors differed between modalities (Figure). In the nominal-dose analysis, IMPT plans were more frequently limited by GI tract maximum-dose constraints, whereas VMAT plans were more frequently limited by MLD. This pattern was observed across all three liver-function assumptions, with an increasing contribution of MLD among IMPT plans as the assumed liver baseline changed from non-cirrhotic to CP-B.

In the voxel-wise maximum-dose analysis, the same overall pattern was observed: IMPT dose escalation remained predominantly limited by GI tract maximum-dose constraints, while VMAT dose escalation remained predominantly limited by MLD. Heart maximum dose was an infrequent limiting factor in both modalities and both analyses. The corresponding frequency summaries are provided in Tables and.

**Association between tumor size and IMPT-VMAT difference in N
max.** The association between tumor size and ∆N
max is shown in Figures and. In the nominal-dose analysis, the Pearson correlation coefficient between equivalent tumor diameter and ∆ N
max was 0.27, 0.49, and 0.40 under the non-cirrhotic, CP-A, and CP-B assumptions, respectively. The corresponding correlations using tumor volume were 0.17, 0.38, and 0.27. When grouped by equivalent tumor diameter, tumors smaller than 8 cm showed no average IMPT advantage, with a mean ∆ N
max of −0.25 fractions across all liver baselines. For tumors measuring 8–12 cm, the mean ∆N
max was 0.40, 2.00, and 3.00 fractions under the non-cirrhotic, CP-A, and CP-B assumptions, respectively. For tumors larger than 12 cm, the corresponding mean ∆N
max values were 1.00, 1.75, and 2.00 fractions.

In the voxel-wise maximum-dose analysis, the Pearson correlation coefficient between equivalent tumor diameter and ∆N
max was 0.18, 0.40, and 0.25 under the non-cirrhotic, CP-A, and CP-B assumptions, respectively. The corresponding correlations using tumor volume were 0.13, 0.31, and 0.14. For tumors smaller than 8 cm, the mean ∆N
max was −0.75, −0.25, and −0.25 fractions under the non-cirrhotic, CP-A, and CP-B assumptions, respectively. For tumors measuring 8–12 cm, the mean ∆Nmax
 was 0.00, 1.80, and 3.40 fractions. For tumors larger than 12 cm, the corresponding mean ∆N
max values were 0.75, 1.50, and 1.75 fractions.

**Estimated reduction in RILD hazard using ULV/SLV.** Among patients in whom IMPT achieved a higher N
max, IMPT was also associated with lower estimated RILD hazard in most liver-function assumptions. In the nominal-dose analysis, the mean estimated RILD hazard reduction among patients with an IMPT N
max advantage was 80.2% using the male reference SLV and 84.7% using the female reference SLV under the non-cirrhotic assumption. The corresponding reductions were 70.7% and 76.9% under the CP-A assumption, and 35.5% and 38.9% under the CP-B assumption.

In the voxel-wise maximum-dose analysis, the corresponding mean estimated RILD hazard reductions among patients with an IMPT N
max advantage were 84.0% and 87.7% under the non-cirrhotic assumption, 73.3% and 79.1% under CP-A, and 40.2% and 43.9% under CP-B, using the male and female reference SLV assumptions, respectively.

Individual patient-level ULV/SLV values and estimated RILD hazard reductions at modality-specific N
max are provided in Table.

## Discussion

This study evaluated an isotoxic robust dose-escalation framework for large HCCs near GI organs, comparing IMPT and VMAT under non-cirrhotic, CP-A, and CP-B liver-function assumptions. The principal finding was that the relative advantage of IMPT increased as hepatic reserve became more restrictive. In both nominal-dose and voxel-wise maximum-dose analyses, the proton-photon difference in achievable N
max was small under the non-cirrhotic assumption but larger under CP-A and CP-B assumptions, indicating that the potential benefit of IMPT is greatest when photon escalation is limited by hepatic reserve.

The dose-limiting patterns support this interpretation. VMAT escalation was predominantly limited by MLD, whereas IMPT escalation was more frequently limited by maximum dose to adjacent GI organs. This suggests that IMPT reduced the liver-dose burden sufficiently to shift the limiting factor from a parallel-organ liver constraint toward focal serial-organ constraints. Therefore, the clinical value of IMPT in this setting depends on whether improved liver sparing can be translated into dose escalation without exceeding robust GI or heart maximum-dose limits.

MLD remains the guideline-based liver constraint for HCC radiotherapy and was therefore retained as the primary isotoxic escalation criterion. However, proton-specific RILD studies suggest that ULV/SLV provides complementary information by quantifying preserved liver reserve., In the present analysis, RILD hazard was evaluated at the respective modality-specific N
max, rather than at a fixed prescription level. Among patients with an IMPT N
max advantage, IMPT generally maintained higher ULV/SLV and lower estimated RILD hazard than VMAT despite escalation to a higher fraction number. This indicates that, in selected patients, the additional dose escalation achievable with IMPT did not fully consume its liver-reserve advantage.

The relationship between tumor size and IMPT benefit was not monotonic. The association between equivalent tumor diameter and ΔN
max was stronger under the CP-A and CP-B assumptions than under the non-cirrhotic assumption, consistent with increasing MLD limitation in VMAT as hepatic reserve became more restricted. However, the similar regression trends observed for the CP-A and CP-B groups suggest a saturation effect, whereby further proton benefit becomes increasingly constrained by adjacent serial organs and the upper tested fraction number rather than by liver dose. This explains why intermediate-sized tumors showed the largest mean proton advantage, whereas very large tumors did not demonstrate proportionally greater benefit.

Importantly, the reduced ΔN
max observed in tumors larger than 12 cm did not indicate loss of the intrinsic liver-sparing advantage of IMPT. At the respective modality-specific maximum achievable prescription, IMPT continued to preserve higher ULV/SLV and lower estimated RILD hazard than VMAT (Table), indicating that, for very bulky tumors, the principal benefit of IMPT shifts from greater dose escalation toward better preservation of functional liver reserve.

Robustness evaluation materially affected the comparison. The mean IMPT advantage under the non-cirrhotic assumption decreased when serial-organ constraints were evaluated using voxel-wise maximum dose, while advantages persisted under CP-A and CP-B assumptions. In the non-cirrhotic analysis, two cases already favored VMAT under nominal evaluation (∆N
max = ‒1), but the difference widened to and, respectively, when serial-organ constraints were evaluated using voxel-wise maximum dose. IMPT N
max decreased from 12 to 10 fractions in the first case and from 8 to 7 fractions in the second case, whereas VMAT remained unchanged at 13 and 9 fractions. Both IMPT plans were limited by maximum dose with the heart that was located within 5 mm from the CTV, indicating that setup and range uncertainties amplified focal dose to the adjacent serial organ. This demonstrates that nominal-dose evaluation alone may overestimate dose escalation when steep gradients are placed near GI mucosa. For large HCCs close to stomach, duodenum, bowel, or heart, voxel-wise maximum-dose evaluation provides a more conservative and clinically relevant estimate of achievable escalation with proton, particularly in the non-cirrhotic patient cohort.

Several limitations should be acknowledged. This was a planning study in a limited cohort, and the RILD hazard estimates were based on published ULV/SLV hazard ratios rather than observed clinical toxicity. The analysis assumed reproducible breath hold during simulation and treatment, potentially supported by active breathing control or non-invasive ventilation-assisted breath hold. Therefore, the absolute N
max values are expected to depend on the motion-management strategy, because residual motion directly affects setup uncertainty, robust target coverage, and near-maximum dose to adjacent GI organs. Nevertheless, the relative escalation advantage of IMPT over VMAT, particularly under CP-A and CP-B assumptions, is expected to remain relevant because it is primarily driven by reduced uninvolved liver dose and preservation of ULV/SLV. The breath-hold assumption is consistent with contemporary proton liver SBRT practice patterns reported in the recent NRG Oncology survey, which emphasized motion management, image guidance, and robustness handling of setup and range uncertainties for proton SBRT and hypofractionated liver treatments. The 5-mm setup and 3% range uncertainty used in this study are therefore clinically representative, although delivered-dose accumulation with daily anatomy, bowel motion, and adaptive replanning was not modeled. Finally, patient-specific sex, height, and weight were unavailable, requiring reference SLV assumptions, and voxel-wise maximum dose is conservative and may overestimate delivered focal dose if the worst-case voxel dose is not realized consistently during treatment.,, In addition, although the same boundary-search principle was applied to both modalities, the decision to perform targeted re-optimization depended on planner assessment of whether a failed constraint was plausibly recoverable. The reported N
max should therefore be interpreted as the highest achievable fraction number under the applied planning strategy, rather than as a mathematically unique global maximum.

In summary, IMPT provided the greatest isotoxic escalation benefit when liver function was compromised and VMAT escalation was limited by MLD. However, the benefit was constrained by robust GI and heart maximum-dose limits. These findings support a modality-selection framework that integrates baseline liver function, MLD, ULV/SLV, tumor size, and robust serial-organ dose, rather than relying on any single dosimetric endpoint.

## Conclusions

IMPT provided greater isotoxic dose-escalation potential than VMAT for selected patients with large HCC, with the greatest relative benefit observed under CP-A and CP-B liver-function assumptions. The advantage resulted primarily from improved sparing of uninvolved liver, which shifted the dominant dose-limiting factor from MLD with VMAT toward focal GI organ constraints with IMPT. Importantly, among patients with a higher IMPT N
max, the proton plans generally retained a higher ULV/SLV and lower estimated RILD hazard at their respective escalated dose levels. Robust evaluation of serial-organ dose materially affected the modality comparison and should be incorporated alongside baseline liver function and liver-reserve metrics when selecting patients for proton therapy.

## GENERATIVE AI STATEMENT

During the preparation of this work the author(s) used OpenAI's ChatGPT in order to improve linguistic and readability. After using this tool/service, the author(s) reviewed and edited the content as needed and take(s) full responsibility for the content of the publication.
