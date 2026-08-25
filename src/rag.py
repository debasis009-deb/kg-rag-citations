"""
rag — multi-hop answer generation with verifiable citations.

Ported from awesome-llm-apps rag_tutorials/knowledge_graph_rag_citations.
No-hallucination contract (same as upstream, made explicit): when the graph
returns zero initial entities, return the fixed refusal WITHOUT calling the
LLM — an empty context can never produce a grounded answer.
"""

import os
import re
from dataclasses import dataclass, field
from typing import Callable, List, Optional

import ollama

from .kg_manager import KnowledgeGraphManager

ProgressFn = Optional[Callable[[str], None]]


@dataclass
class Citation:
    """Represents a verifiable citation for a claim."""
    claim: str
    source_document: str
    source_text: str
    confidence: float
    reasoning_path: List[str] = field(default_factory=list)


@dataclass
class AnswerWithCitations:
    """Final answer with full attribution."""
    answer: str
    citations: List[Citation]
    reasoning_trace: List[str] = field(default_factory=list)


REFUSAL = "I couldn't find relevant information in the knowledge graph."


def get_client() -> "ollama.Client":
    return ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))


def generate_answer_with_citations(
    query: str,
    graph: KnowledgeGraphManager,
    model: str = None,
    progress: ProgressFn = None,
) -> AnswerWithCitations:
    """
    Generate an answer using multi-hop graph traversal with full citations.

    Every claim is traced back to source documents via [N] markers that are
    verified against the source map before being surfaced as citations.

    progress: optional callback fired at each REAL pipeline stage boundary
              (used by the UI). Purely observational — zero logic change.
    """
    say = progress or (lambda msg: None)
    model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
    client = get_client()

    reasoning_trace: List[str] = []
    citations: List[Citation] = []

    # Step 1: Initial semantic search
    say("Understanding question…")
    reasoning_trace.append(f"🔍 Searching knowledge graph for: '{query}'")
    initial_results = graph.semantic_search(query)

    if not initial_results:
        reasoning_trace.append("🚫 No matching entities — refusing without LLM call")
        return AnswerWithCitations(answer=REFUSAL, citations=[], reasoning_trace=reasoning_trace)

    reasoning_trace.append(f"📊 Found {len(initial_results)} initial entities")

    # Step 2: Multi-hop expansion
    say("Traversing knowledge graph…")
    all_context = []
    for entity in initial_results[:3]:
        reasoning_trace.append(f"🔗 Expanding from entity: {entity['name']}")
        related = graph.find_related_entities(entity["name"], hops=2)

        for rel in related:
            all_context.append({
                "entity": rel["name"],
                "description": rel["description"],
                "source": rel["source"],
                "chunk": rel["chunk"],
                "path": rel.get("path_descriptions", []),
            })
            reasoning_trace.append(f"  → Found related: {rel['name']}")

    # Step 3: Build context with source tracking
    context_parts = []
    source_map = {}

    for i, ctx in enumerate(all_context):
        source_key = f"[{i + 1}]"
        context_parts.append(f"{source_key} {ctx['entity']}: {ctx['description']}")
        source_map[source_key] = {
            "document": ctx["source"],
            "text": ctx["chunk"],
            "entity": ctx["entity"],
        }

    context_text = "\n".join(context_parts)
    reasoning_trace.append(f"📝 Built context from {len(context_parts)} sources")
    say(f"Collecting evidence ({len(context_parts)} sources)…")

    # Step 4: Generate answer with citation requirements
    say("Generating answer with Qwen2.5-7b…")
    answer_prompt = f"""Based on the following knowledge graph context, answer the question.

CITATION RULES (strict):
- For each claim, cite its source using ONLY the reference numbers listed in
  the context below: [1] through [{len(context_parts)}].
- NEVER invent citation numbers outside that range.
- If the context does not contain the answer, reply exactly:
  I couldn't find relevant information in the knowledge graph.
- Do not add information from your own knowledge.

CONTEXT (numbered sources):
{context_text}

QUESTION: {query}

Provide a comprehensive answer with inline citations [1], [2], etc. for each claim.
"""

    try:
        response = client.chat(
            model=model,
            messages=[{"role": "user", "content": answer_prompt}],
            options={"num_ctx": int(os.getenv("OLLAMA_NUM_CTX", "8192"))},
        )
        answer = response["message"]["content"]
        reasoning_trace.append("✅ Generated answer with citations")
    except Exception as e:
        reasoning_trace.append(f"❌ LLM error: {e.__class__.__name__}")
        return AnswerWithCitations(
            answer=f"Error generating answer: {e}",
            citations=[],
            reasoning_trace=reasoning_trace,
        )

    # Step 5: Extract and verify citations against the source map.
    say("Verifying citations…")
    # F7: models cite in BOTH forms — single [3] and multi [2, 9, 15].
    # Parse every integer inside any bracket, then keep only refs that
    # exist in source_map (hallucinated/out-of-range refs are dropped).
    bracket_groups = re.findall(r"\[([0-9,\s]+)\]", answer)
    citation_refs = []
    for group in bracket_groups:
        citation_refs.extend(int(n) for n in re.findall(r"\d+", group))
    citation_refs = sorted(set(citation_refs))
    for ref in citation_refs:
        key = f"[{ref}]"
        if key in source_map:
            src = source_map[key]
            citations.append(Citation(
                claim=f"Reference {key}",
                source_document=src["document"],
                source_text=src["text"],
                confidence=0.85,
                reasoning_path=[f"Entity: {src['entity']}"],
            ))

    reasoning_trace.append(f"🔒 Verified {len(citations)} citations")

    # F2 (investigation fix): if the model's answer carries ZERO verifiable
    # citations, treat it as ungrounded — never show it as a sourced answer.
    if not citations:
        reasoning_trace.append("⚠️ No verifiable citations — returning ungrounded-answer notice")
        return AnswerWithCitations(
            answer=REFUSAL + " (The generated answer had no verifiable source citations, so it was withheld.)",
            citations=[],
            reasoning_trace=reasoning_trace,
        )

    return AnswerWithCitations(
        answer=answer,
        citations=citations,
        reasoning_trace=reasoning_trace,
    )
