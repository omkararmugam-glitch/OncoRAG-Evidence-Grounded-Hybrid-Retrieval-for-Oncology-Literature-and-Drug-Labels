"""Rewrite the README's limitations block (between the final-run:limitations markers) from src/limitations_data.py.

  python scripts/build_limitations.py          # write
  python scripts/build_limitations.py --check  # fail if README.md is out of date
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.limitations_data import block  # noqa: E402

README = ROOT / "README.md"
HEAD = ("**Read this first (v1.3).** Twelve limitations decide how far to trust the system. Every rate below is read from a results file; "
        "a figure measured on an earlier build or corpus size says so beside the number. Detail: "
        "[`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md); next steps: [`docs/V1_1_BACKLOG.md`](docs/V1_1_BACKLOG.md); "
        "a 10-minute walk-through: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).\n\n")


def build() -> str:
    text = README.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    begin, end = "<!-- final-run:limitations:begin -->", "<!-- final-run:limitations:end -->"
    new = f"{begin}\n{HEAD}{block()}\n{end}"
    text = re.sub(re.escape(begin) + r".*?" + re.escape(end), lambda _m: new, text, flags=re.DOTALL)
    return text.replace("\n", nl)


if __name__ == "__main__":
    new = build()
    if "--check" in sys.argv:
        sys.exit(0 if new == README.read_text(encoding="utf-8") else 1)
    README.write_text(new, encoding="utf-8", newline="")
    print("wrote README limitations block")
