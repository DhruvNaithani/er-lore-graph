import logging
import re
from typing import Any, Dict, List, Set, Tuple

from app.core.config import settings
from app.core.database import db
from app.models.lore import SourceCitation
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)

STOP_WORDS: Set[str] = {
    "a", "an", "the", "in", "on", "at", "to", "for", "of", "with", "by", "from",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "and", "or", "but", "if", "then", "else", "when",
    "where", "why", "how", "all", "any", "both", "each", "few", "more", "most",
    "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so",
    "than", "too", "very", "can", "will", "just", "should", "now", "tell",
    "me", "about", "give", "what", "who", "which", "whose", "whom", "summary",
    "game", "story", "lore", "explain", "describe", "find", "search"
}

BROAD_QUERY_PATTERNS = [
    r"summary", r"overview", r"story", r"lore", r"about the game",
    r"what is elden ring", r"lands between", r"shattering", r"demigod",
    r"history", r"world", r"plot", r"introduction"
]


class LoreRetrievalService:
    """Hybrid GraphRAG retrieval service combining Neo4j Vector Search and Graph Traversal."""

    def extract_search_tokens(self, text: str) -> List[str]:
        """Extracts meaningful entity search tokens from natural language input."""
        words = re.findall(r"\b[A-Za-z0-9'-]{3,}\b", text.lower())
        tokens = [w for w in words if w not in STOP_WORDS]
        return tokens if tokens else [w for w in words if len(w) >= 3]

    def is_broad_query(self, query: str) -> bool:
        """Determines whether a query is asking for a general/world-level summary."""
        q_lower = query.lower()
        return any(re.search(pattern, q_lower) for pattern in BROAD_QUERY_PATTERNS)

    async def _query_vector_similarity(
        self, session, query_embedding: List[float], limit: int = 6
    ) -> List[Dict[str, Any]]:
        """Executes vector similarity search using Neo4j's native Vector Index."""
        vector_cypher = f"""
        CALL db.index.vector.queryNodes($index_name, $k, $embedding)
        YIELD node, score
        WHERE score >= 0.55
        OPTIONAL MATCH (node)-[r]-(m)
        WITH node, score,
             collect(DISTINCT {{rel: type(r), neighbor: m.name, neighbor_label: labels(m)[0]}})[..5] AS connections
        RETURN node.name AS name,
               labels(node) AS labels,
               node.description AS description,
               properties(node) AS props,
               connections,
               score
        ORDER BY score DESC
        LIMIT $limit
        """
        try:
            res = await session.run(
                vector_cypher,
                parameters={
                    "index_name": settings.VECTOR_INDEX_NAME,
                    "k": limit * 2,
                    "embedding": query_embedding,
                    "limit": limit,
                },
            )
            return await res.data()
        except Exception as e:
            logger.warning(f"Vector search bypassed/failed (index may need building): {e}")
            return []

    async def retrieve_context_for_query(
        self, query: str, max_entities: int = 6
    ) -> Tuple[str, List[SourceCitation], List[str]]:
        """
        Hybrid retrieval: Performs dense vector similarity search, keyword matching,
        and world anchor discovery to assemble a complete GraphRAG prompt context.
        """
        if not db.driver:
            raise RuntimeError("Neo4j database driver is uninitialized.")

        tokens = self.extract_search_tokens(query)
        is_broad = self.is_broad_query(query)

        records: List[Dict[str, Any]] = []

        async with db.driver.session() as session:
            # 1. Primary: Vector Similarity Search
            try:
                query_embedding = embedding_service.embed_query(query)
                vector_records = await self._query_vector_similarity(
                    session, query_embedding, limit=max_entities
                )
                if vector_records:
                    logger.info(f"Vector search returned {len(vector_records)} semantic matches.")
                    records.extend(vector_records)
            except Exception as e:
                logger.warning(f"Embedding error: {e}")

            # 2. Broad anchor discovery (if query is broad or vector matches are sparse)
            if is_broad or len(records) < 3:
                broad_cypher = """
                MATCH (n)
                WHERE n:Concept OR n:Region OR n:Boss OR n:Location OR n:Class
                OPTIONAL MATCH (n)-[r]-(m)
                WITH n, collect(DISTINCT {rel: type(r), neighbor: m.name, neighbor_label: labels(m)[0]})[..4] AS connections
                RETURN n.name AS name,
                       labels(n) AS labels,
                       n.description AS description,
                       properties(n) AS props,
                       connections,
                       CASE 
                         WHEN n:Concept THEN 5
                         WHEN n:Region THEN 4
                         WHEN n:Boss THEN 3
                         WHEN n:Location THEN 2
                         ELSE 1
                       END AS weight
                ORDER BY weight DESC, n.name ASC
                LIMIT $limit
                """
                res = await session.run(broad_cypher, parameters={"limit": max_entities})
                broad_records = await res.data()
                existing_names = {r.get("name") for r in records}
                for br in broad_records:
                    if br.get("name") not in existing_names:
                        records.append(br)

            # 3. Direct keyword & exact containment fallback
            if tokens and len(records) < max_entities:
                cypher = """
                MATCH (n)
                WHERE toLower(n.name) CONTAINS toLower($raw_query)
                   OR ANY(token IN $tokens WHERE toLower(n.name) CONTAINS token)
                   OR (n.description IS NOT NULL AND ANY(token IN $tokens WHERE toLower(n.description) CONTAINS token))
                OPTIONAL MATCH (n)-[r]-(m)
                WITH n, collect(DISTINCT {rel: type(r), neighbor: m.name, neighbor_label: labels(m)[0]})[..5] AS connections
                RETURN n.name AS name,
                       labels(n) AS labels,
                       n.description AS description,
                       properties(n) AS props,
                       connections,
                       CASE 
                         WHEN toLower(n.name) = toLower($raw_query) THEN 5
                         WHEN toLower(n.name) CONTAINS toLower($raw_query) THEN 3
                         ELSE 1
                       END AS score
                ORDER BY score DESC, n.name ASC
                LIMIT $limit
                """
                res = await session.run(
                    cypher,
                    parameters={
                        "raw_query": query.strip(),
                        "tokens": tokens,
                        "limit": max_entities,
                    },
                )
                targeted_records = await res.data()
                existing_names = {r.get("name") for r in records}
                for tr in targeted_records:
                    if tr.get("name") not in existing_names:
                        records.append(tr)

        # Build dense GraphRAG prompt context and citation objects
        context_blocks: List[str] = []
        sources: List[SourceCitation] = []
        entities_found: List[str] = []

        for rec in records[:max_entities]:
            name = rec.get("name")
            if not name:
                continue

            labels = [l for l in rec.get("labels", []) if l != "LoreNode"]
            desc = rec.get("description")
            props = rec.get("props", {})
            connections = rec.get("connections", [])

            entities_found.append(name)
            primary_label = labels[0] if labels else "Entity"
            category_type = props.get("category") or props.get("type") or primary_label

            sources.append(
                SourceCitation(
                    name=name,
                    labels=labels,
                    category_or_type=str(category_type),
                )
            )

            # Build markdown source block
            block = f"### [SOURCE: {name}] ({':'.join(labels)})\n"
            if desc:
                block += f"**Lore Text / Description:** \"{desc}\"\n"
            if props.get("quote"):
                block += f"**Dialogue / Quote:** \"{props.get('quote')}\"\n"
            if props.get("locationRaw"):
                block += f"**Location:** {props.get('locationRaw')}\n"
            if props.get("role"):
                block += f"**Role:** {props.get('role')}\n"
            if props.get("effect"):
                block += f"**Effect:** {props.get('effect')}\n"
            if props.get("region"):
                block += f"**Region:** {props.get('region')}\n"

            # Append graph relationship connections
            valid_connections = [
                f"- Connected to `{c['neighbor']}` via `[:{c['rel']}]` ({c.get('neighbor_label', 'Node')})"
                for c in connections
                if c.get("rel") and c.get("neighbor")
            ]
            if valid_connections:
                block += "**Known Graph Connections:**\n" + "\n".join(valid_connections) + "\n"

            context_blocks.append(block)

        if not context_blocks:
            context_str = "No specific entities or lore fragments were discovered in the knowledge graph matching this query."
        else:
            context_str = (
                "=== RETRIEVED HYBRID VECTOR & GRAPH KNOWLEDGE CONTEXT ===\n\n"
                + "\n\n".join(context_blocks)
            )

        return context_str, sources, entities_found


lore_service = LoreRetrievalService()
