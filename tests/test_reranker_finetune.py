"""The fine-tuned reranker: order only, and no training question may resemble an evaluation question."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import finetune_reranker as ft  # noqa: E402

from src.config import CONFIG  # noqa: E402
from src.reranker import reordered  # noqa: E402


def test_default_reranker_is_the_base_model():
    assert CONFIG.reranker == "base"


def test_reordering_keeps_the_base_scores_and_so_the_gate_score():
    base, tuned = [3.0, -1.0, 2.0], [0.1, 9.0, 0.5]
    out = reordered(base, tuned)
    assert sorted(out) == sorted(base) and max(out) == max(base)
    assert out == [-1.0, 3.0, 2.0]      # best for the tuned model gets the best base score


def test_the_leakage_check_catches_a_near_duplicate_and_an_evaluation_document():
    items = {"questions": {"What is the recommended dose of imatinib for CML?"}, "documents": {"doc-9"}}
    row = lambda q, d="doc-1": {"chunk_id": "c", "document_id": d, "question": q}      # noqa: E731
    assert ft.leaks([row("what is the recommended dose of imatinib for CML")], items)
    assert ft.leaks([row("How is nausea managed?", "doc-9")], items)
    assert not ft.leaks([row("How is nausea managed during chemotherapy?")], items)


def test_committed_training_questions_do_not_leak():
    training = ft.read_jsonl(ft.QUESTIONS)      # empty until generated; the check then binds
    assert ft.leaks(training, ft.evaluation_items()) == []


def test_the_halves_are_disjoint_and_fixed():
    rows = [{"question": str(i)} for i in range(125)]
    dev, test = ft.halves(rows)
    assert len(test) == 62 and len(dev) == 63 and ft.halves(rows[::-1])[1] == test
    assert not {r["question"] for r in dev} & {r["question"] for r in test}
