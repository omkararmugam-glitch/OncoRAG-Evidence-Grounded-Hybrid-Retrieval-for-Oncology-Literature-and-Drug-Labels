"""Stage A item 5: compare stored DailyMed titles with the DailyMed listing titles (the source)."""
from __future__ import annotations
import glob, gzip, json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.stdout.reconfigure(encoding="utf-8")
from src.dailymed_cleaner import _pretty_title  # noqa: E402


def main() -> int:
    source = {}
    for f in glob.glob(str(ROOT / "data/cache/dailymed/*/list__*")):
        try:
            for row in json.loads(gzip.open(f).read().decode("utf-8")).get("data", []):
                source[row["setid"]] = row["title"]
        except Exception:
            continue
    manifest = json.loads((ROOT / "data/manifests/clinical_reference__dailymed.json").read_text(encoding="utf-8"))
    docs = {d["document_id"]: d for d in manifest.get("documents", manifest.get("items", [])) if isinstance(d, dict)} if isinstance(manifest, dict) else {}
    if not docs:
        docs = {d["document_id"]: d for k, v in manifest.items() if isinstance(v, list) for d in v if isinstance(d, dict) and "document_id" in d}
    chunks = json.loads((ROOT / "data/indexes/chunk_metadata.json").read_text(encoding="utf-8"))["chunks"]
    stored = {}
    for c in chunks:
        stored.setdefault(c["document_id"], c["title"])
    kinds = Counter(); rows = []
    for did, d in docs.items():
        sid = d.get("set_id"); src = source.get(sid); st = stored.get(did)
        if not (src and st):
            kinds["no_source_title_in_cache"] += 1; continue
        kinds["compared"] += 1
        norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
        if st == norm(src): kinds["identical"] += 1; continue
        body = re.sub(r"\s*\[[^\]]*\]\s*$", "", norm(src))        # the source title without its [LABELER] suffix
        flags = []
        if st.lower() == body.lower():
            flags.append("case_changed_and_labeler_dropped")
        elif body.lower().startswith(st.lower().rstrip(" ,;")):
            flags.append("cut_short_and_labeler_dropped")
        else:
            flags.append("other_difference")
        if st.count("(") != st.count(")"): flags.append("unclosed_bracket_in_stored")
        if len(body) > 160: flags.append("source_over_160_chars")
        for f in flags: kinds[f] += 1
        rows.append((did, src, st, flags))
    print(dict(kinds)); print("dailymed docs in manifest:", len(docs), " source titles loaded:", len(source))
    L = ["# Stage A item 5: stored titles against the DailyMed source titles", "",
         f"{kinds['compared']} FDA labels compared with the title in DailyMed's own listing (`spls.json`, cached under `data/cache/dailymed`).", "",
         "| Result | Documents |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in kinds.items()]
    L += ["", "`_pretty_title` in `src/dailymed_cleaner.py` rewrites the listing title: it title-cases an all-capitals title, drops the `[LABELER]` suffix, keeps only the first two comma parts and cuts at 160 characters. So `OGIVRI (TRASTUZUMAB-DKST) KIT` is stored as `Ogivri (Trastuzumab-Dkst) Kit`, which is not the source's title.", "", "## 25 examples", "", "| Source (DailyMed) | Stored | Differences |", "|---|---|---|"]
    for did, src, st, fl in rows[:25]:
        L.append(f"| {src} | {st} | {', '.join(fl)} |")
    (ROOT / "evaluation/results/title_vs_source.md").write_text("\n".join(L), encoding="utf-8")
    for did, src, st, fl in rows[:6]: print(src, "=>", st, fl)
    return 0
raise SystemExit(main())
