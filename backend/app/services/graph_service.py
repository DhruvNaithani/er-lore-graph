import logging
import re
from typing import Any, Dict, List, Optional

from app.core.database import db
from app.models.lore import (
    EntityDetailResponse,
    EntityNode,
    GraphRelationship,
    LoreContextResponse,
    PathResponse,
    SourceCitation,
)

logger = logging.getLogger(__name__)


class GraphService:
    """Service layer for querying and traversing the Neo4j Lore Knowledge Graph."""

    @staticmethod
    def _format_node(record: Dict[str, Any], node_key: str = "n") -> EntityNode:
        """Helper to convert a Neo4j Node into a clean EntityNode model."""
        node = record.get(node_key)
        if not node:
            return EntityNode(name="Unknown")

        props = dict(node)
        node_id = props.pop("id", None)
        name = props.pop("name", "Unknown")
        description = props.pop("description", None)
        image = props.pop("image", None)
        # Strip out raw vector embeddings from API output
        props.pop("embedding", None)
        raw_labels = list(node.labels) if hasattr(node, "labels") else []
        labels = [l for l in raw_labels if l != "LoreNode"]

        return EntityNode(
            id=node_id,
            name=name,
            labels=labels,
            description=description,
            image=image,
            properties=props,
        )

    async def search_entities(
        self, query: str, label: Optional[str] = None, limit: int = 10
    ) -> List[EntityNode]:
        """
        Searches for entities by name or description with optional label filter.
        Uses case-insensitive containment matching.
        """
        if not db.driver:
            raise RuntimeError("Database driver is not initialized.")

        clean_query = query.strip()
        label_clause = f":`{label}`" if label and label.isalnum() else ""

        cypher = f"""
        MATCH (n{label_clause})
        WHERE toLower(n.name) CONTAINS toLower($query)
           OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
        RETURN n,
               labels(n) AS labels,
               CASE 
                 WHEN toLower(n.name) = toLower($query) THEN 3
                 WHEN toLower(n.name) STARTS WITH toLower($query) THEN 2
                 ELSE 1
               END AS score
        ORDER BY score DESC, n.name ASC
        LIMIT $limit
        """

        results: List[EntityNode] = []
        async with db.driver.session() as session:
            result = await session.run(
                cypher,
                parameters={"query": clean_query, "limit": limit},
            )
            records = await result.data()
            for rec in records:
                results.append(self._format_node(rec, "n"))

        return results

    async def get_entity_neighborhood(
        self, name_or_id: str
    ) -> Optional[EntityDetailResponse]:
        """
        Retrieves a target entity along with all 1-hop connected neighbors
        and directional relationships.
        """
        if not db.driver:
            raise RuntimeError("Database driver is not initialized.")

        target_str = name_or_id.strip()

        cypher = """
        MATCH (target)
        WHERE target.id = $target_str OR toLower(target.name) = toLower($target_str)
        OPTIONAL MATCH (target)-[r]-(neighbor)
        RETURN target,
               collect(DISTINCT {
                 rel_type: type(r),
                 source_name: startNode(r).name,
                 target_name: endNode(r).name,
                 props: properties(r)
               }) AS relationships,
               collect(DISTINCT neighbor) AS neighbors
        LIMIT 1
        """

        async with db.driver.session() as session:
            result = await session.run(
                cypher,
                parameters={"target_str": target_str},
            )
            record = await result.single()

            if not record or not record.get("target"):
                return None

            target_node = self._format_node(record, "target")

            relationships: List[GraphRelationship] = []
            for r in record.get("relationships", []):
                if r.get("rel_type"):
                    relationships.append(
                        GraphRelationship(
                            source_name=r.get("source_name", ""),
                            type=r.get("rel_type", ""),
                            target_name=r.get("target_name", ""),
                            properties=r.get("props", {}),
                        )
                    )

            connected_nodes: List[EntityNode] = []
            for n in record.get("neighbors", []):
                if n:
                    connected_nodes.append(self._format_node({"n": n}, "n"))

            return EntityDetailResponse(
                entity=target_node,
                relationships=relationships,
                connected_nodes=connected_nodes,
            )

    async def find_lore_path(
        self, source_name: str, target_name: str, max_depth: int = 3
    ) -> PathResponse:
        """
        Finds the shortest semantic path connecting two lore entities.
        """
        if not db.driver:
            raise RuntimeError("Database driver is not initialized.")

        depth = max(1, min(max_depth, 5))
        cypher = f"""
        MATCH (a), (b)
        WHERE toLower(a.name) = toLower($source)
          AND toLower(b.name) = toLower($target)
        MATCH p = shortestPath((a)-[*..{depth}]-(b))
        RETURN [n IN nodes(p) | {{name: n.name, labels: labels(n), id: n.id}}] AS path_nodes,
               [r IN relationships(p) | type(r)] AS path_rels,
               length(p) AS path_len
        LIMIT 1
        """

        async with db.driver.session() as session:
            result = await session.run(
                cypher,
                parameters={
                    "source": source_name.strip(),
                    "target": target_name.strip(),
                },
            )
            record = await result.single()

            if not record:
                return PathResponse(
                    found=False,
                    source=source_name,
                    target=target_name,
                    length=0,
                    summary=f"No lore connection found between '{source_name}' and '{target_name}' within {depth} hops.",
                )

            nodes = record.get("path_nodes", [])
            rels = record.get("path_rels", [])
            length = record.get("path_len", 0)

            # Build narrative summary of path
            summary_parts = []
            for i, rel in enumerate(rels):
                u = nodes[i].get("name", "Unknown")
                v = nodes[i + 1].get("name", "Unknown")
                summary_parts.append(f"({u}) -[:{rel}]-> ({v})")
            summary = " ➔ ".join(summary_parts)

            return PathResponse(
                found=True,
                source=source_name,
                target=target_name,
                length=length,
                nodes=nodes,
                relationships=rels,
                summary=summary,
            )

    async def retrieve_lore_context(
        self, query: str, limit: int = 5
    ) -> LoreContextResponse:
        """
        Extracts relevant lore entities, item flavor texts, and graph relationships
        to produce a rich GraphRAG knowledge block for LLM prompts.
        """
        if not db.driver:
            raise RuntimeError("Database driver is not initialized.")

        # 1. Clean and extract search tokens
        clean_query = query.strip()
        tokens = [t.lower() for t in re.findall(r"\b[A-Za-z0-9'-]{3,}\b", clean_query)]

        # 2. Cypher query to retrieve matching entities and their 1-hop connected facts
        cypher = """
        MATCH (n)
        WHERE toLower(n.name) CONTAINS toLower($query)
           OR ANY(token IN $tokens WHERE toLower(n.name) CONTAINS token)
           OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
        OPTIONAL MATCH (n)-[r]-(m)
        WITH n, collect(DISTINCT {rel: type(r), neighbor: m.name, neighbor_label: labels(m)[0]})[..5] AS connections
        RETURN n.name AS name,
               labels(n) AS labels,
               n.description AS description,
               properties(n) AS props,
               connections
        ORDER BY CASE WHEN toLower(n.name) CONTAINS toLower($query) THEN 2 ELSE 1 END DESC
        LIMIT $limit
        """

        entities_found: List[str] = []
        sources: List[SourceCitation] = []
        context_blocks: List[str] = []

        async with db.driver.session() as session:
            result = await session.run(
                cypher,
                parameters={
                    "query": clean_query,
                    "tokens": tokens,
                    "limit": limit,
                },
            )
            records = await result.data()

            for rec in records:
                name = rec.get("name")
                if not name:
                    continue

                labels = rec.get("labels", [])
                desc = rec.get("description")
                props = rec.get("props", {})
                connections = rec.get("connections", [])

                entities_found.append(name)
                primary_label = labels[0] if labels else "Entity"
                cat = props.get("category") or props.get("type") or primary_label

                sources.append(
                    SourceCitation(
                        name=name, labels=labels, category_or_type=str(cat)
                    )
                )

                # Format lore text block
                block = f"### [SOURCE: {name}] ({':'.join(labels)})\n"
                if desc:
                    block += f"**In-Game Description / Lore:** \"{desc}\"\n"

                # Append extra metadata (quote, location, affinity, etc.)
                if props.get("quote"):
                    block += f"**Dialogue:** \"{props.get('quote')}\"\n"
                if props.get("locationRaw"):
                    block += f"**Location:** {props.get('locationRaw')}\n"
                if props.get("effect"):
                    block += f"**Effect:** {props.get('effect')}\n"

                # Append graph connections
                valid_rels = [c for c in connections if c.get("rel") and c.get("neighbor")]
                if valid_rels:
                    rel_strings = [
                        f"- Connected to `{c['neighbor']}` via `[:{c['rel']}]` ({c.get('neighbor_label', 'Node')})"
                        for c in valid_rels
                    ]
                    block += "**Known Relationships:**\n" + "\n".join(rel_strings) + "\n"

                context_blocks.append(block)

        if not context_blocks:
            synthesized_context = "No direct lore entities found matching the query in the knowledge graph."
        else:
            synthesized_context = (
                "=== ELDEN RING LORE ARCHAEOLOGIST KNOWLEDGE GRAPH CONTEXT ===\n\n"
                + "\n\n".join(context_blocks)
            )

        return LoreContextResponse(
            query=query,
            entities_found=entities_found,
            synthesized_context=synthesized_context,
            sources=sources,
        )


# Singleton service instance
graph_service = GraphService()
