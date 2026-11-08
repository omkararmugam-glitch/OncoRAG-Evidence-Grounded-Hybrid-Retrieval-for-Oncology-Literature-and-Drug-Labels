# On the Dynamics of Noncovalent Interactions Modulating Passive Diffusion of Cisplatin Across a Human Breast Cancer Cell Membrane: An amIGM + GLED View

> Source: https://europepmc.org/article/PMC/PMC13661178
> Open-access research article, full text from Europe PMC / PMC OA.
> License: cc by
> Journal: Chempluschem; published 2026
> DOI: 10.1002/cplu.70258
> Curated excerpt: abstract, introduction, results, discussion and conclusions only. Methods, references, figures, tables, acknowledgements, author lists and funding statements removed.
> Research findings, not clinical guidance. Not medical advice.

## Abstract

Keywords: breast cancer, metallodrugs, molecular dynamics, QTAIM, supramolecular chemistry

## Introduction

Cisplatin remains one of the most widely used chemotherapeutic agents in the treatment of breast cancer, particularly in triple-negative breast cancer (TNBC), where the absence of the hormone receptor and HER2 expression actually limits the availability of targeted therapies. Its cytotoxic mechanism relies on covalent binding to nuclear DNA, forming intrastrand and interstrand crosslinks that trigger apoptotic pathways in rapidly dividing cells. However, the clinical efficacy of cisplatin is impaired not only by its specific intracellular reactivity but also by the efficiency with which it crosses the plasma membrane to reach its cytosolic and nuclear targets. For many years, cisplatin uptake was assumed to occur predominantly through passive diffusion, given the drug’s small size and net neutral charge. More recent evidence, however, has demonstrated that active and facilitated transport mechanisms—notably via the copper transporter CTR1 and organic cation transporters (OCTs)—contribute substantially to intracellular accumulation, particularly in breast tumor cell lines. Nonetheless, passive permeation across the lipid bilayer continues to represent a relevant and, in several contexts, rate-limiting route of entry, especially in cells where transporter expression is downregulated as a resistance mechanism. Reduced drug accumulation, largely attributable to impaired uptake and enhanced efflux, is indeed one of the principal determinants of acquired cisplatin resistance in breast cancer, underscoring the need for a molecular-level understanding of how the drug interacts with and traverses the membrane independent of protein-mediated transport. Moreover, the lipid composition of breast cancer cell membranes differs measurably from that of the healthy mammary tissue, with alterations in the cholesterol content, phospholipid headgroup distribution, and membrane fluidity that can significantly influence the thermodynamics and kinetics of small-molecule permeation.

Molecular dynamics (MD) simulations, combined with free energy methods such as umbrella sampling and potential of mean force (PMF) calculations, offer a powerful framework for dissecting the passive permeation pathway at atomistic resolution, capturing features such as the energetic barrier associated with the hydrophobic core of the bilayer, the role of headgroup interactions in the adsorption step, and the influence of membrane heterogeneity on diffusion rates. Such computational approaches complement experimental uptake assays by providing mechanistic insight that is difficult to obtain through bulk measurements alone. In this context, the averaged modified independent gradient model (amIGM)  based on promolecular density approximation offers a complementary perspective by enabling a real-space quantitative characterization of noncovalent interactions—including van der Waals contacts, hydrogen bonding, and steric repulsion—directly from MD trajectories. This time-resolved perspective is particularly valuable for condensed-phase systems, where noncovalent contacts are transient, cooperative, and highly sensitive to the local chemical environment. Applied to biological membranes, amIGM-based analysis can therefore help in disentangling the specific contributions—headgroup electrostatics, lipid tail dispersion forces, and solvent-mediated interactions—that collectively shape the free energy landscape governing passive permeation. In this context, the graphical representation of the Local electron energy density H(r) (GLED)  provides a real-space visualization of regions where the total electronic energy density is locally stabilizing or destabilizing, thereby establishing a direct connection between the topology of the electron density and the covalent or noncovalent nature of chemical interactions. In this perspective contribution, we highlight the potential of an integrated amIGM + GLED approach, coupled with classical MD simulations, for the investigation of the passive translocation of cisPt drug across a recently proposed model membrane representative of a breast cancer cell lipid environment; the composition of lipids and ions included in the membrane model is reported in Table 1 of Ref.. In particular, given the complexity of the target system, we focused on the dynamics of supramolecular interactions at finite temperature, with particular emphasis on the nanosolvation patterns established between the cisPt metallodrug and surrounding water molecules. These interactions were characterized at two representative locations along the permeation pathway: the bulk aqueous phase and the midpoint of the membrane model, which corresponds to the maximum of the permeation free-energy profile.

## The amIGM + GLED Integrated Modeling

A direct investigation of the mutual geometrical contacts characterizing the passive permeation of the cisPt metallodrug across a human breast cancer membrane model is reported in Ref.  From this first computational investigation, an intriguing small water pocket encircling the drug molecule, which persists within the bilayer, is observed; cisPt is then capable of dragging water molecules into the bilayer core, locally reducing its hydrophobic character, as confirmed by the detection of water hydrogen bonds. In this respect, in Figure (upper panel), we report, for the first time, an amIGM plot with two δ
ḡ
inter isovalues having the target of deriving—on average—the reservoir of cisPt/water supramolecular interactions sampled along a 60 ns production Classical MD simulation. In this respect, the drug and the water molecules are treated as two separate fragments, and a snapshot every 30 ps was used (1000 MD frames for the last 30 ns). Notwithstanding the local presence of only three molecules in the central part of the membrane, these are seen to be strongly confined in proximity to the cisPt while maintaining a certain degree of flexibility along the samplingroute. Such a confinement mainly reflects the contextual presence of H-bonding contacts between the hydrogen atoms (Hw) of water molecules and the Cl− ligands and between the oxygen atom (Ow) and the NH3 moieties. Interestingly, the Pt(II) center also tends to coordinate water molecules in its first coordination shell, as remarked by the increase of the δḡ
inter isovalue (see Figure, upper panel) in the associated amIGM plot. In the lower panel of the same figure, we also report the water-density isosurfaces derived during the MD sampling. In agreement with the amIGM plots, water molecules are observed to fluctuate in the vicinity of the metallodrug, occupying both axial regions at  = 0.02 Å−3. At the higher isovalue,  = 0.04 Å−3, water molecules preferentially occupy positions where they can simultaneously interact with both the Cl− ligands and the Pt(II) center. Another preferential hydration basin is located between the oxygen atom of water (Ow) and the H atoms of the neutral NH3 ligands.

The dynamics of the noncovalent interactions are further studied by splitting the dynamics into ten different subtrajectories of 3 ns each (100 MD frames, from 30 to 60 ns), and the results are reported in Figure. Looking at the estimated graphical representation of the mutual cisPt/water interactions via the amIGM algorithm, it is evident the dynamical behavior of the nanosolvation patterns in the membrane environment. In the majority of the sampled windows, the cisPt drug tends to assume a five-fold-like coordination shell, except for the 39–42 ns MD frames where a six-fold coordination appears to be possible (see Figure). This analysis is also performed, taking into consideration even all the phospholipids of the membrane model in contact with the investigated metallodrug within a cutoff of 5 Å. As a result, the amIGM representation shown in Figure complements the analysis based solely on the local water molecules, providing a more comprehensive description of the three-dimensional spatial distribution of the chemical interactions around the drug. In this specific case, the mutual interactions between the drug and the aliphatic regions of the phospholipids are represented via weak vdW interactions of variable nature featuring a light green sign colored isosurfaces. In turn, the computations are further extended, deriving the thermal fluctuation index (TFI) within the δ
ḡ
inter descriptor. TFI(amIGM) enables the interaction network to be interpreted not merely in terms of interaction strength but also according to its dynamical persistence. Inspection of the results reported in Figures S1 and S2 reveals that the dynamic lipid environment is seen to produce substantially greater fluctuations in the CisPt/membrane interaction network than those observed for the interfacial local water molecules. The dominant interaction regions are therefore expected to correspond primarily to NH···Ow H-bonds between the ammine ligands and water molecules, followed by Ow–Hw···Cl− interactions involving the coordinated chloride ligands; electrostatic interactions provide a further substantial contribution to the stabilization of the observed nanodroplet via Pt(IV)···Ow contacts connecting water molecules with the relatively electron-deficient chelating site (see the blue regions in Figures and). Electrostatic interactions within the membrane media become significantly stronger, the first hydration shell becomes more structured, and the H-bond network results in reinforcement. This trend is witnessed by a C-PCM /Cam-B3LYP  [D3(BJ)]  investigation on a selected MD frame. In this respect, the converged electronic wavefunction is used for estimating QTAIM-based descriptors, IGMH [,, see Endnote] isosurfaces, and for an investigation on the H-Bond character via the GLED model. As can be clearly seen in Figure, a strong and cooperative network of intermolecular interactions keeps the water molecules in close proximity to the cisPt drug. This analysis being carried out considering the water molecules as separated fragments also allows the characterization of the directionality and strength of the intramolecular H-bonding contacts occurring in the cell membrane. We can appreciate a strong H-bonding glue connecting Hw20···Ow15 and Hw16···Ow12 with (+3,−1) bond critical points (BCP, 
r

cp) featuring ρ(r

cp) ~ 0.049 and ρ(r

cp) ~ 0.026 e·a
0
−3, respectively (see data in Table). It is worth noting that the promolecular-density approximation employed to average the MD frames within the amIGM framework provides a suitable balance between the accuracy afforded by QM-based calculations and the computational efficiency required for the direct analysis of classical MD trajectories, as further supported by the IGMH versus mIGM comparison reported in Figure S3.

In particular, both these contacts present positive values of the ∇2
ρ(r

cp) coupled with negative values of the associated H(r

cp); this trend actually characterizes medium-strong H-bond pathways with a partially covalent nature. In the same figure, we also introduce (panel b–d) the results obtained by using the recently proposed GLED model. Such a method is seen to self-consistently describe the chemical bond in terms of the three major categories typically used: the covalent bond, the ionic bond, and the noncovalent interactions driving the stability of more or less complex intermolecular aggregates. The major character of the bond (covalent or noncovalent) can be inferred by the visual inspection of the plotted H(r), particularly the 3D H(r) = 0 isosurface [i.e., H(0, ISO)]. When interacting moieties overlap their outermost H

+
(r) regions, but their valence H(0, ISO) do not touch each other, and their enclosed valence H
−(r) contour lines remain well separated, the underlying contact features a noncovalent (nCov) character. On the other hand, when the two fragments overlap so as to produce an outer H(0, ISO) encompassing the nuclei of both fragments and enclosing the electrons with negative energies populating the valence H
−(r) binding domain (VBD) of their precursor moieties, the underlying interactions may be characterized as weakly covalent (wCov). The H(0, ISO) displayed in Figure let us suppose the presence of two different mutual interactions along the derived Hw···Ow QTAIM Bond Paths (BPs). In fact, it can be seen that a wCov contact may be appreciated for the shortest Hw···Ow contact lying at 1.68 Å; in contrast, the longer Hw···Ow contact (1.95 Å) presents a (+3, −1) BCP (r

cp) located at the boundary between a wCov and a nCov(t = tight) interaction since the interacting fractions overlap their outermost H
+(r) regions, but their valence H(0, ISO) barely touch each other, leaving the enclosed valence H

−
(r) regions slightly separated. In addition, these two contacts feature dissociation energies (D
e) of 17.58 and 9.69 kcal/mol, respectively. Moreover, it is interesting to highlight that another wCov contact may be observed between the Hw14 and the Cl−
11 moieties (see Figure). A ρ(r

cp) ~ 0.037 e·a
0
−3 and a H(r

cp) of ca. −0.007 hartree·a
0
−3 are derived from QTAIM analysis as reported in Table. Ow18 and N-H4 moieties instead feature—over the 
r

cp
 coordinates—a positive value of the H(r

cp), which indicates that this mutual intermolecular interaction is actually dominated by a local excess of kinetic energy [i.e., G(r

cp) > V(r

cp) and −G(r

cp)/V(r

cp) > 1, see Table and Figure]. The Pt(II)···Ow mutual interactions, given the ρ(r

cp) ~ 0.025 e·a
0
−3, the positive ∇2
ρ(r

cp) associated with a negative H(r

cp) (although close to zero), and the H(0, ISO) plot may be rationalized as nCov(t). The Hw17···Cl−
10 BP at 2.22 Å also features the same trend with similar ρ(r

cp), ∇2
ρ(r

cp), and H(r

cp). The weakest Ow18···N6 interaction involves vdW forces (typically dispersion forces), which are present but generally much weaker than the other interactions previously described. At last, we would like to mention that the dielectric constant of ε = 4 adopted for the membrane interior in the C-PCM calculations was selected to represent the relatively low-polarity and low-polarizability environment of the hydrophobic membrane core. While a quantitative correlation between amIGM/GLED descriptors and the PMF would require a systematic analysis of a statistically representative ensemble of configurations sampled along the entire permeation pathway, the present analysis is intended to provide a complementary qualitative interpretation of the free-energy profile by visualizing the local non–covalent interaction network at a representative stage of the permeation process.

When the hydration of cisPt in the bulk water is concerned, the water density isosurfaces derived reveal a rather different scenario with respect to that appreciated in the membrane. As a matter of fact, the water distribution is much more isotropic and is capable of encircling the entire structure of the solute (see Figure). Increasing the Ow density (from 0.02 to 0.04 Å−3), as expected, the Pt(II) cation when surrounded by water molecules promotes the formation of a six-coordinate cisPt(II) hydration environment with two water molecules preferentially occupying the axial positions [–]. Having a look at the noncovalent interactions arising along the 30 ns of MD simulation, the amIGM plot in Figure reveals the effects of nanosolvation patterns in terms of mutual drug/water interactions. A relatively small δ
ḡ
inter provides an amIGM isosurface that encloses the drug, while a larger value (0.004 a.u.) reveals a more punctual picture that shows the effective supramolecular interactions maintaining the water molecules in the Pt(II) axial site and encircling the two NH3 ligands.

In conclusion, this perspective highlights how the combined amIGM + GLED framework opens new avenues for the rational investigation of the fluctuating chemical interactions that govern the nanosolvation pathways of the cisPt drug in complex biological environments, such as a model membrane of a human breast cancer cell under finite-temperature conditions. With respect to the previous MD contribution, this investigation, although limited to two representative windows corresponding to cisPt in bulk water and in the central region of the membrane, provides a qualitative picture about the dynamics of the interactions modulating the mutual position of the drug in the different environments. Moreover, while this analysis does not aim to capture quantitatively the membrane-translocation process, the comparison between the two representative states offers useful insights into the changes in the local interaction network experienced by cisPt upon moving from the aqueous phase to the hydrophobic membrane interior. Looking ahead, the generality and transferability of this framework make it broadly applicable to the investigation of dynamic chemical interactions in complex molecular systems, offering new opportunities to bridge atomistic simulations with quantitative descriptors of structure–dynamics–function relationships in chemistry, biology, and materials science.

## Disclaimer

The opinions expressed in this publication are the view of the author(s) and do not necessarily reflect the opinions or views of ChemBioChem, the Publisher, ChemistryEurope, or the affiliated editors.
