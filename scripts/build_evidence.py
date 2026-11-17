"""Write web/src/reference/evidence.json: the resolved diff.* figures the web app displays.

  python scripts/build_evidence.py

The toggle's help text never contains a typed number; it reads this file, which is resolved from the
results files by src/evidence_data.py. Re-run after any of those results changes.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evidence_data import web_facts  # noqa: E402

out = ROOT / "web" / "src" / "reference" / "evidence.json"
out.write_text(json.dumps(web_facts(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out)
