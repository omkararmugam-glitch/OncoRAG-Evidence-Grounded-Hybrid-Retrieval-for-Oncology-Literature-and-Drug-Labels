"""Every demo document exists and says it is public domain."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_demo_corpus import listed  # noqa: E402


def test_demo_documents_exist_and_carry_a_public_domain_licence():
    names = listed()
    assert len(names) >= 10
    for name in names:
        text = (ROOT / "data" / "documents" / name).read_text(encoding="utf-8")
        assert "public domain" in text[:1500].lower(), name


def test_demo_generates_nothing_by_default():
    # Compose reads the project .env, so the demo must not take LLM_PROVIDER from it.
    compose = (ROOT / "docker-compose.demo.yml").read_text(encoding="utf-8")
    assert "LLM_PROVIDER: ${DEMO_LLM_PROVIDER:-none}" in compose
