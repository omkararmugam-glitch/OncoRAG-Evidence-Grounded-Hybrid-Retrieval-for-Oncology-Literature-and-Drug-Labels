"""
evaluation/results/release_manifest.json: what exactly was frozen.

Every later number in the sign-off is a statement about THIS corpus, THIS
index, THESE settings and THESE prompts. The manifest records them so a number
can be traced to the thing it measured, and so a re-run that produces a
different number can first check whether it ran against the same thing.

Recorded:
  corpus hash     sha256 over every cleaned document's path and content hash
  index version   the project's single definition (src/index_identity.py)
  config          every scalar setting, with anything that could hold a
                  credential or a connection string left out
  models          embedding, reranker and generation model names
  prompt version  the same hash the service stamps on every response
  code            the git commit, and whether the tree was clean
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
_SECRET = re.compile(r"key|token|secret|password|dsn|database_url|credential",
                     re.IGNORECASE)


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=CONFIG.project_root,
                              capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def corpus_hash() -> dict:
    digest = hashlib.sha256()
    by_tier: dict[str, int] = {}
    files = sorted(CONFIG.documents_dir.rglob("*.md"))
    for path in files:
        relative = path.relative_to(CONFIG.documents_dir).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\x00")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
        tier = relative.split("/", 1)[0]
        by_tier[tier] = by_tier.get(tier, 0) + 1
    return {"sha256": digest.hexdigest(), "documents": len(files),
            "documents_by_tier": dict(sorted(by_tier.items())),
            "method": "sha256 over each cleaned document's relative path and "
                      "the sha256 of its bytes, in sorted path order"}


def index_identity() -> dict:
    import faiss

    from src.index_identity import compute_index_version

    index = faiss.read_index(str(CONFIG.faiss_index_path))
    return {"index_version": compute_index_version(index.ntotal),
            "vectors": int(index.ntotal), "dimension": int(index.d),
            "faiss_index_bytes": CONFIG.faiss_index_path.stat().st_size}


def prompt_identity() -> dict:
    from service.core.cache import prompt_version
    from src import llm_provider

    prompts = {name: value for name, value in vars(llm_provider).items()
               if name.endswith("_PROMPT") and isinstance(value, str)}
    return {
        "prompt_version": prompt_version(*[prompts[k] for k in sorted(prompts)]),
        "prompts": {name: {"sha256": hashlib.sha256(
            text.encode("utf-8")).hexdigest()[:16], "characters": len(text)}
            for name, text in sorted(prompts.items())},
        "note": "prompt_version here hashes every *_PROMPT constant in "
                "src/llm_provider.py in name order. The service's own "
                "prompt_version is recorded separately when it differs in "
                "which prompts it includes.",
    }


def config_values() -> dict:
    values: dict = {}
    for field in dataclasses.fields(CONFIG):
        if _SECRET.search(field.name):
            continue
        value = getattr(CONFIG, field.name)
        if isinstance(value, Path):
            try:
                value = value.relative_to(CONFIG.project_root).as_posix()
            except ValueError:
                continue          # a path outside the project is machine-local
        if isinstance(value, (str, int, float, bool)) or value is None:
            values[field.name] = value
        elif isinstance(value, (list, tuple)) and all(
                isinstance(v, (str, int, float, bool)) for v in value):
            values[field.name] = list(value)
    return dict(sorted(values.items()))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="v1.0-rc")
    args = parser.parse_args()

    status = git("status", "--porcelain", "--untracked-files=no", "--", ".")
    manifest = {
        "release": args.tag,
        "written_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "code": {
            "commit": git("rev-parse", "HEAD"),
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "tracked_files_modified": len([l for l in status.splitlines() if l]),
        },
        "corpus": corpus_hash(),
        "index": index_identity(),
        "models": {
            "embedding": CONFIG.embedding_model,
            "reranker": getattr(CONFIG, "cross_encoder_model", None),
            "generation_provider": CONFIG.llm_provider,
            "generation_model": CONFIG.gemini_model,
            "generation_model_note": (
                "The configured name may be an alias; the provider's 429 "
                "responses in this project name the served model as "
                "gemini-3.5-flash-lite."),
        },
        "prompts": prompt_identity(),
        "config": config_values(),
        "defaults_that_matter": {
            "VERIFY_ANSWERS": CONFIG.verify_answers,
            "VERIFY_REGENERATE_ONCE": CONFIG.verify_regenerate_once,
            "VERIFY_WITHHOLD_ON_FAILURE": CONFIG.verify_withhold_on_failure,
            "SELF_CORRECTION": CONFIG.self_correction,
        },
    }
    out = RESULTS / "release_manifest.json"
    out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    print(f"  commit {manifest['code']['commit'][:10]}  "
          f"corpus {manifest['corpus']['sha256'][:12]} "
          f"({manifest['corpus']['documents']} documents)  "
          f"index {manifest['index']['index_version']} "
          f"({manifest['index']['vectors']} vectors)")
    print(f"  prompts {manifest['prompts']['prompt_version']}  "
          f"config values {len(manifest['config'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
