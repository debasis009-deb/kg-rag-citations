"""
KnowledgeGraphManager — Neo4j graph CRUD + traversal.

Ported from awesome-llm-apps rag_tutorials/knowledge_graph_rag_citations.
Differences from upstream (gstack review fixes):
  - find_related_entities(): `hops` is type-coerced to int and clamped to
    [1,5] BEFORE Cypher interpolation (variable-length path length cannot be
    parameterized; coercion makes injection impossible).
  - semantic_search(): uses upstream's FIXED term-split matching (the
    original CONTAINS-on-full-question could never match an entity name).
  - stats() added so the Streamlit tab and smoke tests share one code path.

All string values are passed as Cypher parameters (SQL & Data Safety rule).
"""

import re
from typing import Dict, List

from neo4j import GraphDatabase

from .extractor import Entity, Relationship


class KnowledgeGraphManager:
    """Manages the Neo4j knowledge graph for RAG."""

    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def clear_graph(self):
        """Clear all nodes and relationships."""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def add_entity(self, entity: Entity):
        """Add an entity to the knowledge graph."""
        with self.driver.session() as session:
            session.run(
                """
                MERGE (e:Entity {id: $id})
                SET e.name = $name,
                    e.type = $entity_type,
                    e.description = $description,
                    e.source_doc = $source_doc,
                    e.source_chunk = $source_chunk
                """,
                id=entity.id,
                name=entity.name,
                entity_type=entity.entity_type,
                description=entity.description,
                source_doc=entity.source_doc,
                source_chunk=entity.source_chunk,
            )

    def add_relationship(self, rel: Relationship):
        """Add a relationship between two named entities."""
        with self.driver.session() as session:
            session.run(
                """
                MATCH (a:Entity {name: $source})
                MATCH (b:Entity {name: $target})
                MERGE (a)-[r:RELATES_TO {type: $rel_type}]->(b)
                SET r.description = $description,
                    r.source_doc = $source_doc
                """,
                source=rel.source,
                target=rel.target,
                rel_type=rel.relation_type,
                description=rel.description,
                source_doc=rel.source_doc,
            )

    def find_related_entities(self, entity_name: str, hops: int = 2) -> List[Dict]:
        """Find entities related within N hops, with full provenance."""
        # Safe-by-construction: coerce + clamp before interpolation.
        try:
            hops = int(hops)
        except (TypeError, ValueError):
            hops = 2
        hops = max(1, min(hops, 5))

        with self.driver.session() as session:
            result = session.run(
                f"""
                MATCH path = (start:Entity)-[*1..{hops}]-(related:Entity)
                WHERE toLower(start.name) CONTAINS toLower($name)
                   OR toLower(start.description) CONTAINS toLower($name)
                RETURN related.name as name,
                       related.description as description,
                       related.source_doc as source,
                       related.source_chunk as chunk,
                       [r in relationships(path) | r.description] as path_descriptions
                LIMIT 20
                """,
                name=entity_name,
            )
            return [dict(record) for record in result]

    def semantic_search(self, query: str) -> List[Dict]:
        """Search for relevant entities, ranked by term-overlap score.

        F8 (investigation fix): with multiple documents in the graph,
        unordered hits[:3] expansion could miss the queried entity entirely.
        Score: name-exact(10) > name-contains(5) > description-contains(2),
        summed across query terms; highest scored expand first.
        """
        # Match ANY term rather than the full raw question (a full-question
        # CONTAINS can never match a short entity name/description).
        terms = re.findall(r"[A-Za-z0-9]{3,}", query) or [query]

        # F3 (investigation fix): drop generic question words so off-graph
        # questions match nothing and hit the no-context refusal path,
        # instead of building bogus context from 'capital'/'what'-style hits.
        stopwords = {
            "what", "who", "when", "where", "which", "how", "why", "the",
            "and", "for", "with", "from", "about", "into", "does", "did",
            "was", "were", "are", "is", "this", "that", "their", "they",
            "founded", "worked", "before", "after", "between", "many", "much",
        }
        terms = [t for t in terms if t.lower() not in stopwords] or terms
        lower_terms = [t.lower() for t in terms]

        with self.driver.session() as session:
            result = session.run(
                """
                MATCH (e:Entity)
                WHERE any(t IN $terms WHERE toLower(e.name) CONTAINS t
                                         OR toLower(e.description) CONTAINS t)
                WITH e,
                     reduce(s = 0, t IN $terms |
                       s + CASE
                         WHEN toLower(e.name) = t THEN 10
                         WHEN toLower(e.name) CONTAINS t THEN 5
                         WHEN toLower(e.description) CONTAINS t THEN 2
                         ELSE 0 END) AS score
                RETURN e.name as name,
                       e.description as description,
                       e.source_doc as source,
                       e.source_chunk as chunk,
                       e.type as type,
                       score
                ORDER BY score DESC
                LIMIT 10
                """,
                terms=lower_terms,
            )
            return [dict(record) for record in result]

    def stats(self) -> Dict[str, int]:
        """Node and relationship counts."""
        with self.driver.session() as session:
            nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
        return {"entities": nodes, "relationships": rels}
