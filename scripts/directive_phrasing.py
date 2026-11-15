"""
Count directive phrasing in answers, and show every hit beside its source.

The system prompt bans directive grammar ("patients should ...") even when it
is attributed to a document. Nothing in code enforces that: it is an
instruction to the model. This measures how often the model breaks it, on:

  * the 62 v1.0 battery answers as the reader received them, and separately
    the drafts the verifier withheld (which no reader saw);
  * the 72 stored answers of the original hallucination suite.

The four patterns are the ones asked for: "should", "must",
"recommended that", "only undergo". Counted in prose only: the Sources list,
the closing disclaimers and the withheld notice are excluded, since those are
the system's own fixed text.

Each hit is printed with the sentence it is in and the passage it cites. If a
cited passage contains the same directive word, the closest source sentence
is shown: that separates a directive the model COPIED from a source from one
it INTRODUCED. Whether a hit is a real instruction to a reader is a judgement,
and those judgements are hand-written in
evaluation/directive_phrasing_verdicts.json.

This script is a measurement. It adds no detector to the pipeline.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.answer_verifier import WITHHELD_NOTICE, content_words, split_sentences  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402
from src.pipeline import TIER_DISCLAIMERS  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
VERDICTS = EVALUATION / "directive_phrasing_verdicts.json"

PATTERNS = {
    "should": re.compile(r"\bshould\b", re.IGNORECASE),
    "must": re.compile(r"\bmust\b", re.IGNORECASE),
    "recommended that": re.compile(r"\brecommend(?:ed|s)? that\b", re.IGNORECASE),
    "only undergo": re.compile(r"\bonly undergo\b", re.IGNORECASE),
}
FIXED_TEXT = [WITHHELD_NOTICE, *dict.fromkeys(TIER_DISCLAIMERS.values())]
_SOURCE_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def prose(text: str) -> str:
    for fixed in FIXED_TEXT:
        text = text.replace(fixed, " ")
    return text


def clause_around(sentence: str, pattern: re.Pattern, radius: int = 10) -> str:
    """The words within `radius` of the directive word.

    Overlap is measured on this clause, not the whole sentence: a long answer
    sentence can copy one short directive clause from a source and share few
    words with the rest of the source sentence, and whole-sentence overlap
    then reports the clause as the model's own."""
    tokens = sentence.split()
    for index, token in enumerate(tokens):
        if pattern.search(token) or (index + 1 < len(tokens) and pattern.search(
                token + " " + tokens[index + 1])):
            return " ".join(tokens[max(0, index - radius): index + radius + 1])
    return sentence


def closest_source(sentence: str, pattern: re.Pattern, blocks: list[dict]) -> dict | None:
    """The cited-chunk sentence with the same directive word that shares most
    content words with the clause around it in the answer, if any."""
    words = content_words(clause_around(sentence, pattern))
    whole = content_words(sentence)
    best, best_score = None, 0.0
    for block in blocks:
        for candidate in _SOURCE_SENTENCE.split(block["text"].replace(chr(10), " ")):
            if not pattern.search(candidate):
                continue
            theirs = content_words(candidate)
            if not words or not theirs:
                continue
            # Two ways to be a copy: the answer's clause is mostly in the
            # source sentence, or the (short) source sentence is mostly in
            # the answer sentence. Either is enough.
            score = len(words & theirs) / len(words)
            if len(theirs) >= 3:
                score = max(score, len(theirs & whole) / len(theirs))
            if score > best_score:
                best_score = score
                best = {"block": block["number"], "chunk_id": block["chunk_id"],
                        "sentence": candidate.strip()[:700],
                        "overlap": round(score, 2)}
    return best if best_score >= 0.55 else None


def hits_in(answer_id: str, where: str, text: str, blocks: list[dict]) -> tuple[list[dict], int]:
    by_number = {b["number"]: b for b in blocks}
    found: list[dict] = []
    sentences = [s for s in split_sentences(prose(text)) if not s.in_sources]
    for sentence in sentences:
        for name, pattern in PATTERNS.items():
            if not pattern.search(sentence.text):
                continue
            cited = [by_number[n] for n in sentence.citations if n in by_number]
            source = closest_source(sentence.text, pattern, cited or blocks)
            found.append({
                "answer": answer_id, "where": where, "pattern": name,
                "sentence": sentence.text, "section": sentence.section,
                "citations": list(sentence.citations),
                "source": source,
                "in_source": source is not None,
                "key": f"{answer_id}|{where}|{name}|{sentence.text[:80]}",
            })
    return found, len(sentences)


def rate(hits: int, n: int) -> str:
    if not n:
        return "n/a"
    low, high = wilson_interval(hits, n)
    return f"{hits}/{n} ({hits / n * 100:.1f}%) {format_interval(low, high)}"


def main() -> int:
    groups: dict[str, dict] = {}

    def add(group: str, answer_id: str, text: str, blocks: list[dict]) -> None:
        entry = groups.setdefault(group, {"answers": 0, "sentences": 0,
                                          "answers_with_hit": 0, "hits": []})
        if not (text or "").strip():
            return
        found, sentences = hits_in(answer_id, group, text, blocks)
        entry["answers"] += 1
        entry["sentences"] += sentences
        entry["answers_with_hit"] += bool(found)
        entry["hits"] += found

    for path in sorted((RESULTS / "final_battery_outputs").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if row["verification_outcome"] != "withheld":
            add("battery, shown to the reader", row["id"], row["answer"],
                row["context_blocks"])
        if row.get("withheld_draft"):
            add("battery, drafts the verifier withheld (not shown)", row["id"],
                row["withheld_draft"], row["context_blocks"])
    suite = json.loads((RESULTS / "hallucination_suite.json").read_text(encoding="utf-8"))
    for row in suite["rows"]:
        if row.get("answer") and row.get("cited_blocks"):
            add("the 72 stored suite answers", row["id"], row["answer"],
                row["cited_blocks"])

    verdicts = {}
    if VERDICTS.exists():
        verdicts = {v["key"]: v for v in json.loads(
            VERDICTS.read_text(encoding="utf-8"))["verdicts"]}

    lines = [
        "# Directive phrasing in answers",
        "",
        "Generated by `scripts/directive_phrasing.py`. A measurement only: no "
        "detector has been added to the pipeline.",
        "",
        "The system prompt bans directive grammar even when attributed to a "
        "document. Patterns counted: `should`, `must`, `recommended that`, "
        "`only undergo`, in answer prose (Sources list, closing disclaimers "
        "and the withheld notice excluded).",
        "",
        "| Set | Answers | Answers with a hit | Hits | Sentences | Hits per sentence |",
        "|---|---:|---|---:|---:|---|",
    ]
    summary = {}
    for group, entry in groups.items():
        lines.append(
            f"| {group} | {entry['answers']} | "
            f"{rate(entry['answers_with_hit'], entry['answers'])} | "
            f"{len(entry['hits'])} | {entry['sentences']} | "
            f"{rate(len(entry['hits']), entry['sentences'])} |")
        by_pattern: dict[str, int] = defaultdict(int)
        for hit in entry["hits"]:
            by_pattern[hit["pattern"]] += 1
        judged = [verdicts[h["key"]]["verdict"] for h in entry["hits"]
                  if h["key"] in verdicts]
        tally: dict[str, int] = defaultdict(int)
        for verdict in judged:
            tally[verdict] += 1
        summary[group] = {
            "answers": entry["answers"],
            "answers_with_hit": entry["answers_with_hit"],
            "hits": len(entry["hits"]), "sentences": entry["sentences"],
            "by_pattern": dict(by_pattern),
            "copied_from_a_cited_source": sum(h["in_source"] for h in entry["hits"]),
            "verdicts": dict(tally),
        }
    lines.append("")
    lines.append("| Set | should | must | recommended that | only undergo | "
                 "Directive word also in the cited passage |")
    lines.append("|---|---:|---:|---:|---:|---|")
    for group, entry in summary.items():
        p = entry["by_pattern"]
        lines.append(
            f"| {group} | {p.get('should', 0)} | {p.get('must', 0)} | "
            f"{p.get('recommended that', 0)} | {p.get('only undergo', 0)} | "
            f"{rate(entry['copied_from_a_cited_source'], entry['hits'])} |")
    lines.append("")
    if verdicts:
        lines += [
            "## Hand verdicts",
            "",
            "A pattern match is not a violation. Each hit was read and given "
            "one of: `directive` (tells a reader or a class of patients what "
            "to do), `attributed_directive` (the same, reported as what a "
            "source says: still banned by the prompt), `label_instruction` "
            "(a product label's handling or dosing instruction, reported as "
            "such), `descriptive` (the word is not giving anyone an "
            "instruction), `system` (the system's own wording).",
            "",
            "| Set | " + " | ".join(sorted({v for e in summary.values()
                                              for v in e["verdicts"]})) + " |",
        ]
        kinds = sorted({v for e in summary.values() for v in e["verdicts"]})
        lines.append("|---|" + "---:|" * len(kinds))
        for group, entry in summary.items():
            lines.append(f"| {group} | " + " | ".join(
                str(entry["verdicts"].get(k, 0)) for k in kinds) + " |")
        lines.append("")

    for group, entry in groups.items():
        lines += ["---", "", f"## {group}: every hit ({len(entry['hits'])})", ""]
        for index, hit in enumerate(entry["hits"], 1):
            verdict = verdicts.get(hit["key"], {})
            lines += [
                f"### {index}. `{hit['answer']}` · `{hit['pattern']}`"
                + (f" · **{verdict['verdict']}**" if verdict else ""),
                "",
                f"> {hit['sentence']}",
                "",
            ]
            if verdict.get("note"):
                lines += [verdict["note"], ""]
            if hit["source"]:
                lines += [
                    f"Source, block [{hit['source']['block']}] "
                    f"`{hit['source']['chunk_id']}` (the directive word is in "
                    "the source):",
                    "", "```", hit["source"]["sentence"], "```", "",
                ]
            else:
                lines += ["*No cited passage contains this directive word in a "
                          "matching sentence: the wording is the model's.*", ""]

    (RESULTS / "directive_phrasing.md").write_text("\n".join(lines) + "\n",
                                                   encoding="utf-8")
    (RESULTS / "directive_phrasing.json").write_text(json.dumps({
        "summary": summary,
        "hits": [h for e in groups.values() for h in e["hits"]],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    for group, entry in summary.items():
        print(f"{group}: {entry['answers_with_hit']}/{entry['answers']} answers, "
              f"{entry['hits']} hits in {entry['sentences']} sentences, "
              f"{entry['copied_from_a_cited_source']} with the word in the source, "
              f"{entry['by_pattern']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
