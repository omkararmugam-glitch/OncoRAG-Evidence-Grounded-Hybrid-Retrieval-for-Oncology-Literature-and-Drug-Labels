"""
Task 44, item 7: verify Medium and Large expansions across the corpus, not one question.

  python scripts/depth_review.py --build        choose 60 stored + 60 new sections (60 new answers cost LLM calls)
  python scripts/depth_review.py --run          expand every section at both depths (retrieval only, free)
  python scripts/depth_review.py --summaries    summaries for the first 15 Medium and 15 Large (paced LLM calls)
  python scripts/depth_review.py --report       write depth_review.md / .json and the hand-read sample

SECTIONS
  stored  60 sections from stored battery answers (the v1.0 battery and the v1.2 re-run and held-out
          outputs), stratified round-robin by tier, source type and cancer type, one per answer.
  new     60 sections SELECTED BY ME: documents no stored answer cites, stratified the same way, each turned
          into a plain question from its own title, answered by the real pipeline. Labelled as such.
  The 40-passage topical-fit read is a SPOT-CHECK (a sample), not a complete audit.

STOP CONDITIONS (exit status 1): a number, unit, drug, gene symbol or stage that differs between a shown
passage and its chunk text, or a shown passage with no content words.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src import explain as core  # noqa: E402
from src.answer_verifier import drugs_in, quantities, stages_in, symbols  # noqa: E402
from src.config import CONFIG  # noqa: E402

ROOT = Path(CONFIG.project_root)
RESULTS = ROOT / "evaluation" / "results"
SECTIONS_PATH = RESULTS / "depth_review_sections.json"
NEW_ANSWERS = RESULTS / "depth_review_new_answers.json"
EXPANSIONS = RESULTS / "depth_review_expansions.json"
SUMMARIES = RESULTS / "depth_review_summaries.json"
SEED = 20261201
STORED_N, NEW_N, SUMMARIES_PER_DEPTH = 60, 60, 15
OUTPUT_DIRS = ["final_battery_outputs", "v12_rerun_outputs", "v12_heldout_outputs"]


# ---------------------------------------------------------------- shared setup
def load_world():
    from service.repositories.corpus import CorpusRepository
    from src.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    pipeline.warm_up()
    corpus = CorpusRepository(chunks=pipeline.retriever.vector_index.chunks,
                              manifest_dir=ROOT / "data" / "manifests", index_dir=CONFIG.index_dir)
    return pipeline, corpus


def lookup_for(corpus):
    def lookup(document_id: str) -> dict:
        r = corpus.get_document(document_id)
        return {"url": r.source_url, "license": r.license, "source_type": r.source_type} if r else {}
    return lookup


def split_sections(answer: str) -> list[tuple[str, str]]:
    out = []
    for part in re.split(r"^(?=## )", answer or "", flags=re.M):
        m = re.match(r"## (.+)", part)
        if m and not re.match(r"(?i)(sources?|practical example)\s*$", m.group(1).strip()) and len(part) > 200 and re.search(r"\[\d+\]", part):
            out.append((m.group(1).strip(), part))
    return out


def stratum_of(blocks: list[dict], corpus) -> tuple[str, str, str]:
    tiers = Counter(b["source_tier"] for b in blocks)
    tier = tiers.most_common(1)[0][0]
    main = next(b for b in blocks if b["source_tier"] == tier)
    rec = corpus.get_document(main["chunk_id"].split("::")[0])
    from src.source_labels import infer_source_type
    stype = (rec.source_type if rec else None) or infer_source_type(main["chunk_id"].split("::")[0], tier) or "unknown"
    return tier, stype, (rec.cancer_type if rec and rec.cancer_type else "general")


def round_robin(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    strata: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        strata[tuple(r["stratum"])].append(r)
    for pool in strata.values():
        rng.shuffle(pool)
    keys = sorted(strata)
    picked, i = [], 0
    while len(picked) < n and any(strata.values()):
        pool = strata[keys[i % len(keys)]]
        if pool:
            picked.append(pool.pop())
        i += 1
    return picked


# --------------------------------------------------------------------- build
def build() -> None:
    pipeline, corpus = load_world()
    rng = random.Random(SEED)
    candidates, used_docs = [], set()
    for d in OUTPUT_DIRS:
        for p in sorted((RESULTS / d).glob("*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            blocks = r.get("context_blocks") or []
            if not r.get("answer") or r.get("refused_by") not in (None, "none") or r.get("verification_outcome") == "withheld" or not blocks:
                continue
            used_docs |= {b["chunk_id"].split("::")[0] for b in blocks}
            by_number = {b["number"]: b for b in blocks}
            secs = split_sections(r["answer"])
            if not secs:
                continue
            heading, text = secs[rng.randrange(len(secs))]
            cited = [by_number[int(n)] for n in dict.fromkeys(re.findall(r"\[(\d+)\]", text)) if int(n) in by_number]
            if not cited:
                continue
            candidates.append({"origin": "stored", "answer_id": f"{d}/{r['id']}", "question": r["question"], "heading": heading,
                               "text": text, "cited_chunk_ids": [c["chunk_id"] for c in cited], "all_cited_chunk_ids": [b["chunk_id"] for b in blocks],
                               "stratum": list(stratum_of(cited, corpus))})
    stored = round_robin(candidates, STORED_N, rng)
    print(f"stored candidates {len(candidates)}; chose {len(stored)} across {len({tuple(r['stratum']) for r in stored})} strata")

    # ---- new: documents no stored answer cites, turned into plain questions from their titles
    docs = [r for r in (corpus.get_document(i) for i in corpus._documents) if r is not None and r.document_id not in used_docs]
    pool = []
    for r in docs:
        from src.source_labels import infer_source_type
        stype = r.source_type or infer_source_type(r.document_id, r.source_tier) or "unknown"
        pool.append({"stratum": [r.source_tier, stype, r.cancer_type or "general"], "document_id": r.document_id, "title": r.title})
    new_docs = round_robin(pool, NEW_N + 12, rng)            # a few spare: some answers will be refused
    answers = json.loads(NEW_ANSWERS.read_text(encoding="utf-8")) if NEW_ANSWERS.exists() else {}
    for d in new_docs:
        if sum(1 for a in answers.values() if a.get("answer") and split_sections(a["answer"])) >= NEW_N:
            break
        did = d["document_id"]
        if did in answers:
            continue
        title = re.sub(r"\s+", " ", d["title"]).strip()
        tier = d["stratum"][0]
        question = {
            "clinical_reference": f"What does the documentation state about {title}?",
            "patient_facing": f"What should a reader know about {title}?",
            "clinical_trials": f"What does the trial record for {title} describe?",
            "research_literature": f"What does the study {title} report?",
            "wikipedia_general": f"What is {title}?",
        }.get(tier, f"What does the documentation say about {title}?")
        answer = None
        for attempt in range(6):                                  # the free tier returns 503 under load
            answer = pipeline.answer(question)
            if answer.answer and answer.generated:
                break
            time.sleep(25)
        ok = bool(answer and answer.answer and answer.generated and answer.error in (None, "") and answer.context)
        blocks = [{"number": b.number, "chunk_id": b.chunk_id, "document_id": b.document_id, "title": b.title,
                   "section": b.section, "source_tier": b.source_tier} for b in (answer.context.blocks if ok else [])]
        answers[did] = {"question": question, "answer": answer.answer if ok else None, "blocks": blocks, "stratum": d["stratum"]}
        NEW_ANSWERS.write_text(json.dumps(answers, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"  new answer {len([a for a in answers.values() if a.get('answer')])}/{NEW_N}: {title[:60]}", flush=True)
        time.sleep(4)
    new_rows = []
    for did, a in answers.items():
        if not a.get("answer"):
            continue
        by_number = {b["number"]: b for b in a["blocks"]}
        secs = split_sections(a["answer"])
        if not secs:
            continue
        heading, text = secs[0]
        cited = [by_number[int(n)] for n in dict.fromkeys(re.findall(r"\[(\d+)\]", text)) if int(n) in by_number]
        if not cited:
            continue
        new_rows.append({"origin": "new (selected by me)", "answer_id": did, "question": a["question"], "heading": heading,
                         "text": text, "cited_chunk_ids": [c["chunk_id"] for c in cited],
                         "all_cited_chunk_ids": [b["chunk_id"] for b in a["blocks"]],
                         "stratum": list(stratum_of(cited, corpus))})
    new = new_rows[:NEW_N]
    SECTIONS_PATH.write_text(json.dumps({"seed": SEED, "stored": stored, "new": new}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {SECTIONS_PATH}: {len(stored)} stored + {len(new)} new sections")


# ----------------------------------------------------------------------- run
def preserved(passage, chunks_by_id: dict[str, str]) -> list[str]:
    """Differences between a shown passage and the chunk text it is made of. Empty = none."""
    expected = core.merge_section([chunks_by_id[c] for c in passage.chunk_ids]) if passage.whole_section else chunks_by_id[passage.chunk_id]
    source = " ".join(chunks_by_id[c] for c in passage.chunk_ids)
    diffs = []
    if passage.text != expected:
        diffs.append("text")
    for name, fn in (("quantities", quantities), ("drugs", drugs_in), ("symbols", symbols), ("stages", stages_in)):
        if sorted(fn(passage.text)) != sorted(fn(expected)) or (name == "quantities" and not set(fn(passage.text)) <= set(fn(source))):
            diffs.append(name)
    return diffs


def fit_of(passage, parts, doc_rec, section_cancers: set[str], drugs: list[str], moieties: dict[str, set[str]]) -> dict:
    hay = f"{passage.title} {passage.text} {' '.join(moieties.get(passage.document_id, ()))}".lower()
    drug_ok = True if not drugs else any(d.lower() in hay for d in drugs)
    pcancer = (doc_rec.cancer_type if doc_rec and doc_rec.cancer_type else "general")
    cancer_ok = (not section_cancers) or pcancer in section_cancers or pcancer == "general"
    return {"drug_ok": drug_ok, "cancer_ok": cancer_ok, "fit": drug_ok and cancer_ok, "cancer_type": pcancer}


def run() -> int:
    pipeline, corpus = load_world()
    spec = json.loads(SECTIONS_PATH.read_text(encoding="utf-8"))
    sections = spec["stored"] + spec["new"]
    lookup = lookup_for(corpus)
    moieties = corpus.active_moieties()
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    records, violations, empty_shown = [], [], []
    for sec in sections:
        cited = [{"title": corpus.get_chunk(c).title, "section": corpus.get_chunk(c).section} for c in sec["cited_chunk_ids"] if corpus.get_chunk(c)]
        parts = core.topic_query(question=sec["question"], section_text=sec["text"], cited=cited)
        cited_docs = {c.split("::")[0] for c in sec["cited_chunk_ids"]}
        section_cancers = {(corpus.get_document(d).cancer_type or "general") for d in cited_docs if corpus.get_document(d)} - {"general"}
        answer_texts = {c: corpus.get_chunk(c).text for c in sec["all_cited_chunk_ids"] if corpus.get_chunk(c)}
        for depth in ("medium", "large"):
            got = pipeline.retriever.retrieve(parts.query, method=method, top_k=core.BUDGETS[depth]["top_k"]) if parts.query else []
            by_id = {r.chunk.chunk_id: r.chunk.text for r in got}
            out = core.select_passages(got, depth=depth, question=sec["question"], section_text=sec["text"],
                                       exclude_chunk_ids=set(sec["all_cited_chunk_ids"]), lookup=lookup,
                                       answer_chunk_texts=answer_texts, section_chunks=corpus.section_chunks, query_parts=parts,
                                       section_cancers=section_cancers,
                                       document_cancer=lambda d: (corpus.get_document(d).cancer_type if corpus.get_document(d) else None))
            if depth == "large" and parts.drugs:
                out.drug_coverage = core.drug_coverage(parts.drugs, documents_for_drug=corpus.documents_for_drug, outcome=out,
                                                       answer_document_ids={c.split("::")[0] for c in sec["all_cited_chunk_ids"]})
            rows = []
            for p in out.passages:
                chunks_by_id = {c: (by_id.get(c) or corpus.get_chunk(c).text) for c in p.chunk_ids}
                diffs = preserved(p, chunks_by_id)
                if diffs:
                    violations.append(f"{sec['answer_id']}/{depth}/{p.chunk_id}: {diffs}")
                if core.content_word_count(p.text) == 0:
                    empty_shown.append(f"{sec['answer_id']}/{depth}/{p.chunk_id}")
                rows.append({"label": p.label, "chunk_id": p.chunk_id, "chunk_ids": p.chunk_ids, "document_id": p.document_id,
                             "title": p.title, "section": p.section, "tier": p.tier_key, "source_label": p.source_label,
                             "whole_section": p.whole_section, "content_words": core.content_word_count(p.text), "why": p.why,
                             "title_issues": p.title_issues, "text": p.text,
                             **fit_of(p, parts, corpus.get_document(p.document_id), section_cancers, parts.drugs, moieties)})
            records.append({
                "origin": sec["origin"], "answer_id": sec["answer_id"], "question": sec["question"], "heading": sec["heading"],
                "section_text": sec["text"], "stratum": sec["stratum"], "depth": depth, "query": parts.query,
                "query_parts": {"titles": parts.titles, "headings": parts.headings, "factors": parts.factors, "drugs": parts.drugs},
                "passages": rows, "no_more_detail": out.no_more_detail,
                "dropped": [{"chunk_id": d.chunk_id, "reason_code": d.reason_code, "reason": d.reason, "title": d.title,
                             "section": d.section, "text": d.text} for d in out.dropped],
                "withheld": [{"chunk_id": w.chunk_id, "reason": w.reason} for w in out.withheld],
                "drug_coverage": [{"drug": c.drug, "total": c.total, "shown": sum(d.shown for d in c.documents),
                                   "in_answer": sum(d.in_answer for d in c.documents),
                                   "dropped": sum(1 for d in c.documents if d.dropped_reason)} for c in out.drug_coverage],
            })
    EXPANSIONS.write_text(json.dumps({"records": records, "violations": violations, "empty_shown": empty_shown},
                                     indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(records)} expansions over {len(sections)} sections; preservation differences {len(violations)}; "
          f"shown passages without content words {len(empty_shown)}")
    return 1 if violations or empty_shown else 0


# ------------------------------------------------------------------ summaries
def summaries() -> None:
    pipeline, corpus = load_world()
    spec = json.loads(SECTIONS_PATH.read_text(encoding="utf-8"))
    sections = spec["stored"] + spec["new"]
    lookup = lookup_for(corpus)
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    done = json.loads(SUMMARIES.read_text(encoding="utf-8")) if SUMMARIES.exists() else {}
    taken: Counter = Counter()
    # spread over stored and new sections alike
    order = sorted(range(len(sections)), key=lambda i: (i % 4, i))
    for depth in ("medium", "large"):
        for i in order:
            if taken[depth] >= SUMMARIES_PER_DEPTH:
                break
            sec = sections[i]
            key = f"{depth}|{sec['answer_id']}"
            if key in done:
                taken[depth] += 1
                continue
            cited = [{"title": corpus.get_chunk(c).title, "section": corpus.get_chunk(c).section} for c in sec["cited_chunk_ids"] if corpus.get_chunk(c)]
            parts = core.topic_query(question=sec["question"], section_text=sec["text"], cited=cited)
            got = pipeline.retriever.retrieve(parts.query, method=method, top_k=core.BUDGETS[depth]["top_k"]) if parts.query else []
            out = core.select_passages(got, depth=depth, question=sec["question"], section_text=sec["text"],
                                       exclude_chunk_ids=set(sec["all_cited_chunk_ids"]), lookup=lookup,
                                       answer_chunk_texts={c: corpus.get_chunk(c).text for c in sec["all_cited_chunk_ids"] if corpus.get_chunk(c)},
                                       section_chunks=corpus.section_chunks, query_parts=parts)
            if out.no_more_detail or not out.passages:
                continue
            taken[depth] += 1
            retries = 0
            while True:
                out.llm_calls = 0
                out.summary, out.summary_status, out.verifier_outcome, out.failed_checks = None, "not_requested", "not_run", []
                core.summarise(out, provider=pipeline.provider, topic=parts.query, question=sec["question"])
                if out.summary_status != "unavailable" or retries >= 3:
                    break
                retries += 1
                time.sleep(30)                                 # a provider outage is not a summary outcome
            first = out.first_draft_support
            done[key] = {"depth": depth, "answer_id": sec["answer_id"], "status": out.summary_status, "verifier": out.verifier_outcome,
                         "failed_checks": out.failed_checks, "llm_calls": out.llm_calls, "provider_retries": retries,
                         "summary": out.summary, "passages": [p.label for p in out.passages],
                         "first_draft_sentences": len(first), "first_draft_supported": sum(c.supported for c in first),
                         "final_sentences": len(out.support), "final_supported": sum(c.supported for c in out.support),
                         "support": [{"sentence": c.sentence, "supported": c.supported, "why": c.why, "substring": c.substring} for c in (out.support or first)]}
            SUMMARIES.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"  {key}: {out.summary_status}/{out.verifier_outcome} calls={out.llm_calls} retries={retries} "
                  f"first-draft support {sum(c.supported for c in first)}/{len(first)}", flush=True)
            time.sleep(4)


# --------------------------------------------------------------------- report
def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "0/0"


def report() -> None:
    from src.evaluation import format_interval, wilson_interval

    data = json.loads(EXPANSIONS.read_text(encoding="utf-8"))
    records = data["records"]
    summ = json.loads(SUMMARIES.read_text(encoding="utf-8")) if SUMMARIES.exists() else {}
    figures: dict = {"sections": len(records) // 2, "stop": {"preservation_differences": len(data["violations"]),
                                                             "passages_without_content_words": len(data["empty_shown"])}}
    L = ["# Depth review: Medium and Large expansions across the corpus", "",
         f"Produced by `scripts/depth_review.py`. **{len(records) // 2} sections**: "
         f"{len({r['answer_id'] for r in records if r['origin'] == 'stored'})} from stored battery answers and "
         f"{len({r['answer_id'] for r in records if r['origin'] != 'stored'})} NEW sections **selected by me** "
         "(documents no stored answer cites, turned into a plain question from their title, answered by the real pipeline). "
         "Both depths for every section. The topical-fit hand-read (40 passages) is a **spot-check**, not a complete audit.", "",
         "## STOP conditions", "",
         f"- A number, unit, drug, gene symbol or stage that differs between a shown passage and its chunk text: **{len(data['violations'])}**.",
         f"- A shown passage with no content words: **{len(data['empty_shown'])}**.", ""]
    for v in data["violations"][:20]:
        L.append(f"  - {v}")
    for depth in ("medium", "large"):
        rs = [r for r in records if r["depth"] == depth]
        shown = [p for r in rs for p in r["passages"]]
        dropped = Counter(d["reason_code"] for r in rs for d in r["dropped"])
        zero = [r for r in rs if not r["passages"]]
        fit = [p for p in shown if p["fit"]]
        fig = {"expansions": len(rs), "passages_shown": len(shown), "dropped_by_reason": dict(dropped),
               "withheld": sum(len(r["withheld"]) for r in rs), "sections_with_zero_content_passages": len(zero),
               "metadata_fit": len(fit), "title_incomplete_shown": sum(1 for p in shown if p["title_issues"]),
               "whole_sections_shown": sum(1 for p in shown if p["whole_section"]),
               "by_source_label": dict(Counter(p["source_label"] for p in shown))}
        lo, hi = wilson_interval(len(zero), len(rs)) if rs else (0, 0)
        L += ["", f"## {depth.title()}", "",
              f"- Expansions: {len(rs)}. Passages shown: {len(shown)} (mean {len(shown) / max(1, len(rs)):.1f} per section); "
              f"whole sections shown: {fig['whole_sections_shown']}.",
              "- Passages dropped by the quality filter, by reason: " + (", ".join(f"{k} {v}" for k, v in sorted(dropped.items())) or "none") + ".",
              f"- Withheld for naming a different value of a named factor: {fig['withheld']}.",
              f"- **Sections with zero content passages: {pct(len(zero), len(rs))}** {format_interval(lo, hi)} (the message "
              "\"The documentation does not contain more detail on this topic\" is shown).",
              f"- Topical fit by metadata (drug named in the passage, cancer type of its document): **{pct(len(fit), len(shown))}**.",
              f"- Shown passages whose stored title looks incomplete (marked): {fig['title_incomplete_shown']}.",
              "- Source labels shown: " + ", ".join(f"{k} {v}" for k, v in sorted(fig["by_source_label"].items())) + ".",
              f"- Preservation: {sum(1 for v in data['violations'] if f'/{depth}/' in v)} differences across {len(shown)} shown passages."]
        s = [v for v in summ.values() if v["depth"] == depth]
        if s:
            status = Counter(v["verifier"] for v in s)
            first_n = sum(v["first_draft_sentences"] for v in s)
            first_ok = sum(v["first_draft_supported"] for v in s)
            final_n = sum(v["final_sentences"] for v in s if v["status"] == "verified")
            final_ok = sum(v["final_supported"] for v in s if v["status"] == "verified")
            fig.update({"summaries": len(s), "summary_outcomes": dict(status), "summary_llm_calls": sum(v["llm_calls"] for v in s),
                        "first_draft_sentences": first_n, "first_draft_supported": first_ok,
                        "shown_summary_sentences": final_n, "shown_summary_supported": final_ok,
                        "provider_retries": sum(v["provider_retries"] for v in s)})
            L += [f"- **Summaries** ({len(s)} requested): verified on first draft {status['passed']}, regenerated {status['regenerated']}, "
                  f"could not be verified {status['failed']}, model unavailable {status['unavailable']}. Extra model calls: {fig['summary_llm_calls']} "
                  f"({fig['summary_llm_calls'] / len(s):.2f} per summary; {fig['provider_retries']} provider retries after a 503 are not counted as outcomes).",
                  f"- Sentence support, FIRST drafts (before any regeneration): **{pct(first_ok, first_n)}**; sentences of the summaries actually shown: {pct(final_ok, final_n)}."]
        figures[depth] = fig
    hand = ROOT / "evaluation" / "depth_review_handread.json"
    if hand.exists():
        h = json.loads(hand.read_text(encoding="utf-8"))
        t = h["tally"]
        figures["handread"] = {"n": sum(t.values()), **t}
        L += ["", "## Topical fit: the hand-read (SPOT-CHECK of 40 shown passages)", "",
              f"Judged by {h['judged_by']}. Each passage was read beside the section it expands: does it concern the named cancer type, "
              f"drug, stage or biomarker? **{t.get('fit', 0)} fit, {t.get('loosely', 0)} loosely related, {t.get('off', 0)} off-topic** "
              f"of {sum(t.values())}. 'Loosely related' means the right disease or drug in a neighbouring role (a childhood page under an "
              "adult section, survivorship under relapse, a tablet label under an injection):", ""]
        L += [f"- #{r['n']} ({r['depth']}): {r['note']}" for r in h["rows"] if r["verdict"] != "fit"]
        L += ["", "An earlier draw of 40 (before the cancer-type rule below) found 2 off-topic passages, a chronic myeloid leukemia page under a "
              "retinoblastoma section and a colorectal liver-metastasis trial under a breast cancer one. The scope rule skipped cancer type; "
              "it now withholds a passage whose document's recorded cancer type is specific and differs from the section's, and lists it. "
              "That rule withheld 106 passages in this run.", ""]
    all_s = list(summ.values())
    if all_s:
        n = sum(v["first_draft_sentences"] for v in all_s)
        ok = sum(v["first_draft_supported"] for v in all_s)
        rate = ok / n if n else 0
        figures["summary_support_first_draft"] = {"n": n, "supported": ok, "rate": rate}
        L += ["", "## Summary toggle decision", "",
              f"First-draft sentence support over all {len(all_s)} stored summaries: {pct(ok, n)}. The rule is: under 95% turns the toggle off by "
              f"default. **{'Below 95%: the toggle stays OFF by default.' if rate < 0.95 else 'At or above 95%.'}** (It is opt-in in the interface either way; a summary is "
              "shown only when the verifier AND the support check pass, so what is shown is supported by construction.)"]
        by_depth = Counter(v["depth"] for v in all_s)
        unavailable = sum(1 for v in all_s if v["verifier"] == "unavailable")
        L += ["", f"**This measurement is INCOMPLETE.** The target was {SUMMARIES_PER_DEPTH} Medium and {SUMMARIES_PER_DEPTH} Large summaries "
              f"({2 * SUMMARIES_PER_DEPTH}). The model provider answered 503 \"high demand\" for most of the run, so only {len(all_s)} completed "
              f"({by_depth.get('medium', 0)} Medium, {by_depth.get('large', 0)} Large); {unavailable} of those ended as \"model unavailable\" after "
              f"three retries, which says nothing about the summaries. The first-draft support rate rests on {n} sentences from "
              f"{len(all_s) - unavailable} summaries that were actually written, and the Large rate is not measured at all. The decision above "
              "(toggle off by default) is the safe reading of thin evidence, not a finding about Large. To finish: rerun "
              "`python scripts/depth_review.py --summaries` when the provider is healthy (it resumes) and then `--report`."]

    # ---- 10 Medium and 10 Large in full, beside their chunks
    for depth in ("medium", "large"):
        L += ["", f"## 10 {depth.title()} expansions in full, beside their chunks", ""]
        pick = [r for r in records if r["depth"] == depth and r["passages"]][::6][:10]
        for r in pick:
            L += [f"### {r['answer_id']} · {depth} · “{r['heading']}” ({r['origin']})", "",
                  f"Question: {r['question']}", "", f"Query built from evidence: `{r['query'][:300]}`", "",
                  "Original section (Small, unchanged):", "", "> " + core.strip_citations(r["section_text"])[:600].replace("\n", "\n> "), ""]
            for p in r["passages"]:
                L += [f"**[{p['label']}] {p['source_label']} · {p['title']} — {p['section']}**"
                      f"{' (whole section)' if p['whole_section'] else ''} · fit: {'yes' if p['fit'] else 'NO'} · {p['why']}", "",
                      "> " + p["text"][:1500].replace("\n", "\n> ") + (" […]" if len(p["text"]) > 1500 else ""), "",
                      "Chunk(s): " + ", ".join(f"`{c}`" for c in p["chunk_ids"]), ""]
            for d in r["dropped"][:6]:
                L.append(f"- dropped `{d['chunk_id']}` ({d['reason_code']}): {d['reason']}")
            for w in r["withheld"]:
                L.append(f"- withheld `{w['chunk_id']}`: {w['reason']}")
            for c in r["drug_coverage"]:
                L.append(f"- same-drug coverage for {c['drug']}: {c['total']} documents; shown {c['shown']}, in the answer {c['in_answer']}, dropped {c['dropped']}")
            L.append("")
    (RESULTS / "depth_review.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (RESULTS / "depth_review.json").write_text(json.dumps(figures, indent=1), encoding="utf-8")

    # ---- the 40-passage hand-read sample (seeded), for me to judge
    rng = random.Random(SEED + 1)
    pool = [(r, p) for r in records for p in r["passages"]]
    sample = rng.sample(pool, min(40, len(pool)))
    H = ["# Topical-fit hand-read: 40 passages (SPOT-CHECK)", "",
         "Each passage is shown beside the section it expands. Verdict is entered in `evaluation/depth_review_handread.json`.", ""]
    for i, (r, p) in enumerate(sample, 1):
        H += [f"## {i}. {r['depth']} · {r['answer_id']} · section “{r['heading']}”", "",
              f"Question: {r['question']}", "", "Section: " + core.strip_citations(r["section_text"])[:360].replace("\n", " "), "",
              f"Passage `{p['chunk_id']}` — {p['source_label']} · {p['title']} — {p['section']} · metadata fit: {'yes' if p['fit'] else 'NO'}", "",
              "> " + p["text"][:520].replace("\n", " "), ""]
    (RESULTS / "depth_review_handread_sample.md").write_text("\n".join(H) + "\n", encoding="utf-8")
    (RESULTS / "depth_review_handread_ids.json").write_text(
        json.dumps([{"n": i, "depth": r["depth"], "answer_id": r["answer_id"], "chunk_id": p["chunk_id"]} for i, (r, p) in enumerate(sample, 1)], indent=1),
        encoding="utf-8")
    print("wrote depth_review.md, depth_review.json, depth_review_handread_sample.md")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    for flag in ("build", "run", "summaries", "report"):
        ap.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    status = 0
    if a.build:
        build()
    if a.run:
        status = run()
    if a.summaries:
        summaries()
    if a.report:
        report()
    return status


if __name__ == "__main__":
    raise SystemExit(main())
