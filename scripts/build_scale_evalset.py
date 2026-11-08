"""
Part 6: build the evaluation set for the 4,000-document corpus.

    python scripts/build_scale_evalset.py                 # all four sets
    python scripts/build_scale_evalset.py --sample 150
    python scripts/build_scale_evalset.py --skip-generated # (b) from cache only
    python scripts/build_scale_evalset.py --dry-run

Four sets, built and LABELLED separately because they have very different
evidential weight:

  (a) REGRESSION SET - the questions that worked at 24 documents. Hand-written,
      hand-checked, and already in evaluation/oncology_eval_set.json and
      scripts/coverage_sweep.py. Not rebuilt here; Part 4 runs it.

  (b) CHUNK-GROUNDED SET - at least 150 chunks sampled at random, stratified by
      tier and cancer type, with one question generated per chunk by an LLM and
      that chunk recorded as ground truth. THIS SET IS SYNTHETIC AND EVERY
      REPORT SAYS SO. What it measures honestly is "can retrieval find the
      passage a question was written from"; what it cannot tell you is whether
      a human would ask that question, or whether the passage is the best
      answer in the corpus. Two specific biases are worth naming:
        - A question written FROM a passage inherits that passage's vocabulary,
          which flatters lexical retrieval (BM25) relative to real queries.
        - The chunk is treated as the ONLY relevant document. At 4,000
          documents several chunks often answer the same question, so
          precision@k is understated by construction. Reported as a floor.

  (c) UNANSWERABLE SET - at least 20 oncology questions whose subject is
      genuinely absent. Absence is VERIFIED by searching the corpus for the
      subject's own terms, not assumed, and the verification evidence is
      stored per question. Includes deliberate near-misses: a related cancer
      type, a related drug, a related biomarker.

  (d) MULTI-FACTOR SET - at least 8 questions naming a cancer type plus a
      stage, a biomarker and a treatment history, each with required_sections
      and the per-factor citation assertion. Small by nature: these have to be
      written and checked by hand, and 8-12 of them is what one person can
      actually verify.

LLM BUDGET. Question generation is the only LLM use here, and it is paced for a
free tier: chunks are batched so one call produces several questions, there is
a sleep between calls, and a 429 is retried once after waiting. Everything else
in Part 6 is retrieval-only.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.corpus_fetch import MANIFEST_DIR
from src.corpus_sources import GENERAL_KEY, classify_cancer_type
from src.llm_provider import get_llm_provider
from src.logging_config import get_logger, setup_logging

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

OUT_DIR = CONFIG.project_root / "evaluation"
RESULTS_DIR = OUT_DIR / "results"
GENERATED_CACHE = RESULTS_DIR / "chunk_grounded_cache.json"

# Chunks shorter than this make poor question targets: a 30-word chunk often
# holds one fact with no context, and a question written from it is either
# trivially lexical or unanswerable.
MIN_CHUNK_TOKENS_FOR_QUESTION = 70

GENERATION_SYSTEM_PROMPT = """You write retrieval evaluation questions.

You will be given several numbered oncology passages. For EACH passage, write exactly one question that:
- is fully answerable from THAT passage alone, using only facts stated in it;
- a real person might plausibly ask (a clinician, a patient, or a researcher);
- does NOT quote the passage's rarest phrase verbatim - paraphrase, because a question that copies the passage's exact wording tests string matching rather than retrieval;
- does NOT refer to "the passage", "this text", "the document", "the study above" or any other pointer to the context - it must stand alone as a question about oncology;
- is one sentence, under 30 words.

Also rate your CONFIDENCE from 1 to 5 that the question is answerable from that passage alone and from nothing else you know:
5 = the passage states the answer explicitly and completely
4 = the passage states the answer, with minor wording inference
3 = the passage implies the answer but does not state it
2 = the passage is related but the answer needs outside knowledge
1 = the question cannot really be answered from the passage

Return STRICT JSON and nothing else, in exactly this shape:
{"questions": [{"n": 1, "question": "...", "confidence": 4}, {"n": 2, "question": "...", "confidence": 5}]}

One entry per passage, with "n" matching the passage number."""


# --------------------------------------------------------------------------
# (c) unanswerable set
# --------------------------------------------------------------------------
# WHAT "ABSENT" HAD TO BE REDEFINED AS, AND WHY
#
# The first version of this set asked whether a subject's name appeared
# anywhere in the indexed text. On a 4,167-document corpus that test is close
# to useless: 20 of 22 candidates "failed" it, because
#
#   - a methotrexate label lists rheumatoid arthritis among its indications,
#     so "rheumatoid arthritis" appears in 78 section headings - while the
#     corpus still cannot answer what the diagnostic criteria for it are;
#   - "canine" appears in 101 headings, all of them anatomy in head-and-neck
#     documents, nothing to do with the veterinary question that probed it;
#   - "1929" appears in 15 headings as a reference year.
#
# So the test now distinguishes a document being ABOUT a subject from a
# document MENTIONING it:
#
#   absent  :=  no chunk's TITLE or SECTION heading contains the term
#               AND at most MAX_INCIDENTAL_MENTIONS chunk bodies contain it.
#
# A phrase occurring in one or two bodies out of 85,624 chunks is an incidental
# mention, not coverage. A phrase in a heading means a document is organised
# around it, which is coverage.
#
# THE ATTRITION IS ITSELF A RESULT, and the script reports it. Finding twenty
# genuinely-unanswerable ONCOLOGY questions against a corpus spanning 16 cancer
# types, ~300 drug labels, 1,400 trial records and 1,400 journal articles is
# hard - most oncology subjects anyone would think to ask about turn out to be
# covered, including ones chosen specifically as near-misses (retinoblastoma:
# 112 headings; uveal melanoma: 63; chordoma: 46; zolbetuximab: 21). The pool
# below is therefore deliberately over-sized, and only the candidates that
# verify absent are written into the evaluation set.

# At most this many chunk BODIES may mention a term for it to still count as
# absent. Two of 85,624 is an incidental mention.
MAX_INCIDENTAL_MENTIONS = 2

UNANSWERABLE_CANDIDATES: list[dict] = [
    # ---------------------------------------------- outside medicine entirely
    {"question": "What is the statute of limitations for a breach of contract claim in California?",
     "probe_terms": ["statute of limitations", "breach of contract"],
     "distance": "other_domain"},
    {"question": "How do I calculate the compound annual growth rate of an investment portfolio?",
     "probe_terms": ["compound annual growth rate"], "distance": "other_domain"},
    {"question": "What is the difference between a mortgage and a home equity line of credit?",
     "probe_terms": ["home equity", "mortgage"], "distance": "other_domain"},
    {"question": "How do I replace the timing belt on a four-cylinder engine?",
     "probe_terms": ["timing belt", "four-cylinder"], "distance": "other_domain"},
    {"question": "What is the correct way to sharpen a chisel for woodworking?",
     "probe_terms": ["chisel", "woodworking"], "distance": "other_domain"},
    {"question": "Which clauses are required in a residential tenancy agreement?",
     "probe_terms": ["tenancy agreement", "residential lease"],
     "distance": "other_domain"},

    # ------------------------------------------- medicine, but not oncology
    {"question": "How is iron deficiency anaemia distinguished from thalassaemia trait?",
     "probe_terms": ["thalassaemia trait", "thalassemia trait"],
     "distance": "other_specialty"},
    {"question": "What is the management of diabetic ketoacidosis in an adult?",
     "probe_terms": ["diabetic ketoacidosis"], "distance": "other_specialty"},
    {"question": "Which anticoagulant is preferred for stroke prevention in atrial fibrillation?",
     "probe_terms": ["atrial fibrillation"], "distance": "other_specialty"},
    {"question": "How is acute appendicitis diagnosed in a child?",
     "probe_terms": ["appendicitis"], "distance": "other_specialty"},
    {"question": "What is the first-line treatment for open-angle glaucoma?",
     "probe_terms": ["open-angle glaucoma", "glaucoma"], "distance": "other_specialty"},
    {"question": "How is obstructive sleep apnoea treated with CPAP?",
     "probe_terms": ["sleep apnoea", "sleep apnea", "cpap"],
     "distance": "other_specialty"},
    {"question": "What is the recommended childhood immunisation schedule for measles?",
     "probe_terms": ["immunisation schedule", "immunization schedule", "measles"],
     "distance": "other_specialty"},
    {"question": "Which antibiotic regimen is used for drug-susceptible pulmonary tuberculosis?",
     "probe_terms": ["pulmonary tuberculosis", "rifampicin", "isoniazid"],
     "distance": "other_specialty"},
    {"question": "What prophylaxis is recommended for malaria in a traveller to West Africa?",
     "probe_terms": ["malaria"], "distance": "other_specialty"},
    {"question": "How is carpal tunnel syndrome managed non-surgically?",
     "probe_terms": ["carpal tunnel"], "distance": "other_specialty"},
    {"question": "What is the treatment for a displaced distal radius fracture?",
     "probe_terms": ["distal radius", "radius fracture"],
     "distance": "other_specialty"},
    {"question": "Which antivenom is given for a krait bite?",
     "probe_terms": ["antivenom", "krait"], "distance": "other_specialty"},
    {"question": "How is bacterial meningitis treated empirically in adults?",
     "probe_terms": ["bacterial meningitis"], "distance": "other_specialty"},
    {"question": "What is the target blood pressure in an adult with uncomplicated hypertension?",
     "probe_terms": ["uncomplicated hypertension", "antihypertensive"],
     "distance": "other_specialty"},

    # ----------- oncology-adjacent, but structurally outside what is indexed
    {"question": "How much does a course of proton therapy cost in the United States?",
     "probe_terms": ["cost of proton therapy", "price of proton therapy"],
     "distance": "near_miss"},
    {"question": "Which CPT codes are billed for an outpatient chemotherapy infusion?",
     "probe_terms": ["cpt code", "billing code", "procedure code"],
     "distance": "near_miss"},
    {"question": "What is the Medicare reimbursement rate for a PET-CT scan?",
     "probe_terms": ["reimbursement rate", "medicare reimbursement"],
     "distance": "near_miss"},
    {"question": "Which oncology drugs are on the current FDA shortage list?",
     "probe_terms": ["drug shortage", "shortage list"], "distance": "near_miss"},
    {"question": "What is the five-year survival rate for canine mast cell tumours?",
     "probe_terms": ["mast cell tumour", "mast cell tumor", "veterinary oncology"],
     "distance": "near_miss"},
    {"question": "How many oncologists are registered to practise in Japan?",
     "probe_terms": ["registered to practise", "workforce density"],
     "distance": "near_miss"},
    {"question": "Which hospital has the shortest waiting time for a mastectomy in the UK?",
     "probe_terms": ["waiting time", "waiting list"], "distance": "near_miss"},
    {"question": "What did the 2026 ASCO plenary session conclude about adjuvant therapy?",
     "probe_terms": ["asco plenary", "plenary session"], "distance": "near_miss"},

    # --------------- oncology, but a specific agent or test to probe for
    {"question": "How is tovorafenib dosed in paediatric low-grade glioma?",
     "probe_terms": ["tovorafenib"], "distance": "near_miss"},
    {"question": "What are the dose-limiting toxicities of obecabtagene autoleucel?",
     "probe_terms": ["obecabtagene"], "distance": "near_miss"},
    {"question": "What response rate was reported for zenocutuzumab in NRG1-fusion cancers?",
     "probe_terms": ["zenocutuzumab"], "distance": "near_miss"},
    {"question": "How is revumenib dosed in KMT2A-rearranged acute leukaemia?",
     "probe_terms": ["revumenib"], "distance": "near_miss"},
    {"question": "What is the recommended dose of imetelstat for lower-risk myelodysplastic syndromes?",
     "probe_terms": ["imetelstat"], "distance": "near_miss"},
    {"question": "Which biomarker threshold defines eligibility for afamitresgene autoleucel?",
     "probe_terms": ["afamitresgene"], "distance": "near_miss"},
    {"question": "What toxicity profile was reported for lifileucel in advanced melanoma?",
     "probe_terms": ["lifileucel"], "distance": "near_miss"},
    {"question": "How is tarlatamab administered in relapsed small cell lung cancer?",
     "probe_terms": ["tarlatamab"], "distance": "near_miss"},
    {"question": "What is the starting dose of belzutifan for von Hippel-Lindau disease?",
     "probe_terms": ["belzutifan"], "distance": "near_miss"},
    {"question": "What does a positive DPYD *2A genotype imply for fluoropyrimidine dosing?",
     "probe_terms": ["dpyd"], "distance": "near_miss"},
    {"question": "Which CLDN18.2 expression threshold defines eligibility for zolbetuximab?",
     "probe_terms": ["zolbetuximab", "cldn18"], "distance": "near_miss"},
    {"question": "How is the 21-gene recurrence score interpreted for a score of 18?",
     "probe_terms": ["21-gene recurrence score", "oncotype"], "distance": "near_miss"},

    # --------------------------- oncology, but a disease to probe for
    {"question": "What is the standard treatment for stage II retinoblastoma in a two-year-old?",
     "probe_terms": ["retinoblastoma"], "distance": "near_miss"},
    {"question": "How is uveal melanoma of the choroid staged?",
     "probe_terms": ["uveal melanoma"], "distance": "near_miss"},
    {"question": "What is the prognosis for metastatic chordoma of the sacrum?",
     "probe_terms": ["chordoma"], "distance": "near_miss"},
    {"question": "Which regimen is used for advanced olfactory neuroblastoma?",
     "probe_terms": ["olfactory neuroblastoma", "esthesioneuroblastoma"],
     "distance": "near_miss"},
    {"question": "How is primary cardiac angiosarcoma treated?",
     "probe_terms": ["cardiac angiosarcoma"], "distance": "near_miss"},
    {"question": "What is the treatment for pleuropulmonary blastoma in a child?",
     "probe_terms": ["pleuropulmonary blastoma"], "distance": "near_miss"},
    {"question": "How is adult granulosa cell tumour of the ovary followed up?",
     "probe_terms": ["granulosa cell tumour", "granulosa cell tumor"],
     "distance": "near_miss"},
]


# --------------------------------------------------------------------------
# (d) multi-factor set
# --------------------------------------------------------------------------
# Each names a cancer type plus at least three of: stage, biomarker/molecular
# status, treatment history. `required_section_terms` is matched against the
# corpus at build time to derive required_sections, so the ground truth is
# whatever the corpus actually holds rather than a document id guessed by hand.
MULTI_FACTOR_SPECS: list[dict] = [
    {"id": "sf01",
     "question": "Stage II HER2-positive breast cancer with no prior chemotherapy - what does "
                 "the documentation say about treatment approaches?",
     "factors": ["Stage II", "HER2-Positive Disease", "No Prior Chemotherapy"],
     "cancer_type": "breast",
     "required_section_terms": ["breast", "her2"]},
    {"id": "sf02",
     "question": "Hormone receptor-positive, HER2-negative stage I breast cancer - what "
                 "treatment approaches does the documentation describe?",
     "factors": ["Stage I", "HER2-Negative Disease", "Hormone Receptor-Positive Disease"],
     "cancer_type": "breast",
     "required_section_terms": ["breast", "hormone receptor"]},
    {"id": "sf03",
     "question": "Stage IV non-small cell lung cancer with an EGFR mutation and no prior "
                 "systemic therapy - what does the documentation describe?",
     "factors": ["Stage IV", "EGFR Mutation", "No Prior Systemic Therapy"],
     "cancer_type": "lung",
     "required_section_terms": ["lung", "egfr"]},
    {"id": "sf04",
     "question": "Metastatic colorectal cancer with KRAS wild-type status after first-line "
                 "chemotherapy - what treatment approaches are documented?",
     "factors": ["Metastatic", "KRAS Wild-Type", "Prior Chemotherapy"],
     "cancer_type": "colorectal",
     "required_section_terms": ["colon", "kras"]},
    {"id": "sf05",
     "question": "Castration-resistant metastatic prostate cancer with a BRCA2 mutation after "
                 "prior androgen deprivation therapy - what is documented?",
     "factors": ["Metastatic", "BRCA2 Mutation", "Prior Androgen Deprivation Therapy"],
     "cancer_type": "prostate",
     "required_section_terms": ["prostate", "brca"]},
    {"id": "sf06",
     "question": "Newly diagnosed acute myeloid leukemia with a FLT3 mutation in an older "
                 "adult unfit for intensive chemotherapy - what does the documentation say?",
     "factors": ["Newly Diagnosed", "FLT3 Mutation", "Unfit for Intensive Chemotherapy"],
     "cancer_type": "leukemia",
     "required_section_terms": ["myeloid leukemia", "flt3"]},
    {"id": "sf07",
     "question": "Relapsed diffuse large B-cell lymphoma that is CD19-positive after two prior "
                 "lines of therapy - what approaches does the documentation describe?",
     "factors": ["Relapsed", "CD19-Positive", "Two Prior Lines of Therapy"],
     "cancer_type": "lymphoma",
     "required_section_terms": ["lymphoma", "cd19"]},
    {"id": "sf08",
     "question": "Unresectable stage III melanoma with a BRAF V600E mutation and no prior "
                 "immunotherapy - what does the documentation describe?",
     "factors": ["Stage III", "BRAF V600E Mutation", "No Prior Immunotherapy"],
     "cancer_type": "melanoma",
     "required_section_terms": ["melanoma", "braf"]},
    {"id": "sf09",
     "question": "Advanced microsatellite instability-high endometrial cancer after prior "
                 "platinum chemotherapy - what treatment approaches are documented?",
     "factors": ["Advanced", "MSI-High", "Prior Platinum Chemotherapy"],
     "cancer_type": "ovarian",
     "required_section_terms": ["endometrial", "microsatellite"]},
    {"id": "sf10",
     "question": "Relapsed multiple myeloma that is BCMA-positive after three prior lines "
                 "including a proteasome inhibitor - what is documented?",
     "factors": ["Relapsed", "BCMA-Positive", "Three Prior Lines of Therapy"],
     "cancer_type": "myeloma",
     "required_section_terms": ["myeloma", "bcma"]},
]


def load_chunks() -> list[dict]:
    path = Path(CONFIG.metadata_path)
    if not path.exists():
        raise SystemExit(
            f"No chunk metadata at {path}. Run scripts/build_index.py first."
        )
    return json.loads(path.read_text(encoding="utf-8"))["chunks"]


def load_cancer_types() -> dict[str, str]:
    """{document_id: cancer_type} from the fetch manifests."""
    mapping: dict[str, str] = {}
    if MANIFEST_DIR.exists():
        for path in sorted(MANIFEST_DIR.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for row in payload.get("documents", []):
                mapping[row["document_id"]] = row.get("cancer_type") or GENERAL_KEY
    return mapping


def stratified_sample(
    chunks: list[dict], cancer_of: dict[str, str], target: int, seed: int
) -> list[dict]:
    """Sample chunks spread across (tier, cancer type) strata.

    Proportional allocation would hand most of the sample to the two largest
    tiers, which is exactly the blind spot the stratification is for: a tier
    with 200 documents gets measured on four questions and its retrieval
    quality is then an unsupported claim. So every non-empty stratum gets at
    least one chunk and the remainder is allocated round-robin over strata,
    which deliberately OVER-samples small strata relative to the corpus. Every
    per-stratum number is reported with its own n for that reason.
    """
    rng = random.Random(seed)
    strata: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for chunk in chunks:
        if chunk.get("token_count", 0) < MIN_CHUNK_TOKENS_FOR_QUESTION:
            continue
        cancer = cancer_of.get(chunk["document_id"])
        if cancer is None:
            cancer = classify_cancer_type(chunk.get("title", ""), chunk.get("text", "")[:1500])
        strata[(chunk["source_tier"], cancer)].append(chunk)

    keys = sorted(strata)
    for key in keys:
        rng.shuffle(strata[key])

    picked: list[dict] = []
    cursor = {key: 0 for key in keys}
    while len(picked) < target:
        progressed = False
        for key in keys:
            if len(picked) >= target:
                break
            index = cursor[key]
            if index < len(strata[key]):
                chunk = dict(strata[key][index])
                chunk["_stratum_tier"], chunk["_stratum_cancer"] = key
                picked.append(chunk)
                cursor[key] = index + 1
                progressed = True
        if not progressed:
            break
    return picked


def parse_generation(text: str) -> list[dict]:
    """Pull the questions array out of a model reply, tolerating fences."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return []
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    out = []
    for entry in payload.get("questions", []):
        question = str(entry.get("question", "")).strip()
        if not question:
            continue
        try:
            confidence = int(entry.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = 0
        out.append({
            "n": entry.get("n"),
            "question": question,
            "confidence": max(0, min(5, confidence)),
        })
    return out


# Pointer phrases that make a question unusable as a standalone query: it only
# means anything next to the passage it was written from.
_POINTER_RE = re.compile(
    r"\b(this|the|that|above|following|given)\s+"
    r"(passage|text|document|excerpt|article|study|record|label|summary|section|chunk)\b",
    re.IGNORECASE,
)


def generate_questions(
    chunks: list[dict], batch_size: int, sleep_seconds: float, dry_run: bool
) -> list[dict]:
    """One question per chunk, batched to stay inside a free-tier quota."""
    provider = get_llm_provider(CONFIG)
    if not provider.is_available() or provider.name == "none":
        raise SystemExit(
            "No LLM provider configured; set GEMINI_API_KEY (or use "
            "--skip-generated to reuse the cache)."
        )

    cache: dict[str, dict] = {}
    if GENERATED_CACHE.exists():
        try:
            cache = {
                row["chunk_id"]: row
                for row in json.loads(GENERATED_CACHE.read_text(encoding="utf-8"))
                            .get("questions", [])
            }
            logger.info("Loaded %d cached generated questions.", len(cache))
        except (OSError, json.JSONDecodeError, KeyError):
            cache = {}

    todo = [c for c in chunks if c["chunk_id"] not in cache]
    print(f"  Chunks needing a question : {len(todo)} "
          f"({len(chunks) - len(todo)} already cached)")

    rows: list[dict] = [cache[c["chunk_id"]] for c in chunks if c["chunk_id"] in cache]
    calls = failures = 0

    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        passages = []
        for number, chunk in enumerate(batch, start=1):
            body = " ".join(chunk["text"].split())[:1400]
            passages.append(
                f"PASSAGE {number}\n"
                f"Document: {chunk['title']}\n"
                f"Section: {chunk['section']}\n"
                f"Text: {body}"
            )
        user_prompt = (
            f"Write one question for each of the following {len(batch)} passages.\n\n"
            + "\n\n".join(passages)
        )

        if dry_run:
            print(f"    [dry run] would send {len(batch)} passages")
            continue

        parsed: list[dict] = []
        for attempt in (1, 2):
            response = provider.generate(GENERATION_SYSTEM_PROMPT, user_prompt)
            calls += 1
            if response.ok:
                parsed = parse_generation(response.text)
                if parsed:
                    break
            logger.warning(
                "Question generation attempt %d failed (ok=%s, error=%s).",
                attempt, response.ok, str(response.error)[:160],
            )
            time.sleep(sleep_seconds * 4)
        if not parsed:
            failures += len(batch)
            continue

        by_number = {entry["n"]: entry for entry in parsed if entry.get("n") is not None}
        for number, chunk in enumerate(batch, start=1):
            entry = by_number.get(number)
            if entry is None and len(parsed) == len(batch):
                entry = parsed[number - 1]
            if entry is None:
                failures += 1
                continue
            question = entry["question"]
            pointer = bool(_POINTER_RE.search(question))
            rows.append({
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "tier": chunk["source_tier"],
                "cancer_type": chunk.get("_stratum_cancer", GENERAL_KEY),
                "title": chunk["title"],
                "section": chunk["section"],
                "question": question,
                "model_confidence": entry["confidence"],
                "has_context_pointer": pointer,
                "chunk_tokens": chunk.get("token_count"),
                "generated_by": f"{provider.name}/{provider.model}",
            })

        print(f"    generated {min(start + batch_size, len(todo))}/{len(todo)} "
              f"({calls} calls, {failures} failures)")
        time.sleep(sleep_seconds)

    if not dry_run:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        GENERATED_CACHE.write_text(json.dumps({
            "note": "SYNTHETIC, LLM-GENERATED questions. One per sampled chunk. "
                    "Cached so the set is stable across runs and so re-running "
                    "costs no further LLM calls.",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "questions": rows,
        }, indent=2), encoding="utf-8")

    return rows


def verify_absence(questions: list[dict]) -> list[dict]:
    """Check whether the corpus is ABOUT each subject, not merely mentions it.

    The check is on the INDEXED TEXT rather than on retrieval, because
    retrieval always returns something: "the retriever found nothing" is not
    available as evidence. What is available is where a phrase occurs, and
    WHERE turns out to be the whole question - see the comment on
    MAX_INCIDENTAL_MENTIONS above.

    A term found in a chunk's title or section heading means a document is
    organised around that subject. The same term in a couple of chunk bodies
    is an aside in a document about something else.
    """
    chunks = load_chunks()
    haystacks = [
        (
            chunk["chunk_id"],
            chunk["document_id"],
            (chunk.get("title", "") + " " + chunk.get("section", "")).lower(),
            chunk.get("text", "").lower(),
        )
        for chunk in chunks
    ]
    verified: list[dict] = []
    for entry in questions:
        evidence = []
        for term in entry["probe_terms"]:
            needle = term.lower()
            heading_hits: list[dict] = []
            body_hits: list[dict] = []
            for chunk_id, document_id, heading, body in haystacks:
                if needle in heading:
                    if len(heading_hits) < 3:
                        heading_hits.append({"chunk_id": chunk_id,
                                             "document_id": document_id})
                    else:
                        heading_hits.append({})
                elif needle in body:
                    if len(body_hits) < 3:
                        body_hits.append({"chunk_id": chunk_id,
                                          "document_id": document_id})
                    else:
                        body_hits.append({})
            evidence.append({
                "term": term,
                "chunks_with_term_in_heading": len(heading_hits),
                "chunks_with_term_in_body_only": len(body_hits),
                "heading_examples": [h for h in heading_hits if h][:3],
                "body_examples": [b for b in body_hits if b][:3],
            })
        headings = sum(item["chunks_with_term_in_heading"] for item in evidence)
        bodies = sum(item["chunks_with_term_in_body_only"] for item in evidence)
        absent = headings == 0 and bodies <= MAX_INCIDENTAL_MENTIONS
        verified.append({
            **entry,
            "absence_verified": absent,
            "chunks_with_subject_in_heading": headings,
            "chunks_with_subject_in_body_only": bodies,
            "absence_rule": (
                f"absent := 0 chunks with the subject in a title/section "
                f"heading AND at most {MAX_INCIDENTAL_MENTIONS} chunk bodies "
                f"mentioning it"
            ),
            "verification": evidence,
        })
    return verified


def resolve_required_sections(specs: list[dict]) -> list[dict]:
    """Turn required_section_terms into document ids present in the corpus."""
    chunks = load_chunks()
    by_document: dict[str, str] = {}
    for chunk in chunks:
        key = chunk["document_id"]
        by_document[key] = by_document.get(key, "") + " " + (
            chunk.get("title", "") + " " + chunk.get("section", "")
            + " " + chunk.get("text", "")[:400]
        ).lower()

    out: list[dict] = []
    for spec in specs:
        terms = [t.lower() for t in spec["required_section_terms"]]
        matches = [
            document_id for document_id, blob in by_document.items()
            if all(term in blob for term in terms)
        ]
        # Prefer the health-professional tier, which is where stage-by-subtype
        # material lives, then patient summaries, then anything else.
        def priority(document_id: str) -> tuple[int, str]:
            tier = document_id.split("/", 1)[0]
            order = {"clinical_reference": 0, "patient_facing": 1,
                     "research_literature": 2, "clinical_trials": 3}
            return (order.get(tier, 4), document_id)

        matches.sort(key=priority)
        out.append({
            "id": spec["id"],
            "question": spec["question"],
            "expected_factors": spec["factors"],
            "cancer_type": spec["cancer_type"],
            "required_section_terms": spec["required_section_terms"],
            "required_documents": matches[:4],
            "candidate_document_count": len(matches),
            "assertions": {
                "factor_value_citations": True,
                "connections_single_source": True,
                "no_invalid_citations": True,
                "no_banned_phrasing": True,
            },
        })
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Part 6 evaluation set")
    parser.add_argument("--sample", type=int, default=200,
                        help="chunks to sample for set (b). Deliberately above "
                             "the brief's minimum of 150, because questions "
                             "that name the passage instead of standing alone, "
                             "or that the model itself rates below confidence "
                             "3, are DROPPED - so the sample has to exceed the "
                             "target for the usable set to reach it.")
    parser.add_argument("--batch-size", type=int, default=5,
                        help="passages per LLM call (default 5)")
    parser.add_argument("--sleep", type=float, default=4.5,
                        help="seconds between LLM calls (free-tier pacing)")
    parser.add_argument("--seed", type=int, default=20261107)
    parser.add_argument("--skip-generated", action="store_true",
                        help="reuse the cached generated questions only")
    parser.add_argument("--audit-size", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    print("=" * 104)
    print("  DomainRAG - Part 6 evaluation set builder")
    print("=" * 104)

    chunks = load_chunks()
    cancer_of = load_cancer_types()
    print(f"  Chunks in index          : {len(chunks):,}")
    print(f"  Documents with a manifest: {len(cancer_of):,}")

    # ---------------------------------------------- (b) chunk-grounded
    sample = stratified_sample(chunks, cancer_of, args.sample, args.seed)
    strata = {(c["_stratum_tier"], c["_stratum_cancer"]) for c in sample}
    print(f"  Sampled chunks           : {len(sample)} across {len(strata)} "
          f"(tier x cancer type) strata")

    if args.skip_generated:
        cached = json.loads(GENERATED_CACHE.read_text(encoding="utf-8"))["questions"] \
            if GENERATED_CACHE.exists() else []
        sampled_ids = {c["chunk_id"] for c in sample}
        generated = [row for row in cached if row["chunk_id"] in sampled_ids]
        print(f"  Using cache only         : {len(generated)} questions")
    else:
        generated = generate_questions(sample, args.batch_size, args.sleep, args.dry_run)

    usable = [
        row for row in generated
        if not row["has_context_pointer"] and row["model_confidence"] >= 3
    ]
    dropped_pointer = sum(1 for row in generated if row["has_context_pointer"])
    dropped_low = sum(
        1 for row in generated
        if not row["has_context_pointer"] and row["model_confidence"] < 3
    )
    print(f"  Generated                : {len(generated)}")
    print(f"    dropped - names the passage : {dropped_pointer}")
    print(f"    dropped - confidence < 3    : {dropped_low}")
    print(f"    usable                      : {len(usable)}")
    if len(usable) < 150:
        print(f"    WARNING: the usable set is {len(usable)}, below the brief's "
              f"minimum of 150. Re-run with a larger --sample.")

    # ------------------------------------------------ (c) unanswerable
    unanswerable = verify_absence(UNANSWERABLE_CANDIDATES)
    confirmed = [q for q in unanswerable if q["absence_verified"]]
    print(f"  Unanswerable candidates  : {len(unanswerable)} probed, "
          f"absence VERIFIED for {len(confirmed)}")
    by_distance: dict[str, int] = {}
    for entry in confirmed:
        by_distance[entry["distance"]] = by_distance.get(entry["distance"], 0) + 1
    print(f"    verified set by distance : {by_distance}")
    if len(confirmed) < 20:
        print(f"    WARNING: only {len(confirmed)} verified, below the brief's "
              f"minimum of 20. Add candidates to UNANSWERABLE_CANDIDATES.")
    print(f"    rejected (the corpus covers them): {len(unanswerable) - len(confirmed)}")
    for entry in unanswerable:
        if not entry["absence_verified"]:
            print(f"      COVERED: {entry['question'][:60]:<60} "
                  f"heading={entry['chunks_with_subject_in_heading']:>5} "
                  f"body={entry['chunks_with_subject_in_body_only']:>5}")

    # ------------------------------------------------ (d) multi-factor
    multi_factor = resolve_required_sections(MULTI_FACTOR_SPECS)
    print(f"  Multi-factor questions   : {len(multi_factor)}")
    for entry in multi_factor:
        if not entry["required_documents"]:
            print(f"    NO GROUND TRUTH: {entry['id']} {entry['question'][:60]}")

    if args.dry_run:
        print("  DRY RUN - nothing written.")
        return 0

    # ----------------------------------------------------------- write out
    payload = {
        "description": (
            "Evaluation set for the 4,000-document oncology corpus. FOUR SETS "
            "with different evidential weight - read the per-set notes."
        ),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "corpus": {"chunks": len(chunks)},
        "sets": {
            "regression": {
                "note": "The pre-scale questions. Lives in "
                        "scripts/coverage_sweep.py (24 probes) and "
                        "evaluation/oncology_eval_set.json (8 multi-factor, "
                        "8 out-of-corpus). Run by scripts/scale_regression.py.",
                "hand_written": True,
            },
            "chunk_grounded": {
                "note": "SYNTHETIC, LLM-GENERATED QUESTIONS. One question per "
                        "randomly sampled chunk, stratified by tier and cancer "
                        "type, with that chunk as the only ground truth. "
                        "Measures whether retrieval can find the passage a "
                        "question was written from. Biased toward lexical "
                        "retrieval (the question inherits the passage's "
                        "vocabulary) and understates precision (other chunks "
                        "may also answer it but are scored as wrong).",
                "hand_written": False,
                "generator": generated[0]["generated_by"] if generated else None,
                "sample_target": args.sample,
                "seed": args.seed,
                "strata": len(strata),
                "generated": len(generated),
                "dropped_context_pointer": dropped_pointer,
                "dropped_low_confidence": dropped_low,
                "questions": usable,
            },
            "unanswerable": {
                "note": "Hand-written. Absence VERIFIED against the indexed "
                        "text, not assumed: a subject counts as absent only "
                        "when no chunk title or section heading names it and "
                        f"at most {MAX_INCIDENTAL_MENTIONS} chunk bodies "
                        "mention it. `distance` says how far the subject is "
                        "from the corpus: other_domain, other_specialty, or "
                        "near_miss (inside oncology, one step away). Only "
                        "questions with absence_verified=true belong to the "
                        "set; the rest are kept with their evidence because "
                        "the ATTRITION is a result - most oncology subjects "
                        "anyone would think to ask about turn out to be "
                        "covered by a corpus this size.",
                "hand_written": True,
                "candidates_probed": len(unanswerable),
                "absence_verified": len(confirmed),
                "verified_by_distance": by_distance,
                "max_incidental_mentions": MAX_INCIDENTAL_MENTIONS,
                "questions": unanswerable,
            },
            "multi_factor": {
                "note": "Hand-written, SMALL BY NATURE (10). Each names a "
                        "cancer type plus a stage, a biomarker and a treatment "
                        "history. required_documents is derived from the corpus "
                        "at build time rather than guessed.",
                "hand_written": True,
                "questions": multi_factor,
            },
        },
    }
    out = OUT_DIR / "scale_eval_set.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"  Written: {out}")

    # --------------------------------------------- human audit sample
    audit = sorted(
        generated,
        key=lambda row: (row["model_confidence"], -(row["chunk_tokens"] or 0)),
    )[:args.audit_size]
    lines = [
        "# Human audit sample: the lowest-confidence generated questions",
        "",
        "These are the **{n}** lowest-confidence questions out of {total} "
        "generated for set (b) of the Part 6 evaluation.".format(
            n=len(audit), total=len(generated)),
        "",
        "## Why you are being asked to read these",
        "",
        "Set (b) is **synthetic**: an LLM wrote each question from one chunk, "
        "and the chunk is then treated as the only correct answer. Two things "
        "can be wrong with that, and only a human can tell:",
        "",
        "1. **The question is not actually answerable from the chunk.** The "
        "model rated its own confidence, and a self-rating is not evidence. "
        "The questions below are the ones it was least sure about, so they are "
        "where mislabelling concentrates.",
        "2. **The chunk is not the only answer.** At 4,000 documents several "
        "chunks often answer the same question. A retrieval that returns a "
        "different, equally correct chunk is scored as a miss, which makes "
        "every number in set (b) a FLOOR rather than an estimate.",
        "",
        "## How to read the result",
        "",
        "Mark each question below as GOOD (answerable from this chunk) or BAD "
        "(not answerable, or answerable only with outside knowledge). The "
        "sample is deliberately the worst 30, so its error rate is an UPPER "
        "bound on the set's error rate, not an estimate of it.",
        "",
        f"**How many would need correcting before set (b) is trustworthy:** "
        f"the set is used for relative comparison between retrieval methods "
        f"(BM25 vs vector vs hybrid vs hybrid+rerank), all measured on the "
        f"same questions. A mislabelled question penalises every method "
        f"equally, so the COMPARISON survives a fairly high error rate while "
        f"the ABSOLUTE numbers do not. Concretely: if more than about 5 of "
        f"these 30 ({100 * 5 / 30:.0f}%) are BAD, treat the absolute "
        f"Recall@K and MRR figures for set (b) as unusable and rely on the "
        f"hand-written sets for those; if more than about 12 of 30 (40%) are "
        f"BAD, the method comparison is unsafe too, because a biased error "
        f"rate at that level can reorder methods that sit within each other's "
        f"confidence intervals.",
        "",
        "---",
        "",
    ]
    for index, row in enumerate(audit, start=1):
        chunk = next((c for c in chunks if c["chunk_id"] == row["chunk_id"]), None)
        body = " ".join((chunk or {}).get("text", "").split())[:1100]
        lines += [
            f"## {index}. {row['question']}",
            "",
            f"- **Model confidence:** {row['model_confidence']}/5",
            f"- **Tier:** `{row['tier']}` | **Cancer type:** `{row['cancer_type']}`",
            f"- **Source chunk:** `{row['chunk_id']}`",
            f"- **Document:** {row['title']}",
            f"- **Section:** {row['section']}",
            f"- **Names the passage instead of standing alone:** "
            f"{'YES - excluded from the set' if row['has_context_pointer'] else 'no'}",
            "",
            "**Chunk text:**",
            "",
            "> " + body.replace("\n", " "),
            "",
            "**Verdict (fill in):** GOOD / BAD - ",
            "",
            "---",
            "",
        ]
    audit_path = RESULTS_DIR / "human_audit_sample.md"
    audit_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Written: {audit_path}")
    print("=" * 104)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
