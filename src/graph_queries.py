"""
graph_queries — read-only Neo4j queries for Explorer + Statistics pages.

Phase 5/6 support. Every function is read-only (MATCH only — never writes)
so UI browsing can never mutate the knowledge graph.
"""

import os
from typing import Dict, List

from .kg_manager import KnowledgeGraphManager


def _connect() -> KnowledgeGraphManager:
    return KnowledgeGraphManager(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        os.getenv("NEO4J_USER", "neo4j"),
        os.getenv("NEO4J_PASSWORD", "password"),
    )


def search_entities(term: str, limit: int = 10) -> List[Dict]:
    """Case-insensitive substring search over entity names/descriptions."""
    g = _connect()
    try:
        with g.driver.session() as s:
            rows = s.run(
                """
                MATCH (e:Entity)
                WHERE toLower(e.name) CONTAINS toLower($t)
                   OR toLower(e.description) CONTAINS toLower($t)
                RETURN e.name AS name, e.type AS type,
                       e.description AS description
                ORDER BY CASE WHEN toLower(e.name) CONTAINS toLower($t)
                              THEN 0 ELSE 1 END, e.name
                LIMIT $lim
                """,
                t=term.strip(), lim=limit,
            ).data()
        return rows
    finally:
        g.close()


def get_entity_neighborhood(name: str, hops: int = 1, limit: int = 60) -> Dict:
    """
    Nodes + edges around one entity for agraph rendering.
    Returns {nodes: [{id,label,type}], edges: [{from,to,label}]}
    """
    try:
        hops = max(1, min(int(hops), 3))
    except (TypeError, ValueError):
        hops = 1

    g = _connect()
    try:
        with g.driver.session() as s:
            center = s.run(
                "MATCH (e:Entity {name: $n}) RETURN e.name AS name, e.type AS type LIMIT 1",
                n=name,
            ).single()
            if not center:
                return {"nodes": [], "edges": []}

            nodes = [{"id": center["name"], "label": center["name"],
                      "type": center["type"] or "ENTITY"}]
            edges = []
            seen = {center["name"]}

            rows = s.run(
                f"""
                MATCH path = (c:Entity {{name: $n}})-[*1..{hops}]-(r:Entity)
                UNWIND relationships(path) AS rel
                WITH DISTINCT rel
                MATCH (a:Entity)-[rel]->(b:Entity)
                RETURN a.name AS src, b.name AS dst, rel.description AS descr
                LIMIT $lim
                """,
                n=name, lim=limit,
            ).data()
    finally:
        g.close()

    names = set(seen)
    for r in rows:
        for side in (r["src"], r["dst"]):
            if side not in names:
                names.add(side)
                nodes.append({"id": side, "label": side, "type": "RELATED"})
        label = (r.get("descr") or "related")
        if len(label) > 28:
            label = label[:25] + "…"
        edges.append({"from": r["src"], "to": r["dst"], "label": label})

    return {"nodes": nodes[:limit], "edges": edges}


def graph_statistics() -> Dict:
    """All dashboard numbers, straight from Neo4j."""
    g = _connect()
    try:
        with g.driver.session() as s:
            def one(q, **kw):
                return s.run(q, **kw).single().value()

            total_nodes = one("MATCH (n) RETURN count(n)")
            total_rels = one("MATCH ()-[r]->() RETURN count(r)")
            docs = one("MATCH (e:Entity) RETURN count(DISTINCT e.source_doc)")

            entity_types = [
                {"type": r["t"] or "UNKNOWN", "n": r["n"]}
                for r in s.run(
                    "MATCH (e:Entity) RETURN e.type AS t, count(*) AS n "
                    "ORDER BY n DESC LIMIT 8"
                ).data()
            ]
            rel_types = [
                {"type": r["t"] or "RELATES_TO", "n": r["n"]}
                for r in s.run(
                    "MATCH ()-[r:RELATES_TO]->() RETURN r.type AS t, count(*) AS n "
                    "ORDER BY n DESC LIMIT 6"
                ).data()
            ]
            most_connected = [
                {"name": r["name"], "degree": r["d"]}
                for r in s.run(
                    """
                    MATCH (e:Entity)-[r]-()
                    RETURN e.name AS name, count(DISTINCT r) AS d
                    ORDER BY d DESC LIMIT 5
                    """
                ).data()
            ]
        return {
            "total_nodes": total_nodes,
            "total_relationships": total_rels,
            "documents": docs,
            "entity_types": entity_types,
            "relationship_types": rel_types,
            "most_connected": most_connected,
        }
    finally:
        g.close()


def recent_documents(limit: int = 6) -> List[Dict]:
    """Distinct source_docs with entity counts, newest-by-count first."""
    g = _connect()
    try:
        with g.driver.session() as s:
            rows = s.run(
                """
                MATCH (e:Entity)
                WHERE e.source_doc IS NOT NULL
                RETURN e.source_doc AS doc, count(*) AS entities
                ORDER BY entities DESC LIMIT $lim
                """,
                lim=limit,
            ).data()
        return rows
    finally:
        g.close()
