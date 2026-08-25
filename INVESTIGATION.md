# /investigate — QA-1 failure: TechNova question withheld

## EVIDENCE
- GRAPH: 69 entities, 42 relationships (TechNova ingest DID land + earlier docs)
- Question: "Who founded TechNova and where did they work before?"
- Result: refusal, 0 citations

## ROOT CAUSE
semantic_search matched entities for terms ["technova", "founded", ...] and
took hits[:3] — but with 69 entities from MULTIPLE documents (Company Report
+ HealthCare + QuantumLeap + TechNova), the top-3 expansion window is filled
by whichever entities Neo4j returns first (unordered). TechNova entities may
not be in the expanded set at all -> context has no TechNova facts -> LLM
correctly says not found. F2 guard then withholds. Guard works; RELEVANCE
RANKING is the missing piece.

Also: term-split search matches ANY term — 'founded' matches every company
description, drowning out 'technova'.

## FIX (F8)
1. semantic_search: score = name-exact(10) > name-contains(5) >
   description-contains(2); sum across query terms; ORDER BY score DESC.
   This puts 'TechNova Solutions' at rank 1 deterministically.
2. rag.py: expand from top-3 scored entities (already) — with scoring,
   TechNova entities will dominate the context.
