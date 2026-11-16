"""
Part 2: detector validation by hand labelling.

  python scripts/lint_label_sheet.py sample     writes the items to be labelled
  python scripts/lint_label_sheet.py score      reads verdicts, writes lint_labels.md

FLAGGED: for each class, up to 40 hits, drawn round-robin across the class's
kinds (so a rare kind is not drowned by a common one), random within a kind.
UNFLAGGED: 40 chunks from the same sources that NO chunk-level detector flagged,
shown in full, so a defect the detectors missed can be seen.

A verdict is TP (the flagged text really is an instance of the defect class),
FP, or UNSURE, plus `basis`: "full" if the whole document or chunk was read,
"snippet" if the label was judged from the cleaned/raw windows only. The sheet
marks every snippet-judged item, as asked.

Verdict file: evaluation/results/lint_verdicts.json
  {"flagged": {"<class>": {"<idx>": ["TP"|"FP"|"UNSURE", "full"|"snippet", "note"]}},
   "unflagged": {"<idx>": ["clean" | "<class>:<what was missed>", "full", "note"]}}
"""

from __future__ import annotations

import gzip
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_lint import Corpus  # noqa: E402
from src.corpus_raw import locate_raw, strip_markup  # noqa: E402

ROOT = Path(CONFIG.project_root)
RESULTS = ROOT / "evaluation" / "results"
HITS = ROOT / "data" / "cache" / "corpus_lint_hits_before.json.gz"
SAMPLE = RESULTS / "lint_label_sample.json"
VERDICTS = RESULTS / "lint_verdicts.json"
N = 40
CHUNK_CLASSES = ("boilerplate", "encoding", "unit_spacing", "dashes", "word_damage", "structure", "truncation")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


def raw_window(corpus_docs: dict, doc_id: str, match: str, cache: dict) -> str:
    doc = corpus_docs.get(doc_id)
    if doc is None or doc.row is None:
        return "(raw not located)"
    if doc_id not in cache:
        raw, how = locate_raw(doc.source, doc.row)
        cache[doc_id] = strip_markup(raw) if raw else None
    raw = cache[doc_id]
    if raw is None:
        return "(raw not located)"
    toks = re.findall(r"[^\W_]+", match)[:3]
    if not toks:
        return "(no anchor)"
    m = re.search(r"[\W_]*".join(re.escape(t) for t in toks), raw, re.I)
    if not m:
        return "(match text not found in raw)"
    return re.sub(r"\s+", " ", raw[max(0, m.start() - 50): m.end() + 90])


def sample() -> None:
    rng = random.Random(11)
    hits = json.load(gzip.open(HITS, "rt", encoding="utf-8"))
    corpus = Corpus.load()
    docs = {d.doc_id: d for d in corpus.docs}
    cache: dict = {}
    out: dict = {"flagged": {}, "unflagged": []}
    for cls, rows in hits.items():
        by_kind: dict[str, list] = defaultdict(list)
        for h in rows:
            by_kind[h["kind"]].append(h)
        for pool in by_kind.values():
            rng.shuffle(pool)
        picked, kinds, i = [], list(by_kind), 0
        while len(picked) < N and kinds:
            k = kinds[i % len(kinds)]
            picked.append(by_kind[k].pop())
            if not by_kind[k]:
                kinds.remove(k)
                i -= 1
            i += 1
        items = []
        for n, h in enumerate(picked):
            match = h.get("extra", {}).get("match") or h["example"].strip("…")
            items.append({"idx": n, "kind": h["kind"], "doc_id": h["doc_id"], "chunk_id": h.get("chunk_id", ""),
                          "source": h["source"], "cleaned": h["example"][:260],
                          "raw": raw_window(docs, h["doc_id"], match, cache)[:260]})
        out["flagged"][cls] = {"population": len(rows), "items": items}
    flagged_chunks = set()
    for cls in CHUNK_CLASSES:
        flagged_chunks |= {h["chunk_id"] for h in hits.get(cls, []) if h.get("chunk_id")}
    flagged_docs = set()
    for cls in ("boilerplate", "encoding", "unit_spacing", "word_damage", "structure"):
        flagged_docs |= {h["doc_id"] for h in hits.get(cls, []) if not h.get("chunk_id")}
    pool = [c for c in corpus.chunks if c["chunk_id"] not in flagged_chunks and c["document_id"] not in flagged_docs]
    by_source: dict[str, list] = defaultdict(list)
    for c in pool:
        by_source[corpus.source_of.get(c["document_id"], "unknown")].append(c)
    sources = [s for s in by_source if s != "unknown"]
    chosen = []
    for k in range(N):
        s = sources[k % len(sources)]
        chosen.append(rng.choice(by_source[s]))
    out["unflagged"] = [{"idx": n, "chunk_id": c["chunk_id"], "source": corpus.source_of.get(c["document_id"]),
                         "text": c["text"]} for n, c in enumerate(chosen)]
    SAMPLE.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print({c: (v["population"], len(v["items"])) for c, v in out["flagged"].items()}, "unflagged", len(chosen))


def score() -> None:
    sample_data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    verdicts = json.loads(VERDICTS.read_text(encoding="utf-8"))
    L = ["# Detector validation: hand labels", "",
         "Labelled by the author of this change, not by an independent reviewer. **TP** = the flagged text is a real "
         "instance of the defect class (whether or not it can be fixed losslessly); **FP** = it is not. "
         "`snippet` marks an item judged from the cleaned and raw windows only; `full` means the whole chunk or "
         "document was read.", "",
         "## Precision of each detector", "",
         "| Class | Hits in corpus | Labelled | TP | FP | Unsure | Precision | 95% Wilson | Judged from snippet only |",
         "|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    summary = {}
    for cls, block in sample_data["flagged"].items():
        v = verdicts.get("flagged", {}).get(cls, {})
        tp = sum(1 for x in v.values() if x[0] == "TP")
        fp = sum(1 for x in v.values() if x[0] == "FP")
        un = sum(1 for x in v.values() if x[0] == "UNSURE")
        snip = sum(1 for x in v.values() if x[1] == "snippet")
        n = tp + fp
        lo, hi = wilson(tp, n)
        summary[cls] = {"tp": tp, "fp": fp, "unsure": un, "n": n, "precision": (tp / n if n else None), "lo": lo, "hi": hi,
                        "population": block["population"]}
        prec = f"{100 * tp / n:.1f}%" if n else "n/a"
        L.append(f"| {cls} | {block['population']:,} | {len(v)} | {tp} | {fp} | {un} | {prec} | "
                 f"[{100 * lo:.1f}%, {100 * hi:.1f}%] | {snip} |")
    # per kind
    L += ["", "## Precision by kind (the unit a fix is aimed at)", "",
          "| Class | Kind | Labelled | TP | FP | Precision | 95% Wilson |", "|---|---|---:|---:|---:|---:|---|"]
    per_kind = {}
    for cls, block in sample_data["flagged"].items():
        v = verdicts.get("flagged", {}).get(cls, {})
        agg: dict[str, Counter] = defaultdict(Counter)
        for item in block["items"]:
            ver = v.get(str(item["idx"]))
            if ver and ver[0] in ("TP", "FP"):
                agg[item["kind"]][ver[0]] += 1
        for kind, c in sorted(agg.items()):
            n = c["TP"] + c["FP"]
            lo, hi = wilson(c["TP"], n)
            per_kind[f"{cls}/{kind}"] = {"tp": c["TP"], "fp": c["FP"], "n": n, "lo": lo, "hi": hi}
            L.append(f"| {cls} | {kind} | {n} | {c['TP']} | {c['FP']} | {100 * c['TP'] / n:.0f}% | "
                     f"[{100 * lo:.0f}%, {100 * hi:.0f}%] |")
    # unflagged
    un = verdicts.get("unflagged", {})
    missed = [(k, x) for k, x in un.items() if x[0] not in ("clean",)]
    n_un = len(un)
    lo, hi = wilson(len(missed), n_un)
    L += ["", "## Miss rate: unflagged chunks read in full", "",
          f"{n_un} chunks that no chunk-level detector flagged, drawn evenly across the sources, each read in full "
          f"for any defect of any class. **Missed: {len(missed)} of {n_un}** ({100 * len(missed) / max(1, n_un):.1f}%, "
          f"95% Wilson [{100 * lo:.1f}%, {100 * hi:.1f}%]). The interval is wide: at the defect rates found here a "
          "sample of 40 cannot show that a rare class is absent.", ""]
    for k, x in missed:
        L.append(f"- unflagged #{k} (`{sample_data['unflagged'][int(k)]['chunk_id']}`): {x[0]}. {x[2]}")
    # items
    for cls, block in sample_data["flagged"].items():
        v = verdicts.get("flagged", {}).get(cls, {})
        L += ["", f"## Labels: {cls}", "", "| # | Kind | Document | Cleaned | Raw | Verdict | Basis | Note |",
              "|---:|---|---|---|---|---|---|---|"]
        for item in block["items"]:
            ver = v.get(str(item["idx"]), ["", "", ""])
            esc = lambda s: s.replace("|", "\\|").replace("\n", " ")  # noqa: E731
            L.append(f"| {item['idx']} | {item['kind']} | `{item['doc_id'][-48:]}` | {esc(item['cleaned'][:150])} | "
                     f"{esc(item['raw'][:150])} | {ver[0]} | {ver[1]} | {esc(ver[2])} |")
    L += ["", "## Labels: unflagged chunks", "", "| # | Chunk | Verdict | Note |", "|---:|---|---|---|"]
    for item in sample_data["unflagged"]:
        ver = un.get(str(item["idx"]), ["", "", ""])
        L.append(f"| {item['idx']} | `{item['chunk_id'][-52:]}` | {ver[0]} | {ver[2].replace('|', '/')} |")
    (RESULTS / "lint_labels.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (RESULTS / "lint_precision.json").write_text(json.dumps({"per_class": summary, "per_kind": per_kind,
                                                            "unflagged_missed": len(missed), "unflagged_n": n_un}, indent=1),
                                                 encoding="utf-8")
    print(json.dumps({k: (v["tp"], v["n"]) for k, v in summary.items()}))


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1]]()
