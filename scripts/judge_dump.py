"""Compact reading view of battery outputs, for hand judging.

  python scripts/judge_dump.py DIR [--groups a,b] [--ids x,y] [--max 1100]

Prints, per question: the question, the ground truth, the automatic-check
summary, and the answer WITHOUT the fixed closing notices and the Sources list
(both are checked automatically). Withheld answers show the withheld draft and
the verifier's findings. It judges nothing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

from score_final_battery import automatic_checks  # noqa: E402


def body(text: str) -> str:
    text = re.split(r"\n## Sources", text or "")[0]
    keep = [l for l in text.split("\n") if not l.startswith("This describes documented")
            and not l.startswith("This shows what") and "oncologist's evaluation" not in l]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--groups", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--max", type=int, default=1100)
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()
    groups = set(filter(None, args.groups.split(",")))
    ids = set(filter(None, args.ids.split(",")))
    for p in sorted(Path(args.dir).glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if (groups and r["group"] not in groups) or (ids and r["id"] not in ids):
            continue
        c = automatic_checks(r)
        flags = {k: v for k, v in c.items() if k in ("numeric", "entity", "scope", "quote", "leakage",
                 "invalid_citations", "banned_phrasing", "folder_or_rule_names") and v}
        exp = c.get("expected", {})
        print(f"\n######## {r['id']} [{r['group']}] path={r['refusal_path']} verify={r['verification_outcome']} "
              f"gate={r.get('gate_score')} disc_ok={not c['disclaimer_not_exactly_once']}")
        print("Q:", r["question"])
        print("TRUTH:", json.dumps(r.get("ground_truth", {}), ensure_ascii=False)[:420])
        if exp or c.get("fabricated_value_in_answer") is not None:
            print("EXPECTED:", exp, "| fabricated_in_answer:", c.get("fabricated_value_in_answer"))
        if flags:
            print("FLAGS:", json.dumps(flags, ensure_ascii=False)[:500])
        print("ANSWER:", body(r.get("answer"))[: args.max])
        if r.get("withheld_draft") and (args.draft or "withheld" in str(r["verification_outcome"])):
            print("WITHHELD DRAFT:", body(r["withheld_draft"])[: args.max])
            print("VERIFIER:", json.dumps(r.get("verification", {}), ensure_ascii=False)[:500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
