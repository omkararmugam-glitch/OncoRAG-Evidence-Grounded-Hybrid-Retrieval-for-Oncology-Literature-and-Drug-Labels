"""The dashboard's Results data is exactly what the committed result files say."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_results_page as build  # noqa: E402


def undated(data: dict) -> dict:
    return {**data, "sources": {path: {**meta, "date": ""} for path, meta in data["sources"].items()}}


def test_results_page_data_is_current():
    committed = json.loads((build.OUT / "results.json").read_text(encoding="utf-8"))
    assert undated(build.build()) == undated(committed), "stale: run python scripts/build_results_page.py"
    for path, meta in committed["sources"].items():
        assert (build.OUT / meta["file"]).read_bytes() == (ROOT / path).read_bytes(), path
