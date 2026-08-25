"""
extractor — LLM-based entity/relationship extraction via Ollama.

Ported from awesome-llm-apps rag_tutorials/knowledge_graph_rag_citations.
gstack LLM Output Trust Boundary fix applied: the LLM's JSON response is
shape-validated BEFORE any dataclass is constructed or any Neo4j write
happens. Invalid items are skipped with a warning count — malformed model
output can never crash ingestion mid-graph-write or write garbage nodes.
"""

import hashlib
import json
import os
import warnings
from dataclasses import dataclass
from typing import List, Tuple

import ollama


@dataclass
class Entity:
    """Represents an entity extracted from documents."""
    id: str
    name: str
    entity_type: str
    description: str
    source_doc: str
    source_chunk: str


@dataclass
class Relationship:
    """Represents a relationship between entities."""
    source: str
    target: str
    relation_type: str
    description: str
    source_doc: str


def get_ollama_client() -> "ollama.Client":
    return ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))


def _valid_str(d: dict, key: str) -> bool:
    v = d.get(key)
    return isinstance(v, str) and bool(v.strip())


def validate_payload(data: dict) -> Tuple[List[dict], List[dict]]:
    """
    Shape-check the parsed LLM payload. Returns cleaned raw lists.
    Raises ValueError if the top-level shape is not a dict with lists.
    Skips (and warns about) individual items missing required string fields.
    """
    if not isinstance(data, dict):
        raise ValueError("LLM JSON payload is not an object")

    raw_entities = data.get("entities")
    raw_rels = data.get("relationships")
    if not isinstance(raw_entities, list) or not isinstance(raw_rels, list):
        raise ValueError("LLM JSON payload missing 'entities'/'relationships' lists")

    entities, skipped_e = [], 0
    for e in raw_entities:
        if isinstance(e, dict) and _valid_str(e, "name") and _valid_str(e, "type") and _valid_str(e, "description"):
            entities.append(e)
        else:
            skipped_e += 1

    rels, skipped_r = [], 0
    for r in raw_rels:
        if isinstance(r, dict) and all(_valid_str(r, k) for k in ("source", "target", "type", "description")):
            rels.append(r)
        else:
            skipped_r += 1

    if skipped_e or skipped_r:
        warnings.warn(f"Extractor skipped invalid items: {skipped_e} entities, {skipped_r} relationships")
    return entities, rels


EXTRACTION_PROMPT = """Analyze the following text and extract:
1. KEY ENTITIES (people, organizations, concepts, technologies, events)
2. RELATIONSHIPS between these entities

For each entity, provide:
- name: The entity name
- type: Category (PERSON, ORGANIZATION, CONCEPT, TECHNOLOGY, EVENT, LOCATION)
- description: Brief description based on the text

For each relationship, provide:
- source: Source entity name
- target: Target entity name
- type: Relationship type (e.g., WORKS_FOR, CREATED, USES, LOCATED_IN)
- description: Description of how they relate

TEXT:
{text}

Respond in JSON format:
{{
  "entities": [
    {{"name": "...", "type": "...", "description": "..."}}
  ],
  "relationships": [
    {{"source": "...", "target": "...", "type": "...", "description": "..."}}
  ]
}}
"""


def _extract_once(client, model: str, prompt: str, temperature: float = None):
    """One LLM call -> validated (raw_entities, raw_rels). Raises on bad output."""
    kwargs = {"num_ctx": int(os.getenv("OLLAMA_NUM_CTX", "8192"))}
    if temperature is not None:
        kwargs["temperature"] = temperature
    response = client.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        format="json",
        options=kwargs,
    )
    data = json.loads(response["message"]["content"])
    return validate_payload(data)


def extract_entities_with_llm(
    text: str, source_doc: str, model: str = None
) -> Tuple[List[Entity], List[Relationship]]:
    """Use LLM to extract entities and relationships from text.

    F-B (investigation fix): malformed JSON from qwen2.5 is intermittent
    (~1-in-3 under load). Retry once with temperature=0 (deterministic
    decoding) before giving up on this batch.
    """
    model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
    client = get_ollama_client()
    prompt = EXTRACTION_PROMPT.format(text=text)

    raw_entities, raw_rels = [], []
    last_err = None
    for attempt, temp in enumerate((None, 0.0), start=1):
        try:
            raw_entities, raw_rels = _extract_once(client, model, prompt, temp)
            last_err = None
            break
        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
            last_err = e
            if attempt == 1:
                warnings.warn(
                    f"Extraction attempt 1 failed ({e.__class__.__name__}); "
                    f"retrying with temperature=0"
                )
        except Exception as e:
            warnings.warn(f"Ollama error during extraction: {e}")
            return [], []

    if last_err is not None:
        warnings.warn(
            f"Entity extraction failed after retry ({last_err.__class__.__name__}: "
            f"{last_err}); nothing written for this batch"
        )
        return [], []

    entities = []
    for e in raw_entities:
        entity_id = hashlib.md5(f"{e['name']}_{source_doc}".encode()).hexdigest()[:12]
        entities.append(Entity(
            id=entity_id,
            name=e["name"].strip(),
            entity_type=e["type"].strip(),
            description=e["description"].strip(),
            source_doc=source_doc,
            source_chunk=text[:200] + "...",
        ))

    known_names = {ent.name.lower() for ent in entities}
    relationships = []
    for r in raw_rels:
        # Only keep relationships whose endpoints exist in this batch;
        # dangling refs would silently produce zero MATCHes in Neo4j.
        if r["source"].strip().lower() in known_names and r["target"].strip().lower() in known_names:
            relationships.append(Relationship(
                source=r["source"].strip(),
                target=r["target"].strip(),
                relation_type=r["type"].strip(),
                description=r["description"].strip(),
                source_doc=source_doc,
            ))

    # F5: small local models sometimes emit entities but drop/misspell
    # relationship endpoints. One self-correction retry with an explicit
    # reminder is cheap and recovers most of these cases.
    if raw_entities and not relationships:
        warnings.warn("No valid relationships on first pass — retrying with stricter reminder")
        reminder = (
            "\n\nIMPORTANT RETRY: Your previous response contained no relationships whose "
            "source AND target exactly matched the entity names above. Extract relationships again. "
            "The 'source' and 'target' fields MUST be copied VERBATIM from the entity names you listed."
        )
        try:
            response = client.chat(
                model=model,
                messages=[{"role": "user", "content": EXTRACTION_PROMPT.format(text=text) + reminder}],
                format="json",
                options={"num_ctx": int(os.getenv("OLLAMA_NUM_CTX", "8192"))},
            )
            data = json.loads(response["message"]["content"])
            raw_entities2, raw_rels2 = validate_payload(data)
        except Exception as e:
            warnings.warn(f"Retry failed ({e.__class__.__name__}); keeping first-pass result")
            return entities, []

        for r in raw_rels2:
            if r["source"].strip().lower() in known_names and r["target"].strip().lower() in known_names:
                relationships.append(Relationship(
                    source=r["source"].strip(),
                    target=r["target"].strip(),
                    relation_type=r["type"].strip(),
                    description=r["description"].strip(),
                    source_doc=source_doc,
                ))

    return entities, relationships
