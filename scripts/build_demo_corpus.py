"""Copy the demo corpus (demo/corpus.txt) out of data/documents. Standard library only.

  python scripts/build_demo_corpus.py --source data/documents --out demo_data/documents
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "demo" / "corpus.txt"


def listed() -> list[str]:
    lines = [line.strip() for line in LIST.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy the demo corpus")
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "documents")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for name in listed():
        target = args.out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.source / name, target)
    print(f"{len(listed())} documents copied to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
