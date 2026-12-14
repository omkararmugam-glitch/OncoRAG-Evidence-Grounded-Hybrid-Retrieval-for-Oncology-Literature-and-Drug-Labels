# Deploying the demo on a free host

For the real deployment (your full index, Postgres, Redis, TLS) use [`DEPLOYMENT.md`](DEPLOYMENT.md). This page is only for putting the **demo** (21 public-domain documents, `docker-compose.demo.yml`) somewhere a reviewer can click. **Not tested on any hosted provider**: no step below has been followed on a free host. The stack has only been built and run with Docker Desktop on a Windows laptop (retrieval only, and Gemini per question).

## What it needs
| | Retrieval only (default) | With the local model (not recommended) |
|---|---|---|
| RAM | about 4 GB | about 8 GB |
| Disk | about 8 GB (images and retrieval models) | about 12 GB |
| Speed on CPU | seconds per question | minutes per answer |

A host with 1 to 2 GB of RAM will not start it. A free Arm or x86 virtual machine of the size above (for example Oracle Cloud's Always Free tier; check its current limits) is enough. For written answers on a free host, use a free-tier Gemini key instead of the local model: it is far faster.

## Steps (a fresh Linux VM)
```bash
curl -fsSL https://get.docker.com | sh
git clone <your repository> && cd clinicalrag
# retrieval only, no key (the default):
sudo docker compose -f docker-compose.demo.yml up -d --build
# or written answers with a free Gemini key (put both lines in .env, never in git):
#   GEMINI_API_KEY=...
#   DEMO_LLM_PROVIDER=gemini
```
The port is bound to `127.0.0.1:8080`. To show it to others, put a TLS reverse proxy in front (for example Caddy: `caddy reverse-proxy --from your.domain --to 127.0.0.1:8080`) and open ports 80 and 443 only.

## Before you share the link
- The demo has **no login and no per-user limit beyond the built-in per-IP rate limit**. With a Gemini key, anyone with the link spends your quota.
- It logs question hashes, not question text.
- It is an educational tool, not medical advice; the banner says so and must stay.
