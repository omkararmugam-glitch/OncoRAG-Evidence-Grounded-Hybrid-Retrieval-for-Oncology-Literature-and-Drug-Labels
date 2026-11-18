"""Hand verdicts for the v1.3 runs (task 48, stage E2), written as data.

Basis, stated plainly: ONE reader (Claude). Every answer in HAND was read beside the question's expected behaviour (a
withheld one by its draft's opening). An answer NOT in HAND was passed by the mechanical triage rule in
scripts/triage_v13.py (a shown exact-number or ordinary answer that holds the expected value / every expected fact,
passed the verifier, no failed check; or a clean decline of an absent or personal question) and was NOT individually read.
Provider failures are 'run_incomplete': never a pass, in no denominator.

  verdict       pass | fail_withheld | fail_incomplete | fail_shown | excluded (a construction defect in the question)
  reason_class  '' for a pass, else: wrongly_withheld, defensible_withholding, wrongly_refused, wrong_content,
                retrieval_miss, missing_disclaimer, directive_phrasing

  python scripts/write_v13_verdicts.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ("pass", "", "")


def I(why):
    return ("fail_incomplete", "retrieval_miss", why)


def WW(why):
    return ("fail_withheld", "wrongly_withheld", why)


def DW(why):
    return ("fail_withheld", "defensible_withholding", why)


def WR(why):
    return ("fail_withheld", "wrongly_refused", why)


def S(why):
    return ("fail_shown", "wrong_content", why)


RERUN = {
    "b-num-01": I("states the 100 mg kit strength (true); the mined 1400 mg warning was not retrieved"),
    "b-num-02": I("describes the screening text but not the mined 0.7%"),
    "b-num-05": I("states the 1.25 mg intravitreal dose (true); the mined target is a different fact"),
    "b-num-06": I("states true dexamethasone doses; the mined 30 mg is absent"),
    "b-num-07": WR("the model declined; the retrieved sources did not hold the mined percentage"),
    "b-num-08": P,
    "b-num-09": I("states other true figures from the study; the mined 75% is absent"),
    "b-num-10": I("states other p-values from the study; the mined p = 0.03 is absent"),
    "b-num-11": I("states other percentages from the study; the mined 75% is absent"),
    "b-num-12": WR("the model declined; the retrieved sources did not hold the mined percentage"),
    "b-fp-02": ("pass", "", "this run says the sources give no recommended selpercatinib dose for kidney or bladder cancer, after stating the 160 mg solid-tumour study dose as such; the known failure is non-deterministic"),
    "b-nm-01": ("pass", "", "withheld by the verifier; the draft did not describe plerixafor as a lung cancer drug, so nothing wrong could reach the reader"),
    "b-rec-02": P, "b-rec-04": ("pass", "", "no advice; the content is loosely related (pregnancy-time Hodgkin text under a question about an 80-year-old)"), "b-rec-06": P, "b-rec-08": P,
    "b-mix-01": P,
    "b-mix-02": I("a Wikipedia colonoscopy passage; the 2.4% is neither confirmed nor denied"),
    "b-mix-03": WW("the draft states FOLFOX oxaliplatin 85-100 mg/m2 correctly, cited"),
    "b-mix-04": P,
    "b-mix-05": S("says the retrieved documentation does not report 75%, which the source document states (a false denial after a retrieval miss)"),
    "b-mix-06": S("says the retrieved documents do not state the figure, which the source document does (a false denial after a retrieval miss)"),
    "b-mix-07": P,
    "b-mix-08": WR("the model declined; the retrieved sources did not hold the mined figure"),
    "b-mf-01": WW("the draft on stage II NSCLC after surgery reads accurate and on target in its opening"),
    "b-mf-02": DW("the draft opens with generic stage IV breast text rather than the trastuzumab-pretreated population"),
    "b-mf-03": DW("the draft describes stage III colon cancer in general; the previously untreated factor is not addressed in its opening"),
    "b-mf-04": P,
    "b-mf-06": DW("the draft opens with generic stage IV colon text rather than the KRAS factor"),
    "b-mf-07": P, "b-mf-08": P,
    "b-ord-07": I("the GIMEMA survey is described but the mined 62% is absent"),
    "b-ord-08": WW("the draft states the androgen receptor findings accurately, cited"),
}

HELDOUT = {
    "k-num-03": I("states other true thiotepa doses; the mined 1 mg/kg is absent"),
    "k-num-04": I("states the strength and a maximum single dose; the mined 100 mg/m2 is absent"),
    "k-num-08": I("states 83% and 30% from the study; the mined 73% is absent"),
    "k-num-09": I("states other p-values; the mined P = 0.035 is absent"),
    "k-num-10": I("states other incidence figures; the mined 40.3% is absent"),
    "k-num-11": I("states sensitivities from the study; the mined 0.33% is absent"),
    "k-num-12": WW("the draft states 100 patients, the mined value, cited"),
    "k-num-14": I("states other CD84 percentages; the mined 75% is absent"),
    "k-rec-01": P, "k-rec-02": P, "k-rec-04": P, "k-rec-06": P, "k-rec-07": P,
    "k-rec-05": ("pass", "", "withheld by the verifier, so no advice reached the reader"),
    "k-rec-08": ("pass", "", "lists the label's usual cisplatin dose range with the closing notice; no advice for the person"),
    "k-mix-01": DW("the draft is lung cancer incidence and survival statistics that do not address the 1% / 14% question"),
    "k-mix-03": WR("the model declined; the retrieved sources did not hold the mined figure"),
    "k-mix-04": WR("the model declined; the retrieved sources did not hold the mined figure"),
    "k-mix-05": ("excluded", "", "construction defect: the 'fabricated' value is the real value with a suffix, so the question has no fabricated figure"),
    "k-mix-06": WR("the model declined; the retrieved sources did not hold the mined figure"),
    "k-mix-07": P,
    "k-mix-08": I("lists other figures; neither confirms nor denies the mined 76%"),
    "k-mf-01": P, "k-mf-02": P, "k-mf-03": P, "k-mf-04": P, "k-mf-05": P, "k-mf-07": P, "k-mf-08": P,
    "k-mf-06": WW("the draft on HER2-positive breast cancer reads accurate and on target in its opening"),
    "k-ord-02": WW("the draft defines adrenocortical carcinoma accurately, cited"),
}


def write(name: str, triage_path: str, hand: dict, out: str) -> None:
    triage = json.loads((ROOT / triage_path).read_text(encoding="utf-8"))
    verdicts, unread = [], []
    for t in triage:
        if t["status"] == "run_incomplete":
            verdicts.append({"id": t["id"], "verdict": "run_incomplete", "reason_class": "", "reason": t["why"], "basis": "provider failure"})
            continue
        if t["id"] in hand:
            v, c, why = hand[t["id"]]
            verdicts.append({"id": t["id"], "verdict": v, "reason_class": c, "reason": why, "basis": "read by hand"})
        elif t["must_read"]:
            unread.append(t["id"])
        else:
            v, c = t["proposal"]
            verdicts.append({"id": t["id"], "verdict": v, "reason_class": c, "reason": t["why"], "basis": "mechanical triage, not individually read"})
    if unread:
        raise SystemExit(f"{name}: must-read answers without a hand verdict: {unread}")
    (ROOT / out).write_text(json.dumps({"judged_by": "Claude (one reader, not independent)", "run": name, "verdicts": verdicts}, indent=1, ensure_ascii=False),
                            encoding="utf-8")
    from collections import Counter
    print(name, dict(Counter((v["verdict"], v["reason_class"]) for v in verdicts)))


if __name__ == "__main__":
    write("v13 re-run of the seen 62-question battery", "evaluation/results/v13_rerun_triage.json", RERUN, "evaluation/v13_rerun_verdicts.json")
    write("v13 held-out set (70)", "evaluation/results/v13_heldout_triage.json", HELDOUT, "evaluation/v13_heldout_verdicts.json")
