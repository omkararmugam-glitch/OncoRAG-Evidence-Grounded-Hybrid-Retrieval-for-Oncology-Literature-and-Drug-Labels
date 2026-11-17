"""Stage A item 3 (after the rule change): what the new rule does to the 20 sampled and all 66."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.stdout.reconfigure(encoding="utf-8")
from src.config import CONFIG  # noqa: E402
from src.corpus_sources import cancer_keys_in  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402


def main() -> int:
    from service.repositories.corpus import CorpusRepository
    p = RAGPipeline(); p.warm_up()
    corpus = CorpusRepository(chunks=p.retriever.vector_index.chunks, manifest_dir=Path(CONFIG.project_root) / "data" / "manifests", index_dir=CONFIG.index_dir)
    data = json.loads((ROOT / "evaluation/results/depth_review_expansions.json").read_text(encoding="utf-8"))
    rows = {}
    for r in data["records"]:
        for w in r["withheld"]:
            if "cancer, while this section is about" in w["reason"]:
                rows.setdefault(w["chunk_id"], (r, w))
    sample = {x["chunk_id"]: x["n"] for x in json.loads((ROOT / "evaluation/results/stage_a_withheld_sample.json").read_text(encoding="utf-8"))}
    def verdict(cid):
        r, w = rows[cid]
        c = corpus.get_chunk(cid)
        secs = {corpus.get_document(d).cancer_type for d in {x.split('::')[0] for x in []}}
        import re
        # the section's cancer types are those in the old reason text "... about X and Y"
        sec = set(w["reason"].split("section is about ")[1].split(" and "))
        named = corpus.document_cancers(c.document_id) | cancer_keys_in(c.title, c.section, c.text)
        return ("withheld" if named and not (named & sec) else "KEPT"), named, sec
    kept = 0
    print("--- the 20 sampled")
    for cid, n in sorted(sample.items(), key=lambda kv: kv[1]):
        v, named, sec = verdict(cid)
        print(f"#{n:2d} {v:8s} doc names {sorted(named)}  section {sorted(sec)}  {cid[-50:]}")
        kept += v == "KEPT"
    print("sampled now kept:", kept, "of", len(sample))
    allk = sum(verdict(c)[0] == "KEPT" for c in rows)
    print("all distinct:", len(rows), "now kept", allk, "still withheld", len(rows) - allk)
    return 0
main()
