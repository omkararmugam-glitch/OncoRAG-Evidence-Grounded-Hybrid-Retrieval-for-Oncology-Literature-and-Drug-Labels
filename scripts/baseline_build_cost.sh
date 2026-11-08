#!/usr/bin/env bash
# Rebuild ONLY the 24 pre-scale documents, into a throwaway index, to recover
# the per-stage build cost of the small corpus on THIS machine.
#
#   bash scripts/baseline_build_cost.sh
#
# WHY THIS IS NEEDED. The scale report wants a before/after build-cost table,
# and the pre-scale build never recorded per-stage timings - that
# instrumentation was added as part of the scale-up. The artefact SIZES were
# recoverable (the old index files were still on disk when the snapshot was
# taken), but the TIMES were not.
#
# Re-measuring them now, on the same machine, is better than leaving the
# column empty and better than quoting a number from a different machine. It is
# not a perfect reconstruction and should not be presented as one: the code has
# changed since (checkpointed embedding, per-stage instrumentation), so this
# measures "today's builder on the old corpus", not "the old builder on the old
# corpus". That is the comparison that isolates CORPUS SIZE as the variable,
# which is what the table is for.
#
# Nothing in data/indexes/ is touched: this writes to a temporary directory and
# the document set is assembled from the baseline manifest.

set -eu
cd "$(dirname "$0")/.." || exit 1
PY=./.venv/Scripts/python.exe

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "Assembling the 24 pre-scale documents from the baseline manifest ..."
"$PY" - "$WORK" <<'PYEOF'
import json
import shutil
import sys
from pathlib import Path

work = Path(sys.argv[1])
root = Path.cwd()
manifest = json.loads(
    (root / "evaluation" / "baseline_small" / "ingestion_manifest_v1_small.json")
    .read_text(encoding="utf-8")
)
copied = 0
missing = []
for document_id in sorted(manifest["documents"]):
    tier, stem = document_id.split("/", 1)
    source = root / "data" / "documents" / tier / f"{stem}.md"
    if not source.exists():
        missing.append(document_id)
        continue
    target = work / "documents" / tier / f"{stem}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    copied += 1
print(f"  copied {copied} document(s)")
if missing:
    print(f"  MISSING {len(missing)}: {missing}")
    raise SystemExit(1)
PYEOF

echo
echo "Building the pre-scale corpus into a throwaway index ..."
DOCUMENTS_DIR="$WORK/documents" \
INDEX_DIR="$WORK/indexes" \
  "$PY" scripts/build_index.py \
    --report evaluation/results/scale_build_baseline.json \
    --shard-size 4000 \
  2>&1 | grep -v "Batches:" | sed -n '/SCALE MEASUREMENT/,$p'

echo
echo "Wrote evaluation/results/scale_build_baseline.json"
