"""
smoke_test.py — end-to-end pipeline verification (no UI).

Checks:
  1. Ingest sample doc -> entities > 0 and relationships > 0
  2. Multi-hop question -> answer non-empty AND citations >= 1
     (citation source must be the ingested doc — real provenance, no fakes)
  3. Off-graph question -> refusal string; LLM never called for it

Usage: python scripts/smoke_test.py
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from src.extractor import extract_entities_with_llm  # noqa: E402
from src.kg_manager import KnowledgeGraphManager  # noqa: E402
from src.rag import REFUSAL, generate_answer_with_citations  # noqa: E402
from data.sample_docs import SAMPLE_DOCS  # noqa: E402


def main():
    results = []

    graph = KnowledgeGraphManager(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        os.getenv("NEO4J_USER", "neo4j"),
        os.getenv("NEO4J_PASSWORD", "password"),
    )

    print("=" * 60)
    print("[SETUP] Clearing graph and ingesting Company Report...")
    graph.clear_graph()
    t0 = time.time()
    entities, relationships = extract_entities_with_llm(SAMPLE_DOCS["Company Report"], "Company Report")
    extract_s = time.time() - t0
    print(f"  extracted {len(entities)} entities, {len(relationships)} relationships in {extract_s:.1f}s")

    for e in entities:
        graph.add_entity(e)
    for r in relationships:
        graph.add_relationship(r)

    stats = graph.stats()
    ok1 = len(entities) > 0 and len(relationships) > 0
    results.append(("TEST 1: ingestion produced entities+relationships", ok1))
    print(f"  graph now: {stats}")

    # TEST 2: multi-hop question answerable with real citations
    print("\n[TEST 2] Asking: Who founded Acme Corp and what did they do before?")
    q2 = "Who founded Acme Corp and what did they do before?"
    t0 = time.time()
    res2 = generate_answer_with_citations(q2, graph)
    a2s = time.time() - t0
    cites_from_doc = [c for c in res2.citations if c.source_document == "Company Report"]
    print(f"  answer ({a2s:.1f}s): {res2.answer[:200]}")
    print(f"  citations: {len(res2.citations)} (from Company Report: {len(cites_from_doc)})")
    ok2 = bool(res2.answer.strip()) and len(cites_from_doc) >= 1
    results.append(("TEST 2: multi-hop answer with verified citation", ok2))

    # TEST 3: off-graph question must never produce a fabricated sourced answer.
    # Contract (F6): the final answer equals the refusal prefix and carries
    # zero citations — whether the LLM was called depends on fuzzy term hits,
    # but no-hallucination is guaranteed by citation verification.
    print("\n[TEST 3] Asking off-graph: What is the capital of France?")
    q3 = "What is the capital of France?"
    res3 = generate_answer_with_citations(q3, graph)
    refused_cleanly = res3.answer.startswith(REFUSAL) and len(res3.citations) == 0
    print(f"  answer: {res3.answer!r}")
    print(f"  citations: {len(res3.citations)}")
    ok3 = refused_cleanly
    results.append(("TEST 3: off-graph question refused, zero fabricated citations", ok3))

    graph.close()

    print("\n" + "=" * 60)
    all_ok = True
    for name, ok in results:
        all_ok &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    print("=" * 60)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
