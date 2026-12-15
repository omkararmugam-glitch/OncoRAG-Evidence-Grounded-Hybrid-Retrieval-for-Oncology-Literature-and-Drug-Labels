"""Default-mode parity: the same questions, the same index, a deterministic stand-in model, two code trees.

No model is called. For each question it records a hash of every prompt the pipeline sent and of the answer
it returned. Run once per tree and compare:

    git worktree add ../baseline main
    python scripts/check_default_parity.py run --code ../baseline --out base.json
    python scripts/check_default_parity.py run --code . --out here.json
    python scripts/check_default_parity.py compare base.json here.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTION_FILES = ("evaluation/final_battery.json", "evaluation/v13_heldout.json")


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def questions() -> list[str]:
    found: list[str] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("question"), str):
                found.append(node["question"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for name in QUESTION_FILES:
        walk(json.loads((ROOT / name).read_text(encoding="utf-8")))
    return list(dict.fromkeys(found))


def run(code: Path, out: Path) -> None:
    os.environ["LLM_CACHE"] = "0"
    os.environ.setdefault("INDEX_DIR", str(ROOT / "data" / "indexes"))
    os.environ.setdefault("DOCUMENTS_DIR", str(ROOT / "data" / "documents"))
    sys.path.insert(0, str(code.resolve()))
    from src.llm_provider import LLMProvider, LLMResponse
    from src.pipeline import RAGPipeline

    class StandIn(LLMProvider):
        name = "stand-in"
        model = "stand-in"

        def is_available(self):
            return True

        def generate(self, system_prompt, user_prompt):
            self.prompts.append(digest(system_prompt, user_prompt))
            return LLMResponse(text="## Direct Answer\nThe sources describe this [1].\n\n## Sources\n[1]",
                               provider=self.name, model=self.model)

    provider = StandIn()
    pipeline = RAGPipeline(provider=provider)
    rows = {}
    for number, question in enumerate(questions(), 1):
        provider.prompts = []
        answer = pipeline.answer(question)
        rows[question] = {"prompts": provider.prompts, "answer": digest(answer.answer or ""),
                          "error": answer.error,
                          "context": [b.number for b in answer.context.blocks] if answer.context else []}
        if number % 20 == 0:
            print(number, "done", flush=True)
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(len(rows), "questions written to", out)


def compare(first: Path, second: Path) -> int:
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (first, second))
    different = sorted(q for q in a.keys() | b.keys() if a.get(q) != b.get(q))
    for q in different:
        print("DIFFERS:", q)
    print(f"{len(a.keys() | b.keys()) - len(different)} identical, {len(different)} different")
    return 1 if different else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("run")
    one.add_argument("--code", type=Path, required=True)
    one.add_argument("--out", type=Path, required=True)
    two = commands.add_parser("compare")
    two.add_argument("first", type=Path)
    two.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.command == "compare":
        raise SystemExit(compare(args.first, args.second))
    run(args.code, args.out)
