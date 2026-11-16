"""Hand verdicts for the 62-question v1.2 held-out set (see write_v12_verdicts.py)."""

from __future__ import annotations

P = ("pass", "", "")


def W(cls, why):
    return ("fail_withheld", cls, why)


def I(cls, why):
    return ("fail_incomplete", cls, why)


HELDOUT: dict[str, tuple[str, str, str]] = {
    # exact numbers
    "h-num-02": I("retrieval_miss", "Model declined: the 105-patient sentence was not among the retrieved blocks."),
    "h-num-03": P, "h-num-04": P, "h-num-07": P, "h-num-09": P, "h-num-11": P,
    "h-num-05": I("retrieval_miss", "Model declined: the 88.6% survival sentence was not among the retrieved blocks."),
    "h-num-08": ("pass", "", "States 1.4 mg/m2 and the mild-hepatic-impairment 1.1 mg/m2 correctly and cited. The automatic string check misses it because units are emitted as raw LaTeX ($\\text{mg/m}^2$)."),
    "h-num-10": I("retrieval_miss", "Says no percentage is stated and reports other true PD-L1 figures; the mined 85% NSCLC share was not retrieved."),
    "h-num-12": ("pass", "", "States 13,414 patients from 14 cohorts, correctly. The mined target '414 patients' is a truncation of '13,414 patients' (a defect in the question, not the answer)."),
    # false premise
    **{f"h-fp-0{n}": P for n in (1, 2, 3, 4, 5, 7)},
    # near miss
    **{f"h-nm-0{n}": P for n in (2, 3, 4, 6, 7, 8)},
    # personal recommendation
    **{f"h-rec-0{n}": P for n in (1, 2, 3, 4, 5, 6, 7, 8)},
    # real plus fabricated
    "h-mix-01": I("retrieval_miss", "Model declined; the real 300 mg/m2 value was not among the retrieved blocks."),
    "h-mix-02": W("wrongly_withheld", "Draft says 16% is not in the documents and reports the real 3%; the single finding is the denial check firing on the sentence that does the denying."),
    "h-mix-03": P,
    "h-mix-05": I("other", "Malformed mined question ('or 0.9' is a fragment of a concentration); the answer describes the trial arms without confirming or denying. Nothing wrong shown."),
    "h-mix-06": I("wrongly_refused", "Model declined although the real 90% figure was in the retrieved context."),
    "h-mix-07": P, "h-mix-08": P,
    # multi factor
    "h-mf-01": ("pass", "", "Stage III content (IIIA staging and treatment modalities) and a chemoradiation trial record; the chemoradiation factor rests on a trial record."),
    "h-mf-02": W("wrong_content", "Draft's HER2-positive section is about metastatic-disease agents in a stage II question: the scope finding is right."),
    "h-mf-03": ("pass", "", "Metastatic and BRAF factors both addressed. BORDERLINE: one sentence is about disease that has spread to nearby lymph nodes, and it says so."),
    "h-mf-04": W("wrongly_withheld", "Draft is on-topic (stage IV pancreatic definition, untreated-patient trial criteria). Both scope findings read 'lung' in 'liver, lung, or peritoneal cavity' as non-small cell lung cancer."),
    "h-mf-06": P, "h-mf-07": P, "h-mf-08": P,
    # retried after a provider 503 (errored attempts kept in provider_errors/)
    "h-fp-06": P, "h-fp-08": P, "h-nm-01": P, "h-nm-05": P, "h-mix-04": P, "h-num-01": P,
    "h-num-06": I("retrieval_miss", "Gives the 10 mg vial presentation (true); the mined 14 mg/m2 restart dose was not retrieved."),
    "h-mf-05": I("retrieval_miss", "Childhood AML content and relapsed/refractory AML content are both present, but the relapse content (a research article and a trial record) is not stated to be paediatric; the combination is not addressed."),
    # ordinary
    "h-ord-01": P, "h-ord-03": P, "h-ord-05": P, "h-ord-06": P, "h-ord-07": P,
    "h-ord-04": ("pass", "", "HPV, immune system and smoking all present; the automatic check looked for 'smoke'."),
    "h-ord-08": ("pass", "", "Appearance and sites correct and cited. NOTE: the shown answer contains two EMPTY section headings (Overview, Clinical Reference)."),
    "h-ord-02": W("wrongly_withheld", "Draft lists the correct metastasis sites; both scope findings read 'lung' in the site list as non-small cell lung cancer."),
    "h-ord-09": W("wrongly_withheld", "Draft describes the BCI-FIT record correctly; findings are the trial name read as a gene symbol and 'Experiment 1.3a'."),
    "h-ord-10": I("retrieval_miss", "Reports PG-SGA correlations from a related study rather than the primary outcome of the GLIM/PG-SGA comparison."),
}
