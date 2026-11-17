# Commands: build, demo, test, dashboard, back up

All commands run from the `clinicalrag` folder. Windows PowerShell shown; Python 3.11 or 3.12.

> **Python on this machine.** `.venv\Scripts\python.exe` could not load `faiss` here (a Windows Application Control policy blocks its DLL). Every v1.2.1 measurement was run with the system Python 3.12 (`C:\Users\Omkar\AppData\Local\Programs\Python\Python312\python.exe`). On another machine, use your own environment with `requirements.txt` installed.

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
