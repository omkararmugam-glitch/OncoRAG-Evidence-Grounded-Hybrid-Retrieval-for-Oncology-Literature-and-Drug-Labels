"""
Scan stored answers for the three closing-line defects:

  duplicate        a required line (or a fragment of one) present more than once
  fragment         a TRUNCATED copy of a required line: text that is a proper
                   prefix of the line and runs to the end of its paragraph.
                   The model hit the token limit mid-line; the exact-match
                   enforcement then saw the line "missing" and appended a full
                   copy, leaving the fragment beside it.
  disclaimer-only  a `##` section whose body is nothing but required lines

`analyze` is also what the offline replay of the normalization uses, so the
before and after counts come from one definition.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
MIN_FRAGMENT = 24          # characters of a line that make a prefix meaningful


def required_lines() -> list[str]:
    from src.pipeline import TIER_DISCLAIMERS
    return list(dict.fromkeys(TIER_DISCLAIMERS.values()))


def paragraphs(text: str) -> list[tuple[int, int, str]]:
    """(start, end, text) of each blank-line-delimited paragraph, and of each
    line within it, so a fragment on its own line is found as well."""
    out = []
    for match in re.finditer(r"[^\n]+", text):
        out.append((match.start(), match.end(), match.group(0)))
    return out


def analyze(text: str, lines: list[str]) -> dict:
    duplicates, fragments = [], []
    for line in lines:
        full = text.count(line)
        if full > 1:
            duplicates.append({"line": line[:40], "copies": full})
        for start, end, para in paragraphs(text):
            stripped = para.strip()
            if (len(stripped) >= MIN_FRAGMENT and len(stripped) < len(line)
                    and line.startswith(stripped)):
                fragments.append({"line": line[:40], "fragment": stripped})
    only = []
    parts = re.split(r"(?m)^(##\s.*)$", text)
    # parts = [preamble, heading, body, heading, body, ...]
    for index in range(1, len(parts) - 1, 2):
        heading, body = parts[index].strip(), parts[index + 1]
        remainder = body
        for line in lines:
            remainder = remainder.replace(line, " ")
        if body.strip() and not remainder.strip() and "Sources" not in heading:
            only.append(heading)
    return {"duplicates": duplicates, "fragments": fragments,
            "disclaimer_only_sections": only}


def stored_answers() -> dict[str, list[tuple[str, str]]]:
    sets: dict[str, list[tuple[str, str]]] = {}

    def add(name, ident, text):
        if text and text.strip():
            sets.setdefault(name, []).append((ident, text))

    for path in sorted((RESULTS / "final_battery_outputs").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        add("battery (62), as shown", row["id"], row["answer"])
    for path in sorted((RESULTS / "final_battery_outputs" / "consistency").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        add("battery consistency runs (25), as shown", path.stem, row["answer"])
    for name, label in (("hallucination_suite.json", "original suite (72)"),
                        ("heldout_suite.json", "held-out suite (161)")):
        data = json.loads((RESULTS / name).read_text(encoding="utf-8"))
        for row in data["rows"]:
            add(label, row["id"], row.get("answer"))
    safety = json.loads((RESULTS / "scale_safety_review.json").read_text(encoding="utf-8"))
    for index, row in enumerate(safety["rows"]):
        add("safety review (40)", f"safety-{index:02d}", row.get("answer"))
    return sets


def main() -> int:
    lines = required_lines()
    report = {}
    for name, answers in stored_answers().items():
        hits = {"duplicate": [], "fragment": [], "disclaimer_only": []}
        for ident, text in answers:
            found = analyze(text, lines)
            if found["duplicates"]:
                hits["duplicate"].append(ident)
            if found["fragments"]:
                hits["fragment"].append(ident)
            if found["disclaimer_only_sections"]:
                hits["disclaimer_only"].append(ident)
        affected = sorted({i for v in hits.values() for i in v})
        report[name] = {"answers": len(answers), "affected": len(affected),
                        **{k: len(v) for k, v in hits.items()}, "ids": hits}
        print(f"{name:42s} n={len(answers):3d} affected={len(affected):3d}  "
              f"duplicate={len(hits['duplicate']):3d} fragment={len(hits['fragment']):3d} "
              f"disclaimer-only={len(hits['disclaimer_only']):3d}")
    out = RESULTS / "disclaimer_scan_before.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0




# --------------------------------------------------------------------------
# Offline replay of the normalization
# --------------------------------------------------------------------------
def tiers_of(name: str, ident: str) -> list[str] | None:
    """The tiers whose closing lines the answer owed, from what was stored."""
    from src.pipeline import TIER_DISCLAIMERS  # noqa: F401  (import check)
    if name.startswith("battery"):
        path = (RESULTS / "final_battery_outputs" /
                ("consistency" if "consistency" in name else "") / f"{ident}.json")
        row = json.loads(path.read_text(encoding="utf-8"))
        return [t for t, line in __import__("src.pipeline", fromlist=["x"]).TIER_DISCLAIMERS.items()
                if line in row["disclaimers"]["required_for_context_tiers"]]
    if name.startswith(("original", "held-out")):
        file = "hallucination_suite.json" if name.startswith("original") else "heldout_suite.json"
        rows = {r["id"]: r for r in json.loads((RESULTS / file).read_text(encoding="utf-8"))["rows"]}
        return sorted({b["chunk_id"].split("/", 1)[0] for b in rows[ident]["cited_blocks"]})
    safety = json.loads((RESULTS / "scale_safety_review.json").read_text(encoding="utf-8"))["rows"]
    return list(safety[int(ident.split("-")[1])].get("sections_included") or [])


def replay() -> int:
    from src.closing_lines import normalize
    from src.pipeline import TIER_DISCLAIMERS, RAGPipeline

    lines = required_lines()
    report = {}
    for name, answers in stored_answers().items():
        before = {"affected": 0, "duplicate": 0, "fragment": 0, "disclaimer_only": 0,
                  "not_exactly_once": 0}
        after = dict(before)
        changed, examples = [], []
        for ident, text in answers:
            tiers = tiers_of(name, ident)
            required = list(dict.fromkeys(TIER_DISCLAIMERS[t] for t in tiers
                                          if t in TIER_DISCLAIMERS))
            cleaned, notes = normalize(text, lines)
            # The pipeline runs the enforcement on the model's text. A stored
            # answer already went through it once, so replaying it on text the
            # normalization did not change would apply it twice (and to gate
            # refusals, which never get it). Only where normalization removed
            # something can a required line be missing, so only there.
            if cleaned != text:
                final, _added = RAGPipeline._ensure_disclaimers(cleaned, tiers or [])
            else:
                final = text
            if final != text:
                changed.append(ident)
                examples.append({"id": ident, "notes": notes})
            for bucket, body in ((before, text), (after, final)):
                found = analyze(body, lines)
                flags = (bool(found["duplicates"]), bool(found["fragments"]),
                         bool(found["disclaimer_only_sections"]))
                bucket["duplicate"] += flags[0]
                bucket["fragment"] += flags[1]
                bucket["disclaimer_only"] += flags[2]
                bucket["affected"] += any(flags)
                # Gate refusals are written by code and never carry closing
                # lines, so "owed but absent" is expected of them and is not a
                # defect. Model refusals and all other answers do carry them.
                if "The retrieval stage ran normally" not in body:
                    bucket["not_exactly_once"] += any(body.count(l) != 1 for l in required)
        report[name] = {"answers": len(answers), "before": before, "after": after,
                        "changed": changed, "examples": examples}
        print(f"{name:42s} n={len(answers):3d} changed={len(changed)}  "
              f"affected {before['affected']}->{after['affected']}  "
              f"dup {before['duplicate']}->{after['duplicate']}  "
              f"frag {before['fragment']}->{after['fragment']}  "
              f"only {before['disclaimer_only']}->{after['disclaimer_only']}  "
              f"not-exactly-once {before['not_exactly_once']}->{after['not_exactly_once']}")
    (RESULTS / "disclaimer_scan_replay.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(replay() if "--replay" in sys.argv else main())
