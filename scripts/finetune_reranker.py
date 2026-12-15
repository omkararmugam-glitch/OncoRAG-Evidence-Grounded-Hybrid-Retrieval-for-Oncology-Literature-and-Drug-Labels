"""Fine-tune the cross-encoder on corpus-only pairs, and measure it. See evaluation/reranker/plan.md.

  python scripts/finetune_reranker.py data      questions for sampled chunks (local model), then hard negatives
  python scripts/finetune_reranker.py check     leakage check; exits 1 if anything leaks
  python scripts/finetune_reranker.py train     -> data/reranker/model (CPU or GPU, runs on free Colab)
  python scripts/finetune_reranker.py eval      base against fine-tuned on the 125 questions' test half
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

EVAL = ROOT / "evaluation"
WORK = EVAL / "reranker"
QUESTIONS = WORK / "train_questions.jsonl"   # committed: chunk ids and questions
PAIRS = ROOT / "data" / "reranker" / "pairs.jsonl"
MODEL = ROOT / "data" / "reranker" / "model"
SYNTHETIC = EVAL / "results" / "v13_synthetic_results.json"
HP = {"seed": 13, "chunks": 1500, "min_tokens": 60, "negatives_bm25": 2, "negatives_dense": 2, "epochs": 2,
      "batch_size": 32, "learning_rate": 2e-5, "max_length": 512, "val_share": 10, "question_model": "qwen2.5:3b"}
PROMPT = ("Write ONE question that a person could ask which this passage answers. Name the cancer, drug or test the "
          "passage is about, so the question makes sense on its own. Reply with the question only.")


# ------------------------------------------------------------- leakage
def tokens(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"[a-z0-9]+", text.lower()))


def jaccard(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def walk(node, found: dict) -> None:
    if isinstance(node, dict):
        for key in ("question", "query"):
            if isinstance(node.get(key), str):
                found["questions"].add(node[key])
        for key in ("document", "document_id", "expected_document"):
            if isinstance(node.get(key), str):
                found["documents"].add(node[key].removesuffix(".md"))
        for value in node.values():
            walk(value, found)
    elif isinstance(node, list):
        for value in node:
            walk(value, found)


def evaluation_items() -> dict:
    """Every question and source document named in any evaluation file."""
    found: dict = {"questions": set(), "documents": set()}
    for path in [*EVAL.glob("*.json"), SYNTHETIC]:
        walk(json.loads(path.read_text(encoding="utf-8")), found)
    return found


def leaks(training: list[dict], items: dict, threshold: float = 0.8) -> list[str]:
    eval_tokens = [(q, tokens(q)) for q in items["questions"]]
    problems = []
    for row in training:
        mine = tokens(row["question"])
        for question, theirs in eval_tokens:
            if jaccard(mine, theirs) > threshold:
                problems.append(f"{row['chunk_id']}: {row['question']!r} is near {question!r}")
                break
        if row["document_id"] in items["documents"]:
            problems.append(f"{row['chunk_id']}: document {row['document_id']} is an evaluation source")
    return problems


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def check() -> int:
    training, items = read_jsonl(QUESTIONS), evaluation_items()
    problems = leaks(training, items)
    for line in problems[:20]:
        print("LEAK:", line)
    print(f"{len(training)} training questions against {len(items['questions'])} evaluation questions and "
          f"{len(items['documents'])} evaluation documents: {len(problems)} leaks")
    return 1 if problems or not training else 0


# ------------------------------------------------------------- data
def sample_chunks(chunks: list, excluded: set, count: int, seed: int) -> list:
    """One chunk per document, spread evenly over the source tiers."""
    by_tier: dict[str, dict[str, list]] = {}
    for chunk in chunks:
        if chunk.document_id not in excluded and chunk.token_count >= HP["min_tokens"]:
            by_tier.setdefault(chunk.source_tier, {}).setdefault(chunk.document_id, []).append(chunk)
    rng = random.Random(seed)
    queues = []
    for tier in sorted(by_tier):
        documents = sorted(by_tier[tier])
        rng.shuffle(documents)
        queues.append([rng.choice(by_tier[tier][d]) for d in documents])
    picked: list = []
    while len(picked) < count and any(queues):
        for queue in queues:
            if queue and len(picked) < count:
                picked.append(queue.pop())
    return picked


def data() -> int:
    from rag.orchestrator.numpy_index import load_retriever
    from src.config import CONFIG
    from src.hybrid_retrieval import HybridRetriever
    from src.llm_provider import provider_by_name

    retriever = load_retriever(CONFIG) or HybridRetriever.load(CONFIG)
    items = evaluation_items()
    os.environ["ALLOW_EXPERIMENTAL"] = "1"      # this script exists to use the local model
    provider = provider_by_name("ollama", CONFIG)
    if provider.name != "ollama":
        raise SystemExit(provider.reason)
    if provider.model != HP["question_model"]:
        raise SystemExit(f"OLLAMA_MODEL is {provider.model}; the plan says {HP['question_model']}")
    picked = sample_chunks(retriever.vector_index.chunks, items["documents"], HP["chunks"], HP["seed"])
    done = {row["chunk_id"] for row in read_jsonl(QUESTIONS)}
    eval_tokens = [tokens(q) for q in items["questions"]]
    WORK.mkdir(parents=True, exist_ok=True)
    with QUESTIONS.open("a", encoding="utf-8") as out:
        for number, chunk in enumerate(picked, 1):
            if chunk.chunk_id in done:
                continue
            reply = provider.generate(PROMPT, chunk.for_indexing())
            question = (reply.text or "").strip().split("\n")[0].strip().strip('"')
            mine = tokens(question)
            if not reply.ok or not 20 <= len(question) <= 200 or "?" not in question or any(
                    jaccard(mine, theirs) > 0.8 for theirs in eval_tokens):
                continue
            out.write(json.dumps({"chunk_id": chunk.chunk_id, "document_id": chunk.document_id, "question": question},
                                 ensure_ascii=False) + "\n")
            out.flush()
            if number % 100 == 0:
                print(f"{number}/{len(picked)} chunks", flush=True)

    by_id = {chunk.chunk_id: chunk for chunk in retriever.vector_index.chunks}
    rows = read_jsonl(QUESTIONS)
    PAIRS.parent.mkdir(parents=True, exist_ok=True)
    with PAIRS.open("w", encoding="utf-8") as out:
        for number, row in enumerate(rows, 1):
            positive = by_id[row["chunk_id"]]
            negatives = []
            for search, wanted in ((retriever.retrieve_bm25, HP["negatives_bm25"]), (retriever.retrieve_vector, HP["negatives_dense"])):
                hard = [h.chunk for h in search(row["question"], top_k=20)
                        if h.chunk.document_id != row["document_id"] and h.chunk.for_indexing() not in negatives]
                negatives += [c.for_indexing() for c in hard[:wanted]]
            out.write(json.dumps({"document_id": row["document_id"], "question": row["question"],
                                  "positive": positive.for_indexing(), "negatives": negatives}, ensure_ascii=False) + "\n")
            if number % 200 == 0:
                print(f"negatives {number}/{len(rows)}", flush=True)
    print(f"{len(rows)} questions, pairs written to {PAIRS}")
    return 0


# ------------------------------------------------------------- train
def is_validation(document_id: str) -> bool:
    return int(hashlib.sha256(document_id.encode()).hexdigest(), 16) % HP["val_share"] == 0


def train() -> int:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from src.config import CONFIG

    if check():
        raise SystemExit("leakage check failed: not training")
    torch.manual_seed(HP["seed"])
    rng = random.Random(HP["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(CONFIG.cross_encoder_model)
    model = AutoModelForSequenceClassification.from_pretrained(CONFIG.cross_encoder_model).to(device)

    rows = read_jsonl(PAIRS)
    split = {"train": [], "val": []}
    for row in rows:
        split["val" if is_validation(row["document_id"]) else "train"].append(row)
    examples = [(r["question"], text, label) for r in split["train"]
                for text, label in [(r["positive"], 1.0), *((n, 0.0) for n in r["negatives"])]]

    def logits(pairs):
        batch = tokenizer([p[0] for p in pairs], [p[1] for p in pairs], padding=True, truncation="longest_first",
                          max_length=HP["max_length"], return_tensors="pt").to(device)
        return model(**batch).logits.squeeze(-1)

    def val_top1() -> float:
        model.eval()
        with torch.no_grad():
            right = sum(int(logits([(r["question"], t) for t in [r["positive"], *r["negatives"]]]).argmax()) == 0
                        for r in split["val"])
        return round(right / max(len(split["val"]), 1), 4)

    history = [{"epoch": 0, "val_top1": val_top1()}]
    print(history[-1], flush=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=HP["learning_rate"])
    for epoch in range(1, HP["epochs"] + 1):
        model.train()
        rng.shuffle(examples)
        total = 0.0
        for start in range(0, len(examples), HP["batch_size"]):
            batch = examples[start:start + HP["batch_size"]]
            target = torch.tensor([e[2] for e in batch], device=device)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(logits(batch), target)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += loss.item() * len(batch)
            if start // HP["batch_size"] % 25 == 0:
                print(f"epoch {epoch} {start}/{len(examples)} loss {loss.item():.3f}", flush=True)
        history.append({"epoch": epoch, "train_loss": round(total / len(examples), 4), "val_top1": val_top1()})
        print(history[-1], flush=True)
    MODEL.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(MODEL)
    tokenizer.save_pretrained(MODEL)
    (WORK / "training.json").write_text(json.dumps(
        {"base_model": CONFIG.cross_encoder_model, "hyperparameters": HP, "device": device,
         "train_questions": len(split["train"]), "val_questions": len(split["val"]), "train_pairs": len(examples),
         "history": history}, indent=1), encoding="utf-8")
    return 0


# ------------------------------------------------------------- eval
def halves(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """A fixed split of the 125 questions: (development, test)."""
    ordered = sorted(rows, key=lambda r: hashlib.sha256(r["question"].encode()).hexdigest())
    return ordered[0::2], ordered[1::2]


def evaluate() -> int:
    from rag.orchestrator.numpy_index import load_retriever
    from src.config import CONFIG
    from src.evaluation import wilson_interval
    from src.hybrid_retrieval import HybridRetriever
    from src.reranker import CrossEncoderReranker

    if not MODEL.exists():
        raise SystemExit(f"no fine-tuned model in {MODEL}; run `train` first")
    retriever = load_retriever(CONFIG) or HybridRetriever.load(CONFIG)
    test = halves(json.loads(SYNTHETIC.read_text(encoding="utf-8"))["rows"])[1]
    ranks: dict[str, list[int]] = {}
    for arm in ("base", "finetuned"):
        config = dataclasses.replace(CONFIG, reranker=arm)
        mine = copy.copy(retriever)
        mine.config, mine._reranker = config, CrossEncoderReranker(config)
        ranks[arm] = []
        for row in test:
            found = [r.chunk.chunk_id for r in mine.retrieve_hybrid(row["question"], top_k=config.rerank_candidates,
                                                                    use_reranker=True)]
            ranks[arm].append(found.index(row["chunk_id"]) + 1 if row["chunk_id"] in found else 0)

    result: dict = {"questions": len(test), "index": str(CONFIG.index_dir.name), "arms": {}}
    for arm, found in ranks.items():
        top5 = sum(0 < r <= 5 for r in found)
        low, high = wilson_interval(top5, len(found))
        result["arms"][arm] = {"source_in_top5": top5, "interval": [round(low, 3), round(high, 3)],
                               "mrr": round(sum(1 / r for r in found if r) / len(found), 4)}
    pairs = list(zip(ranks["base"], ranks["finetuned"]))
    value = lambda r: 1 / r if r else 0.0      # noqa: E731
    for name, better in (("top5", lambda a, b: (0 < b <= 5) and not (0 < a <= 5)), ("reciprocal_rank", lambda a, b: value(b) > value(a))):
        won = sum(better(a, b) for a, b in pairs)
        lost = sum(better(b, a) for a, b in pairs)
        low, high = wilson_interval(won, won + lost) if won + lost else (0.0, 1.0)
        result[name] = {"won": won, "lost": lost, "won_share_interval": [round(low, 3), round(high, 3)],
                        "verdict": "better" if low > 0.5 else "worse" if high < 0.5 else "no difference shown"}
    (WORK / "retrieval_results.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("data", "check", "train", "eval"))
    command = parser.parse_args().command
    raise SystemExit({"data": data, "check": check, "train": train, "eval": evaluate}[command]())
