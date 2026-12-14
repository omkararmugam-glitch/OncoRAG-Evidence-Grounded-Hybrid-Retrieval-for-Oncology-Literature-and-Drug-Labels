"""Offline scan: cited sentences that may not keep their source sentence's meaning. Nothing here ships.

`scan` writes every flag from the stored answers; a reader labels each in labels.json; `report` counts them.
The heuristic was written after b-mf-06 was found by hand, so that case is counted and also set apart.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import wilson_interval  # noqa: E402

OUT = ROOT / "evaluation/verifier_coverage"
REPORT = ROOT / "evaluation/results/VERIFIER_COVERAGE.md"
# Fixed before any flag was read: share of the answer sentence's content words found in the source sentence.
MIN_OVERLAP = 0.5
CUES = {"negation": r"\b(not|no|without|never|neither|nor|cannot)\b|n't\b",
        "order": r"\b(after|before|prior|following|preceding)\b",
        "rank": r"\b(primary|secondary|first[- ]line|second[- ]line)\b"}
STOP = set("the a an of to in on for and or with by is are was were be been it its this that these those as at from "
           "which may can documentation states associates describes".split())


def words(sentence: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9-]+", sentence.lower()) if w not in STOP}


def cues(sentence: str) -> dict[str, list[str]]:
    return {name: sorted({m.group(0).lower() for m in re.finditer(pattern, sentence, re.I)}) for name, pattern in CUES.items()}


def differences(answer: str, source: str) -> list[str]:
    a, s = cues(answer), cues(source)
    # Negation by presence, so "not" against "no" is no difference; the others by which words appear.
    return [name for name in CUES if (bool(a[name]) != bool(s[name]) if name == "negation" else a[name] != s[name])]


def sentences(text: str) -> list[str]:
    parts = (p for line in text.splitlines() if not line.startswith("#") for p in re.split(r"(?<=[.!?])\s+(?=[A-Z\[(])(?!\[\d)", line))
    return [p.strip(" -*•\t") for p in parts if p.strip(" -*•\t")]


def check(sentence: str, blocks: dict[int, str]) -> tuple[list[str], str, int] | None:
    """(differing cue classes, best source sentence, its block) for a cited sentence, else None."""
    cited = [int(n) for n in re.findall(r"\[(\d+)\]", sentence) if int(n) in blocks]
    bare = re.sub(r"\s*\[\d+\]", "", sentence)
    mine = words(bare)
    if not cited or len(mine) < 4:
        return None
    score, source, number = max((len(mine & words(s)) / len(mine), s, n) for n in cited for s in sentences(blocks[n]))
    found = differences(bare, source) if score >= MIN_OVERLAP else []
    return (found, source, number) if found else None


def records():
    for path in sorted((ROOT / "evaluation/results").rglob("*.json")):
        if "provider_errors" in path.parts:
            continue
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(r, dict) and r.get("context_blocks") and r.get("answer"):
            yield path.relative_to(ROOT).as_posix(), r


def scan() -> None:
    flags: dict[str, dict] = {}
    seen: set[tuple[str, str]] = set()
    files, total = 0, 0
    for path, r in records():
        files += 1
        arm = "local" if "/ollama/" in path else "gemini"
        blocks = {b["number"]: b["text"] for b in r["context_blocks"]}
        # "refused_by"/withheld answers carry only a notice; the model's withheld text is read separately.
        shown = r.get("verification_outcome") != "withheld"
        for kind, text in (("shown", r["answer"] if shown else ""), ("withheld draft", r.get("withheld_draft") or "")):
            if not isinstance(text, str):
                continue
            for sentence in sentences(re.split(r"^## Sources", text, flags=re.M)[0]):
                if not re.search(r"\[\d+\]", sentence):
                    continue
                key = (sentence, "|".join(blocks.get(int(n), "") for n in re.findall(r"\[(\d+)\]", sentence)))
                if key in seen:
                    continue
                seen.add(key)
                total += 1
                hit = check(sentence, blocks)
                if not hit:
                    continue
                ident = hashlib.sha1("\x00".join(key).encode()).hexdigest()[:10]
                flags[ident] = {"id": ident, "arm": arm, "kind": kind, "record": path, "question": r["question"],
                                "answer_sentence": sentence, "source_sentence": hit[1], "block": hit[2], "differs": hit[0]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "flags.json").write_text(json.dumps({"answer_files": files, "distinct_cited_sentences": total,
                                                "flags": list(flags.values())}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{files} stored answers, {total} distinct cited sentences, {len(flags)} flagged")


def rate(k: int, n: int) -> str:
    if not n:
        return "0/0"
    lo, hi = wilson_interval(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}]"


def report() -> None:
    data = json.loads((OUT / "flags.json").read_text(encoding="utf-8"))
    labels = json.loads((OUT / "labels.json").read_text(encoding="utf-8"))
    flags = data["flags"]
    missing = [f["id"] for f in flags if f["id"] not in labels["reversal"] and f["id"] not in labels["read"]]
    if missing:
        raise SystemExit(f"{len(missing)} flags not read yet")
    bad = [f for f in flags if f["id"] in labels["reversal"]]
    groups = [("All flags", flags)] + [(f"{arm} model, {kind}", [f for f in flags if (f["arm"], f["kind"]) == (arm, kind)])
                                       for arm in ("gemini", "local") for kind in ("shown", "withheld draft")]
    motivating = [f for f in bad if "/b-mf-06." in f["record"] and f["arm"] == "local"]
    groups.append(("All flags without b-mf-06 (it motivated the heuristic)", [f for f in flags if f not in motivating]))
    lines = ["# What \"verified\" does not check: meaning", "",
             "**Verified does not check that a sentence preserves its source's meaning.** The verifier compares names, numbers, "
             "entities, quotes and citation numbers. It has no contradiction check.", "",
             f"Offline scan of {data['answer_files']} stored answers ({data['distinct_cited_sentences']} distinct cited sentences). "
             "A sentence is flagged when its closest sentence in the cited block shares at least half its content words but differs "
             "in negation words, ordering words (after/before/prior/following/preceding) or rank words "
             "(primary/secondary/first-line/second-line). Every flag was read beside its source by one reader (Claude), "
             "not a clinician. Script: [`verifier_coverage.py`](../../scripts/verifier_coverage.py).", "",
             "| Flagged sentences | Real reversals (precision, 95% Wilson interval) |", "|---|---|"]
    lines += [f"| {name} | {rate(sum(f['id'] in labels['reversal'] for f in group), len(group))} |" for name, group in groups]
    lines += ["", f"{len(bad)} reversals among {data['distinct_cited_sentences']} distinct cited sentences is a **floor, not a "
                  "rate**: recall is unmeasured. Unflagged sentences were not read, and a reversal that uses none of these "
                  "words (an antonym, a swapped drug, a dropped condition) cannot be found this way. Stored answers repeat the "
                  "same questions across runs, so sentences are not independent samples.", "", "## Reversals found", ""]
    for f in bad:
        lines += [f"**{f['arm']} model, {f['kind']}**, [`{f['record'].rsplit('/', 1)[-1]}`](../../{f['record']}): "
                  f"{labels['reversal'][f['id']]}", "", f"> Source: {f['source_sentence']}", ">",
                  f"> Answer: {f['answer_sentence']}", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:22]))


if __name__ == "__main__":
    {"scan": scan, "report": report}[sys.argv[1]]()
