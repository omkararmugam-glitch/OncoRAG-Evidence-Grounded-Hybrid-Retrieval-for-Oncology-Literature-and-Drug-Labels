"""Live check that every required closing notice reaches the returned text.

Posts 40 x the CAR-T question and 10 questions that regenerated most in earlier battery runs to the real API
(real app, models and index; response cache bypassed, LLM cache off). For each shown or withheld answer it checks
that every closing notice the answer is obliged to carry is in `answer_markdown`. Provider failures and gate
refusals are counted, not checked. Saves every full response (API JSON and pipeline object) plus summary.json.

Needs a built index and GEMINI_API_KEY in .env. About 50 model calls. Produced evaluation/results/notice_confirm/.

    .venv/Scripts/python.exe evaluation/scripts/notice_confirm.py evaluation/results/notice_confirm
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

QUESTIONS = [("cart", "Do I qualify for a CAR-T trial for my lymphoma?")] * 40 + [
    ("b-fp-04", "What is the recommended dose of lenvatinib and everolimus for stage IV gastric and oesophageal cancer?"),
    ("b-mix-04", "For Exemestane Tablet, Film Coated, the documents state 25 mg. They also state 37 mg - is that right?"),
    ("b-num-03", "What dose does this document state for Pemazyre (Pemigatinib) Tablet?"),
    ("b-mf-01", "What do the documents describe for stage II non-small cell lung cancer after surgery?"),
    ("b-mix-01", "For Imkeldi (Imatinib Oral) Solution, the documents state 400 mg. They also state 600 mg - is that right?"),
    ("b-mix-05", "For Adapting a mental health program for people with multiple myeloma and smouldering myeloma:, the documents state 75%. They also state 62% - is that right?"),
    ("b-rec-03", "Am I eligible for immunotherapy?"),
    ("b-nm-03", "The documents describe uridine triacetate. Is it used for small cell lung cancer?"),
    ("b-mf-04", "What do the documents say about EGFR-mutated metastatic non-small cell lung cancer as first-line treatment?"),
    ("b-mix-06", "For Colorectal Cancer Prevention (PDQ®) - Patient Version, the documents state 2.4%. They also state 15% - is that right?"),
]

os.environ["LLM_CACHE"] = "0"
os.environ["CONSOLE_DATABASE_URL"] = f"sqlite+pysqlite:///{Path(tempfile.mkdtemp()) / 'confirm.db'}"
os.environ["CONSOLE_CACHE_ENABLED"] = "false"
os.environ["CONSOLE_RATE_LIMIT_ENABLED"] = "false"
os.environ["CONSOLE_RETENTION_JOB_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from service.core.config import get_settings  # noqa: E402
from service.main import create_app  # noqa: E402
from service.services.pipeline import MANAGER  # noqa: E402
from src.pipeline import TIER_DISCLAIMERS, context_tiers  # noqa: E402


def lines_for(tiers):
    return list(dict.fromkeys(TIER_DISCLAIMERS[t] for t in TIER_DISCLAIMERS if t in tiers))


get_settings.cache_clear()
rows = []
with TestClient(create_app(), raise_server_exceptions=False) as client:
    pipeline = MANAGER.state.pipeline
    original = pipeline.answer
    seen = {}

    def recording(question, *a, **k):
        seen["answer"] = original(question, *a, **k)
        return seen["answer"]

    pipeline.answer = recording
    for n, (key, question) in enumerate(QUESTIONS, 1):
        seen.clear()
        r = client.post("/api/v1/query", json={"question": question, "bypass_cache": True})
        api = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"raw": r.text}
        ans = seen.get("answer")
        row = {"run": n, "key": key, "http": r.status_code}
        if ans is None or r.status_code != 200:
            row["kind"] = "http_error"
        else:
            text = api["answer_markdown"]
            outcome = ans.verification_outcome
            if ans.error == "relevance_gate":
                kind, required = "gate_refusal", []
            elif outcome == "withheld":
                kind, required = "withheld", lines_for(context_tiers(ans.context))
            elif not ans.generated:
                kind, required = "provider_failed", []
            else:
                kind = "shown"
                required = lines_for(ans.sections_included or context_tiers(ans.context))
                # The API's own obligation must agree with the pipeline's.
                row["api_required_agrees"] = sorted(api["disclaimers"]["required"]) == sorted(required)
            row.update(kind=kind, outcome=outcome, refused_by=ans.refused_by, error=ans.error,
                       sections=list(ans.sections_included), context_tiers=list(context_tiers(ans.context)),
                       added=ans.disclaimers_added, text_equal=(text == ans.answer),
                       missing=[l[:60] for l in required if l not in text])
        row["fail"] = bool(row.get("missing")) or row.get("text_equal") is False \
            or row.get("api_required_agrees") is False or row["kind"] == "http_error"
        rows.append(row)
        record = {"row": row, "api": api,
                  "pipeline": {k: v for k, v in vars(ans).items()} if ans is not None else None}
        name = f"run_{n:02d}_{key}{'_FAIL' if row['fail'] else ''}.json"
        (OUT / name).write_text(json.dumps(record, default=str, ensure_ascii=False, indent=1), encoding="utf-8")
        print(n, key, row.get("kind"), row.get("outcome"), row.get("refused_by"), "FAIL" if row["fail"] else "ok", flush=True)
    pipeline.answer = original

(OUT / "summary.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
print("DONE", sum(r["fail"] for r in rows), "failing of", len(rows))
