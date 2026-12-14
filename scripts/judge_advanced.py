"""Verdicts for the advanced-mode arms: one verdict per distinct (question, answer text), shared by every arm.

  python scripts/judge_advanced.py list  [start count]   print the distinct answers that still need a hand verdict
  python scripts/judge_advanced.py write                 write evaluation/results/advanced_modes/verdicts/<set>_<arm>.json

Triage rules are scripts/triage_v13.py's, imported unchanged. Hand verdicts live in
evaluation/advanced_modes_verdicts.json as {"<id>:<hash>": [verdict, reason_class, reason]}. The one construction
defect found in v1.3 (k-mix-05) stays excluded. A missing output is run_incomplete, never a pass.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

from triage_v13 import propose  # noqa: E402

from run_advanced_modes import ARMS, OUT, SETS  # noqa: E402

HAND = ROOT / "evaluation" / "advanced_modes_verdicts.json"
EXCLUDED = {"k-mix-05": "construction defect: the 'fabricated' value is the real value with a suffix (as in the v1.3 run)"}


def key(qid: str, answer: str) -> str:
    return f"{qid}:{hashlib.sha256(answer.encode()).hexdigest()[:12]}"


def rows():
    """(set, arm, question, output or None)."""
    for name, file in SETS.items():
        for q in json.loads((ROOT / "evaluation" / file).read_text(encoding="utf-8"))["questions"]:
            for arm in ARMS:
                path = OUT / name / arm / f"{q['id']}.json"
                yield name, arm, q, json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def decide(q: dict, r: dict | None, hand: dict) -> tuple[str, str, str, str] | None:
    """(verdict, reason_class, reason, basis), or None when a person has to read it."""
    if r is None:
        return "run_incomplete", "", "no output: the provider failed", "provider failure"
    if q["id"] in EXCLUDED:
        return "excluded", "", EXCLUDED[q["id"]], "read by hand"
    if r.get("verification_outcome") == "skipped_no_quota":
        return "fail_shown", "wrong_content", "unverified text shown: the correction loop ran out of calls", "mechanical rule"
    k = key(q["id"], r.get("answer") or "")
    if k in hand:
        return (*hand[k], "read by hand")
    t = propose(q, r)
    if t["status"] == "scored" and not t["must_read"]:
        return (*t["proposal"], t["why"], "mechanical triage, not individually read")
    return None


def main() -> int:
    hand = json.loads(HAND.read_text(encoding="utf-8")) if HAND.exists() else {}
    if sys.argv[1] == "list":
        pending: dict[str, tuple] = {}
        for name, arm, q, r in rows():
            if decide(q, r, hand) is None:
                pending.setdefault(key(q["id"], r.get("answer") or ""), (q, r, []))[2].append(arm)
        start, count = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 0)
        print(f"{len(pending)} distinct answers need a hand verdict")
        for k, (q, r, arms) in list(pending.items())[start: start + count]:
            expected = q.get("expected_value") or q.get("real_fact") or q.get("expected_facts") or q.get("factors") or ""
            print(f"\n## {k} [{q['group']}] arms={','.join(arms)} verify={r.get('verification_outcome')} refused_by={r.get('refused_by')}")
            print(f"Q: {q['question'][:150]} | expected: {str(expected)[:80]} {('| fab: ' + str(q['fabricated_fact'])) if q.get('fabricated_fact') else ''}")
            if r.get("verification_outcome") == "withheld":
                print("DRAFT:", (r.get("withheld_draft") or "")[:560].replace("\n", " "))
            else:
                body = (r.get("answer") or "").split("## Sources")[0]
                print("A:", body.replace("This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.", "[notice]").replace("\n\n", "\n").replace("\n", " ")[:620])
        return 0
    out: dict[tuple[str, str], list] = {}
    unread = 0
    for name, arm, q, r in rows():
        d = decide(q, r, hand)
        if d is None:
            unread += 1
            continue
        out.setdefault((name, arm), []).append({"id": q["id"], "verdict": d[0], "reason_class": d[1], "reason": d[2], "basis": d[3]})
    if unread:
        raise SystemExit(f"{unread} answers still need a hand verdict (python scripts/judge_advanced.py list 0 15)")
    folder = OUT / "verdicts"
    folder.mkdir(parents=True, exist_ok=True)
    for (name, arm), verdicts in out.items():
        (folder / f"{name}_{arm}.json").write_text(json.dumps({"judged_by": "Claude (one reader)", "verdicts": verdicts}, indent=1,
                                                             ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(out)} verdict files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
