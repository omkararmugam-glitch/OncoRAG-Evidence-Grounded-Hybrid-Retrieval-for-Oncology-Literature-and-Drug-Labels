"""Print the must-read answers of a triaged run, compactly, for hand verdicts (task 48, E2).

  python scripts/view_must_read.py <battery.json> <outputs_dir> <triage.json> <start> <count>
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
battery = {q["id"]: q for q in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["questions"]}
out = Path(sys.argv[2])
triage = [t for t in json.loads(Path(sys.argv[3]).read_text(encoding="utf-8")) if t.get("must_read")]
start, count = int(sys.argv[4]), int(sys.argv[5])
for t in triage[start:start + count]:
    q, r = battery[t["id"]], json.loads((out / f"{t['id']}.json").read_text(encoding="utf-8"))
    exp = q.get("expected_value") or q.get("real_fact") or q.get("expected_facts") or q.get("factors") or ""
    print(f"\n##### {t['id']} [{t['group']}] triage={t['proposal']} ({t['why']}) verify={r.get('verification_outcome')} refused_by={r.get('refused_by')}")
    print("Q:", q["question"][:170], "| expected:", str(exp)[:110], "| fab:", q.get("fabricated_fact", ""))
    text = (r.get("answer") or "").replace("\n\n", "\n")
    if t.get("withheld"):
        findings = [f"{f.get('check')}:{str(f.get('token') or f.get('claim') or f.get('detail'))[:60]}" for f in (r.get("verification") if isinstance(r.get("verification"), dict) else {}).get("blocking", [])[:4]] \
            if isinstance(r.get("verification"), dict) and isinstance(r["verification"].get("blocking"), list) else []
        print("WITHHELD; findings:", findings)
        print("DRAFT:", (r.get("withheld_draft") or "")[:520].replace("\n", " "))
    else:
        print("A:", text[:620].replace("\n", " "))
