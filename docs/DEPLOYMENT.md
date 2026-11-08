# ClinicalRAG Console — deployment

Single VM, Docker Compose, TLS at the host. Written for someone who has the
repository and a fresh Ubuntu machine and nothing else.

What you are deploying: an API container (FastAPI, one worker, ~2.7 GB
resident under load), a web container (nginx serving a static bundle),
Postgres and Redis. Only the web container's port is published.

---

## 0. What this needs

| | Minimum | Why |
|---|---|---|
| CPU | 4 cores | The cross-encoder is the dominant stage and is CPU-bound. `CONSOLE_MAX_CONCURRENCY` is set to the core count; above it the threads contend. |
| RAM | 8 GB | Measured peak RSS for the API under 10 concurrent users was **2.68 GB**, Postgres and Redis are capped at 1 GB and 384 MB, and the index build (if done on the same box) peaks at ~2.1 GB. |
| Disk | 20 GB | Index artefacts ~660 MB (FAISS 125 MB + chunk metadata 221 MB + BM25 313 MB), corpus ~76 MB, images ~2.5 GB, the rest is headroom for Postgres and logs. |
| Python | 3.11 | For building the index on the host. `faiss-cpu` and `torch` wheels are not reliably available on 3.13+. |

There is no GPU requirement and no GPU benefit worth the cost: the two models
are 22 M parameters each.

---

## 1. First deployment

### 1.1 The index is built on the host, not in the container

The container mounts the index read-only. It is built once, outside Docker,
and this is deliberate — see [ADR 0006](adr/0006-concurrency-model.md) and
§5 below.

```bash
git clone <repo> clinicalrag && cd clinicalrag
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# The corpus is in the repository (data/documents, ~76 MB, 4,167 files), so
# this does not need the network. Takes ~36 minutes, almost all of it
# embedding; it checkpoints and resumes, so an interrupted run continues.
python scripts/build_index.py

# Confirm what you built before serving it.
python scripts/corpus_report.py
```

Expect `4,167 documents / 85,153 chunks` and five tiers. If those numbers
differ, the corpus on disk differs from the one every published metric was
measured on, and the metrics in the README no longer describe this
deployment.

### 1.2 Configuration

```bash
cp .env.example .env
```

Then, at minimum:

```bash
# A real password. Compose refuses to start without one rather than
# defaulting to something guessable.
python -c "import secrets; print(secrets.token_urlsafe(24))"   # -> POSTGRES_PASSWORD

# Tokens. Generate the token, store the HASH.
TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
echo "admin token (give this to the operator, store it nowhere else): $TOKEN"
python -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest())" "$TOKEN"
# -> CONSOLE_ADMIN_TOKEN_HASHES
```

`CONSOLE_ENVIRONMENT=production` makes `Settings` **refuse to start** without
both token lists. That is intentional: open viewer mode is a development
convenience and must not be able to reach production by someone forgetting a
variable.

Set `CONSOLE_CORS_ORIGINS` to the exact public origin (`https://console.example.org`).
No wildcard is accepted.

### 1.3 Start

```bash
docker compose up -d --build
docker compose logs -f migrate   # must exit 0 before the API is useful
docker compose ps
```

The API is not ready immediately. It loads the bi-encoder, the cross-encoder,
the FAISS index and the BM25 pickle, then runs one query through both models
to warm them. **Measured: 24–36 seconds.** `/readyz` returns 503 until that is
done, which is what a load balancer should watch.

```bash
curl -s localhost:8080/readyz | python3 -m json.tool
```

### 1.4 Model cache warm-up

The two transformer models (~90 MB total) are **not** baked into the image.
They download on first start into the `hf_models` volume.

This is a deliberate trade and it has a consequence: **the first start needs
outbound HTTPS to huggingface.co.** On a network where that is blocked, warm
the cache before going offline:

```bash
# Downloads into the named volume via a throwaway container.
docker compose run --rm --entrypoint python api -c "
from sentence_transformers import SentenceTransformer, CrossEncoder
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
print('model cache warm')
"
docker volume inspect clinicalrag-console_hf_models
```

Why not bake them in: the index is built with one specific embedding model,
and a model that travels with the image can silently differ from the one the
index was built with. Every vector would then be computed by a different
model than the ones it is compared against — which degrades retrieval quietly
rather than failing. The volume makes the pairing an explicit deployment step.

---

## 2. TLS

Nginx inside the web container does **not** terminate TLS. Certificate renewal
inside an application image means rebuilding the image to rotate a
certificate. Terminate at the host.

```bash
sudo apt install -y caddy
```

`/etc/caddy/Caddyfile`:

```
console.example.org {
    encode gzip
    reverse_proxy localhost:8080

    header {
        # Set here, where TLS is actually terminated. Sending HSTS from a
        # plain-HTTP origin is meaningless, and sending it before a
        # certificate works locks browsers out of the site.
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
}
```

```bash
sudo systemctl reload caddy
```

Then bind the published port to localhost only, so the plain-HTTP port is not
reachable from outside:

```yaml
# docker-compose.override.yml
services:
  web:
    ports: ["127.0.0.1:8080:8080"]
```

Finally, uncomment the HSTS line in `deploy/nginx.conf` only if you are
**not** setting it at the terminator — two `Strict-Transport-Security` headers
is a configuration error, not belt and braces.

---

## 3. Backup and restore

### What is worth backing up, and what is not

| | Back up? | Why |
|---|---|---|
| Postgres (`query_log`, `feedback`, `eval_run`) | **Yes** | Feedback is the only human judgement of answer quality this project has, and it cannot be regenerated. |
| `data/documents/`, `data/manifests/` | In git | Already version-controlled; a clone restores them. |
| `data/indexes/` | No | Rebuildable from the corpus in ~36 minutes, deterministically. Backing up 660 MB of derived data to avoid 36 minutes is the wrong trade. |
| Redis | No | Cached answers and rate-limit counters. All disposable; a cold cache is a slow minute, not an incident. |
| `hf_models` volume | Optional | Re-downloadable, unless the host has no egress — see §1.4. |

### Backup

```bash
#!/usr/bin/env bash
# /usr/local/bin/clinicalrag-backup.sh
set -euo pipefail
cd /opt/clinicalrag
mkdir -p backups
STAMP=$(date -u +%Y%m%dT%H%M%SZ)

# Custom format (-Fc), which pg_restore can filter and parallelise.
docker compose exec -T postgres pg_dump \
    -U "${POSTGRES_USER:-console}" -d "${POSTGRES_DB:-clinicalrag}" -Fc \
  > "backups/clinicalrag_${STAMP}.dump"

# Verify the dump is readable. An unverified backup is a hope.
pg_restore --list "backups/clinicalrag_${STAMP}.dump" > /dev/null \
  || { echo "dump is unreadable" >&2; exit 1; }

find backups -name 'clinicalrag_*.dump' -mtime +30 -delete
echo "backed up to backups/clinicalrag_${STAMP}.dump"
```

```bash
sudo crontab -e
# 17 3 * * *  /usr/local/bin/clinicalrag-backup.sh >> /var/log/clinicalrag-backup.log 2>&1
```

Note the retention interaction: `CONSOLE_LOG_RETENTION_DAYS` defaults to 30
and the backups above are also kept 30 days, so a 35-day-old query row exists
in no backup. That is the intended privacy posture, not an oversight — if you
lengthen one, decide deliberately whether to lengthen the other.

### Restore

```bash
docker compose stop api
docker compose exec -T postgres psql -U console -d postgres \
  -c "DROP DATABASE IF EXISTS clinicalrag;" -c "CREATE DATABASE clinicalrag;"
docker compose exec -T postgres pg_restore -U console -d clinicalrag --no-owner \
  < backups/clinicalrag_20261109T031700Z.dump
docker compose run --rm migrate      # bring the schema to head
docker compose start api
```

Nothing in the serving path reads Postgres, so a restore can be taken at
leisure — the service answers questions throughout.

---

## 4. Rolling out an index update

The point of this procedure: **the old index keeps serving until the new one
has proven it loads and answers.**

```bash
# 1. Build into a NEW directory. Never in place: the running container has
#    the current one mapped and mid-flight requests are reading it.
INDEX_DIR=./data/indexes_new python scripts/build_index.py
python scripts/corpus_report.py          # sanity-check the counts

# 2. Mount the new directory alongside the old one.
cat >> docker-compose.override.yml <<'YAML'
services:
  api:
    volumes:
      - ./data/indexes_new:/app/data/indexes_new:ro
YAML
docker compose up -d api                 # ~36 s of unreadiness

# 3. Swap. The API loads the new index, runs a known-answerable question
#    against it, and promotes it in a single assignment only if that passes.
curl -s -X POST -H "Authorization: Bearer $ADMIN" \
     -H 'content-type: application/json' \
     -d '{"index_dir": "/app/data/indexes_new"}' \
     https://console.example.org/api/v1/admin/reload-index | python3 -m json.tool
```

`{"swapped": true}` with a new `index_version` means it is live. **`{"swapped":
false}` means nothing changed** — the previous index served every request
throughout and there is nothing to undo.

```bash
# 4. Verify, then promote the directory names so the next restart picks it up.
curl -s -H "Authorization: Bearer $ADMIN" \
     https://console.example.org/api/v1/admin/runtime \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['index_version'], d['chunks'])"

docker compose stop api
mv data/indexes data/indexes_previous     # KEEP it: this is the rollback
mv data/indexes_new data/indexes
docker compose up -d api
```

Keep `data/indexes_previous` until the new index has served real traffic for a
day. Rolling back is then one reload call, documented in
[RUNBOOK.md §5](RUNBOOK.md).

**The cache needs no action.** Every key includes `index_version`, so a new
index has a new key space and the old entries become unreachable. Entries for
an index you roll *back* to are still valid, which is correct: they were
produced by exactly that index, config and prompt.

---

## 5. Scaling

Scale **out**, not up. One worker process per container is deliberate: the
models are ~2.4 GB resident and load per process, so a second worker in the
same container doubles memory for no throughput gain on a CPU-bound stage.

```yaml
# docker-compose.override.yml
services:
  api:
    deploy:
      replicas: 3
```

and in `deploy/nginx.conf`, replace the single upstream entry with one per
replica (or put a real load balancer in front).

Two things to know before you do:

1. **The rate limiter needs Redis to be global.** The in-memory fallback is
   per process, so three containers each enforce their own budget and the
   effective limit is three times the configured one. With `CONSOLE_REDIS_URL`
   set, the counters are shared and the limit means what it says.
2. **The LLM quota does not scale with containers.** Three API containers
   share one provider quota, so more replicas reach the per-minute limit
   faster. Replicas help `/retrieve`, which is CPU-bound and local; they do
   not help `/query` past the quota.

### Measured capacity, one container, 4 workers

From `evaluation/results/load_test.json` — see §9 of the console report for
the full table. `/retrieve` held sub-second p50 to 5 concurrent users with no
shedding; `/query` saturates far earlier because each request holds a worker
for seconds. This is a single-VM educational deployment, not a service sized
for public traffic, and that is stated in the limitations.

---

## 6. What this deployment does not have

Stated plainly, because a deployment document that omits these invites
someone to assume they are handled.

- **No SSO or OIDC.** Two roles, hashed bearer tokens from the environment.
  A token is shared by everyone who holds it; there is no user identity, no
  audit trail per person, and no revocation beyond removing a hash and
  restarting. Out of scope by decision — [ADR 0005](adr/0005-auth-model.md).
- **The parity and integration tests do not run in CI.** They need the real
  85,000-chunk index (~660 MB of build artefacts, not in the repository) and
  ~36 minutes to build it. They are a **local release gate**: run
  `pytest -m integration` against a built index before tagging, and record the
  result. CI asserts the tests still exist and are only deselected, never
  deleted.
- **No multi-region, no autoscaling, no CDN.** One VM.
- **No clinical validation of any kind.** No oncologist has reviewed the
  answers this system produces. It is an educational and research tool, which
  is what its banner, its footer and every generated answer's closing line
  say.
- **Free-tier LLM quota cannot sustain real traffic.** With a free-tier key,
  `/query` is rate limited by the provider long before the service's own
  limits engage. `/retrieve` has no such constraint, which is why the Compare
  page — the project's main demonstration — deliberately uses it.
