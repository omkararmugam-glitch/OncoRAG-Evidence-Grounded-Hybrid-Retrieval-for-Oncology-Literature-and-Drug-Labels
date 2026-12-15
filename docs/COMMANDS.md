# Commands: build, demo, test, dashboard, back up

All commands run from the `clinicalrag` folder. Windows PowerShell shown; Python 3.11 or 3.12.

> **Python on this machine.** A Windows Application Control policy blocks the `faiss` DLL for one interpreter at a time: during v1.2.1 it blocked `.venv\Scripts\python.exe` and the system Python 3.12 ran everything; during the v1.3 close-out it blocked the system Python 3.12 and `.venv` ran everything. Check with `python -c "import faiss"` and use whichever interpreter imports it; nothing in the code depends on which. Scripts that use f-strings with backslashes (`scripts/title_issues.py`) need Python 3.12.

## Build the index
```powershell
copy .env.example .env                   # set GEMINI_API_KEY (free tier is enough for answers; the build needs no key)
python scripts/build_index.py            # ~35 min for 81,329 chunks; embeddings are checkpointed, re-running resumes
python scripts/index_integrity.py        # substring, metadata and FAISS/BM25 alignment checks on every chunk
```
Output: `data/indexes/` (`faiss.index`, `bm25.pkl`, `chunk_metadata.json`, `ingestion_manifest.json`). Expected: 4,170 documents, 81,329 chunks, index version `857e37f9dd71bb68`.

## Run the terminal demo
```powershell
python scripts/query.py "What is CAR T-cell therapy?"     # one question
python scripts/query.py                                   # interactive; :context shows the text sent to the model
```

## Advanced modes (experimental, opt-in)
```powershell
python scripts/query.py --mode agentic "What dose of imatinib is described for CML?"   # also: adaptive, corrective, full; default classic
python scripts/check_numpy_parity.py      # only if Windows blocks the FAISS DLL: proves the numpy fallback matches FAISS
python scripts/router_accuracy.py         # router against the 40 pre-labelled questions
python scripts/run_advanced_modes.py      # all arms over both question sets; resumable, cached model calls
python scripts/judge_advanced.py list 0 15  # distinct answers that still need a hand verdict; then: judge_advanced.py write
python scripts/build_advanced_report.py   # scores every arm with score_v13.py and writes the tables
```
In the dashboard the Ask page has a **Mode** selector (default Classic) and shows a **Trace** panel for any other mode. The API field is `mode`.

## Choose the model (Gemini or a local one)
Default is Gemini (`GEMINI_API_KEY`, `LLM_PROVIDER=gemini` in `.env`). A local model needs no key, but it is **not recommended** and needs `--allow-experimental` (CLI) or `ALLOW_EXPERIMENTAL=1` (server, then the dashboard offers it): it passed far fewer questions and showed one reversed claim ([`PROVIDER_COMPARISON.md`](../evaluation/results/PROVIDER_COMPARISON.md)).
```powershell
winget install Ollama.Ollama            # Windows; other systems: https://ollama.com/download
ollama pull qwen2.5:3b                  # about 2 GB
python scripts/query.py --allow-experimental --provider ollama "What is CAR T-cell therapy?"   # not recommended
```
To make it the default set `LLM_PROVIDER=ollama`. Settings: `OLLAMA_MODEL` (default `qwen2.5:3b`), `OLLAMA_BASE_URL`, `OLLAMA_NUM_CTX` (12288; a smaller value silently drops prompt text, so truncation is reported as a failure), `OLLAMA_TIMEOUT` seconds. The API field is `provider` (`gemini` or `ollama` only). An unavailable provider is never replaced by another one. On CPU, expect minutes per answer.

Every model call goes through one disk cache (`data/cache/llm/`, gitignored; it stores answer text). `LLM_CACHE=0` turns it off; `bypass_cache` on a request skips reading it. Batch runs also use `LLM_MIN_INTERVAL` (seconds between calls), `LLM_MAX_RETRIES` (429/503, exponential backoff with jitter) and `LLM_MAX_CALLS`. `LLM_PRICE_TABLE` points to a JSON file `{"provider/model": [usd_per_1M_input, usd_per_1M_output]}`; unlisted models cost 0.

`python scripts/check_default_parity.py` (see its docstring) shows the default mode sends the same prompts and returns the same answers as `main`.

## Usage and cost
Every `/query` response has `usage` (calls, cache, retries, tokens, estimated cost). Totals per mode and per provider: the dashboard's **Usage** page, or `GET /api/v1/usage?window_hours=24`. Prometheus: `console_llm_tokens_total`, `console_llm_cost_usd_total`, `console_llm_cache_total`, `console_llm_retries_total`, `console_llm_provider_failed_total`, `console_llm_call_seconds`. An existing Postgres needs `alembic upgrade head` for the `llm_usage` table; SQLite creates it on start.

## Run the tests
```powershell
python -m pytest tests -q                 # Python: 1,344 passed (174 integration tests are deselected by default), 2 xfailed
cd web
npm test                                  # vitest: 91
npm run typecheck ; npm run lint ; npm run api:check
npx playwright test                       # 90 specs, axe included (89 passed, 1 skipped on the last run)
```

## Start the dashboard
```powershell
python -m uvicorn service.main:app --port 8000
cd web ; npm run dev                      # open http://localhost:5173
```

## Back up the index and the cache outside the repository
```powershell
$dest = "D:\clinicalrag_backup\$(Get-Date -Format yyyyMMdd)"        # any folder outside the repo
New-Item -ItemType Directory -Force $dest | Out-Null
robocopy data\indexes "$dest\indexes" /E /XF embedding_checkpoint.*
robocopy data\cache   "$dest\cache"   /E
Get-ChildItem -Recurse "$dest\indexes" | Get-FileHash -Algorithm SHA256 | Export-Csv "$dest\indexes.sha256.csv"
```
Restore by copying the folders back into `data\` and running `python scripts/index_integrity.py`. `data\documents` is tracked in git and `data\indexes_v121pre` holds the pre-v1.2.1 index (index `c205d7ed539561b6`) if a rollback is needed: copy it over `data\indexes`.

## Demo stack (no API key, small public-domain corpus)
```powershell
docker compose -f docker-compose.demo.yml up --build                  # default: retrieval only, no key
docker compose -f docker-compose.demo.yml --profile llm up --build    # offers a local model too (not recommended)
```
Then open http://localhost:8080. The corpus is listed in `demo/corpus.txt`; the index is built inside the image.

## Fine-tuned reranker (opt-in)
```powershell
python scripts/finetune_reranker.py data    # needs Ollama with qwen2.5:3b
python scripts/finetune_reranker.py check   # leakage check
python scripts/finetune_reranker.py train   # CPU, or a free Colab GPU: clone, pip install -r requirements.txt, run this line
python scripts/finetune_reranker.py eval
python scripts/reranker_e2e.py run          # then `list`, hand verdicts in evaluation/reranker/verdicts.json, `report`; needs Gemini
$env:RERANKER="finetuned"; python scripts/query.py "..."   # default is base
```
