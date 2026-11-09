"""
Record how many tests the suite collects, so prose can cite it.

    python scripts/record_test_counts.py

WHY THIS EXISTS. The README claimed 424 unit tests while the suite collected
969, and the only reason anyone noticed was a test comparing the prose against
a fresh collection. The reference section cites test counts too, so the number
is recorded here by actually running the collector and the reference reads it
from the file.

Collection only (`--collect-only -q`), so this is fast and does not need a
built index or any model.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evaluation" / "results" / "test_counts.json"


def collect(marker_expression: str | None) -> int:
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
    if marker_expression is not None:
        command += ["-m", marker_expression]
    result = subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, cwd=str(ROOT), timeout=900
    )
    text = result.stdout + result.stderr
    # pytest prints e.g. "913 tests collected" or "913/1087 tests collected".
    match = re.search(r"(\d+)\s*/\s*\d+\s+tests collected", text) or re.search(
        r"(\d+)\s+tests? collected", text
    )
    if match:
        return int(match.group(1))
    # Fall back to counting the node ids it printed.
    return len([line for line in text.splitlines() if "::" in line])


def main() -> int:
    print("collecting ...", flush=True)
    # The default addopts already exclude `integration`, so the first number
    # is the fast suite.
    fast = collect(None)
    integration = collect("integration")

    payload = {
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "fast": fast,
        "integration": integration,
        "total": fast + integration,
        "note": (
            "Collected with `pytest --collect-only`. `fast` excludes the "
            "`integration` marker, which pytest.ini deselects by default "
            "because those tests need the real index and models."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"fast={fast}  integration={integration}  total={fast + integration}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
