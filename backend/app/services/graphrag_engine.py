"""
Elden Ring Lore Archaeologist - Production GraphRAG & Vector Retrieval Engine
Author: Senior AI & Graph Systems Engineering
Architecture: Local Sentence-Transformers + Neo4j AuraDB Vector Index + Groq LLM
"""

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from groq import AsyncGroq, APIError, NotFoundError
from neo4j import AsyncDriver, AsyncSession
from neo4j.exceptions import Neo4jError, DriverError

from app.core.config import settings
from app.core.database import db
from app.models.lore import (
    EntityNode,
    GraphRelationship,
    LoreAskResponse,
    LoreContextResponse,
    SourceCitation,
)

logger = logging.getLogger("GraphRAG_Engine")

# Canonical system prompt enforcing strict groundedness in Neo4j facts
SYSTEM_PROMPT = """You are the Elden Ring Lore Archaeologist, an expert historian of the Lands Between. 
Answer the user's question using ONLY the retrieved Neo4j graph context, item descriptions, dialogue, and relationships provided below. 
If the context does not contain enough information to answer the question, state gracefully that the lore remains obscured. 
Do not hallucinate or answer questions outside the Elden Ring universe. 
Always cite the specific in-game item names, locations, or characters used in your explanation."""

# Stop words to filter out noise from search queries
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

# Supported production Groq models in prioritized order
PRODUCTION_MODELS: List[str] = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "qwen/qwen3.6-27b",
    "groq/compound",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]


# ===========================================================================
# 1. Local Dense Vector Embedding Engine
# ===========================================================================
class EmbeddingEngine:
    """Manages lightweight, low-memory sentence embeddings (using FastEmbed/ONNX or SentenceTransformers)."""

    def __init__(self, model_name: str = settings.EMBEDDING_MODEL_NAME) -> None:
        self.model_name = model_name
        self._model = None
        self._engine_type = None
        self._lock = asyncio.Lock()

    def _load_model(self):
        """Loads FastEmbed (ONNX, <40MB RAM) or SentenceTransformer with safe fallback."""
        if self._model is not None:
            return self._model

        # 1. Try FastEmbed (Lightweight ONNX runtime, under 40MB RAM)
        try:
            from fastembed import TextEmbedding
            logger.info("Initializing ultra-lightweight FastEmbed ONNX engine...")
            self._model = TextEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")
            self._engine_type = "fastembed"
            logger.info("FastEmbed initialized successfully.")
            return self._model
        except Exception as e:
            logger.warning(f"FastEmbed not available ({e}), trying SentenceTransformer...")

        # 2. Try SentenceTransformer if available
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading SentenceTransformer model '{self.model_name}'...")
            self._model = SentenceTransformer(self.model_name)
            self._engine_type = "sentence_transformers"
            logger.info("SentenceTransformer model initialized.")
            return self._model
        except Exception as e:
            logger.warning(f"SentenceTransformer unavailable ({e}). GraphRAG will use Cypher graph retrieval.")
            self._engine_type = "none"
            return None

    async def get_model(self):
        """Thread-safe async accessor for the embedding model."""
        if self._model is None and self._engine_type is None:
            async with self._lock:
                if self._model is None and self._engine_type is None:
                    await asyncio.to_thread(self._load_model)
        return self._model

    async def embed_query(self, text: str) -> List[float]:
        """Asynchronously encodes a search query into a 384-dim normalized float vector."""
        clean_text = text.strip()
        if not clean_text:
            return [0.0] * settings.VECTOR_DIMENSIONS

        try:
            model = await self.get_model()
            if model is None:
                return [0.0] * settings.VECTOR_DIMENSIONS

            if self._engine_type == "fastembed":
                def _encode_fast():
                    embeddings = list(model.embed([clean_text]))
                    return [float(x) for x in embeddings[0]]
                return await asyncio.to_thread(_encode_fast)
            else:
                def _encode_st():
                    vector = model.encode(clean_text, normalize_embeddings=True)
                    return [float(x) for x in vector]
                return await asyncio.to_thread(_encode_st)
        except Exception as e:
            logger.warning(f"Embedding generation skipped ({e}), falling back to Cypher graph traversal.")
            return [0.0] * settings.VECTOR_DIMENSIONS

    async def embed_documents(self, texts: List[str], batch_size: int = 64) -> List[List[float]]:
        """Asynchronously batch-encodes document strings."""
        if not texts:
            return []

        model = await self.get_model()

        def _encode_batch():
            cleaned = [t.strip() if t and t.strip() else "Unknown" for t in texts]
            embeddings = model.encode(
                cleaned,
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return [[float(x) for x in emb] for emb in embeddings]

        return await asyncio.to_thread(_encode_batch)


# ===========================================================================
# 2. Neo4j Vector Index & Graph Traversal Engine
# ===========================================================================
class GraphRetrievalEngine:
    """Executes vector similarity search and multi-hop Cypher traversals against Neo4j AuraDB."""

    def __init__(self, embedding_engine: EmbeddingEngine) -> None:
        self.embedder = embedding_engine

    def _sanitize_properties(self, raw_props: Dict[str, Any]) -> Dict[str, Any]:
        """Strips internal vector arrays and metadata to keep payloads lean and readable."""
        props = dict(raw_props)
        props.pop("embedding", None)
        props.pop("elementId", None)
        props.pop("id", None)
        return {k: v for k, v in props.items() if not isinstance(v, (list, dict)) or k in ("drops", "requires")}

    def _clean_labels(self, raw_labels: List[str]) -> List[str]:
        """Removes internal infrastructure labels like :LoreNode."""
        return [l for l in raw_labels if l != "LoreNode"]

    def extract_search_tokens(self, text: str) -> List[str]:
        """Extracts meaningful entity search tokens from a natural language query."""
        words = re.findall(r"\b[A-Za-z0-9'-]{3,}\b", text.lower())
        tokens = [w for w in words if w not in STOP_WORDS]
        return tokens if tokens else [w for w in words if len(w) >= 3]

    def is_broad_query(self, query: str) -> bool:
        """Detects whether a prompt asks for high-level world lore or summaries."""
        q_lower = query.lower()
        return any(re.search(pattern, q_lower) for pattern in BROAD_QUERY_PATTERNS)

    async def vector_similarity_search(
        self, session: AsyncSession, query_embedding: List[float], limit: int = 6
    ) -> List[Dict[str, Any]]:
        """Queries Neo4j's native Vector Index for semantically closest nodes."""
        cypher = f"""
        CALL db.index.vector.queryNodes($index_name, $k, $embedding)
        YIELD node, score
        WHERE score >= 0.52
        OPTIONAL MATCH (node)-[r]-(m)
        WITH node, score,
             collect(DISTINCT {{
               rel: type(r),
               neighbor: m.name,
               neighbor_label: [l IN labels(m) WHERE l <> 'LoreNode'][0]
             }})[..5] AS connections
        RETURN node.name AS name,
               [l IN labels(node) WHERE l <> 'LoreNode'] AS labels,
               node.description AS description,
               properties(node) AS props,
               connections,
               score
        ORDER BY score DESC
        LIMIT $limit
        """
        try:
            res = await session.run(
                cypher,
                parameters={
                    "index_name": settings.VECTOR_INDEX_NAME,
                    "k": limit * 2,
                    "embedding": query_embedding,
                    "limit": limit,
                },
            )
            return await res.data()
        except Neo4jError as e:
            logger.warning(f"Vector search warning (falling back to graph matching): {e.message}")
            return []
        except Exception as e:
            logger.warning(f"Unexpected vector search exception: {e}")
            return []

    async def retrieve_hybrid_context(
        self, query: str, max_entities: int = 6
    ) -> Tuple[str, List[SourceCitation], List[str]]:
        """
        Performs hybrid retrieval combining:
        1. Vector Similarity Search over node descriptions
        2. Foundational Concept & World Anchor queries (for broad lore)
        3. Exact Keyword / Token Cypher Matching (fallback)
        4. 1-hop & 2-hop Graph Edge Traversal
        """
        if not db.driver:
            raise RuntimeError("Neo4j database driver is uninitialized.")

        tokens = self.extract_search_tokens(query)
        is_broad = self.is_broad_query(query)
        records: List[Dict[str, Any]] = []

        async with db.driver.session() as session:
            # 1. Vector Search
            try:
                query_vec = await self.embedder.embed_query(query)
                v_results = await self.vector_similarity_search(session, query_vec, limit=max_entities)
                if v_results:
                    records.extend(v_results)
                    logger.info(f"Retrieved {len(v_results)} entities via Vector Similarity Search.")
            except Exception as e:
                logger.warning(f"Vector embedding step skipped: {e}")

            # 2. Broad Concept Anchors (when query asks for overarching story / world lore)
            if is_broad or len(records) < 3:
                broad_cypher = """
                MATCH (n)
                WHERE n:Concept OR n:Region OR n:Boss OR n:Location OR n:Class
                OPTIONAL MATCH (n)-[r]-(m)
                WITH n, collect(DISTINCT {
                  rel: type(r),
                  neighbor: m.name,
                  neighbor_label: [l IN labels(m) WHERE l <> 'LoreNode'][0]
                })[..4] AS connections
                RETURN n.name AS name,
                       [l IN labels(n) WHERE l <> 'LoreNode'] AS labels,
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
                existing = {r.get("name") for r in records}
                for br in broad_records:
                    if br.get("name") not in existing:
                        records.append(br)

            # 3. Targeted Keyword Matching
            if tokens and len(records) < max_entities:
                keyword_cypher = """
                MATCH (n)
                WHERE toLower(n.name) CONTAINS toLower($raw_query)
                   OR ANY(token IN $tokens WHERE toLower(n.name) CONTAINS token)
                   OR (n.description IS NOT NULL AND ANY(token IN $tokens WHERE toLower(n.description) CONTAINS token))
                OPTIONAL MATCH (n)-[r]-(m)
                WITH n, collect(DISTINCT {
                  rel: type(r),
                  neighbor: m.name,
                  neighbor_label: [l IN labels(m) WHERE l <> 'LoreNode'][0]
                })[..5] AS connections
                RETURN n.name AS name,
                       [l IN labels(n) WHERE l <> 'LoreNode'] AS labels,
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
                    keyword_cypher,
                    parameters={
                        "raw_query": query.strip(),
                        "tokens": tokens,
                        "limit": max_entities,
                    },
                )
                kw_records = await res.data()
                existing = {r.get("name") for r in records}
                for kr in kw_records:
                    if kr.get("name") not in existing:
                        records.append(kr)

        # 4. Construct Formatted GraphRAG Context & Provenance Citations
        context_blocks: List[str] = []
        sources: List[SourceCitation] = []
        entities_found: List[str] = []

        for rec in records[:max_entities]:
            name = rec.get("name")
            if not name:
                continue

            labels = self._clean_labels(rec.get("labels", []))
            desc = rec.get("description")
            raw_props = rec.get("props", {})
            props = self._sanitize_properties(raw_props)
            connections = rec.get("connections", [])

            entities_found.append(name)
            primary_label = labels[0] if labels else "Entity"
            cat_type = props.get("category") or props.get("type") or primary_label

            sources.append(
                SourceCitation(
                    name=name,
                    labels=labels,
                    category_or_type=str(cat_type),
                )
            )

            # Build markdown context block for LLM prompt
            block = f"### [SOURCE: {name}] ({':'.join(labels)})\n"
            if desc:
                block += f"**In-Game Description:** \"{desc}\"\n"
            if props.get("quote"):
                block += f"**Dialogue / Quote:** \"{props.get('quote')}\"\n"
            if props.get("locationRaw"):
                block += f"**In-Game Location:** {props.get('locationRaw')}\n"
            if props.get("role"):
                block += f"**Role:** {props.get('role')}\n"
            if props.get("effect"):
                block += f"**Effect / Ability:** {props.get('effect')}\n"
            if props.get("region"):
                block += f"**Region:** {props.get('region')}\n"

            # Add 1-hop graph connections
            valid_rels = [
                f"- Connected to `{c['neighbor']}` via `[:{c['rel']}]` ({c.get('neighbor_label', 'Node')})"
                for c in connections
                if c.get("rel") and c.get("neighbor")
            ]
            if valid_rels:
                block += "**Connected Graph Facts:**\n" + "\n".join(valid_rels) + "\n"

            context_blocks.append(block)

        if not context_blocks:
            context_str = "No specific lore entities or graph facts were found matching this query in the Lands Between database."
        else:
            context_str = (
                "=== ELDEN RING KNOWLEDGE GRAPH & VECTOR CONTEXT ===\n\n"
                + "\n\n".join(context_blocks)
            )

        return context_str, sources, entities_found


# ===========================================================================
# 3. Groq LLM Narrative Synthesis Engine
# ===========================================================================
class GroqSynthesisEngine:
    """Coordinates with the Groq API to synthesize grounded narratives with automatic model fallback."""

    def __init__(self) -> None:
        self.client: Optional[AsyncGroq] = None
        self._cached_working_model: Optional[str] = None

    def get_client(self) -> AsyncGroq:
        """Initializes and returns the AsyncGroq client."""
        if not self.client:
            api_key = settings.GROQ_API_KEY.strip()
            if not api_key:
                raise ValueError("GROQ_API_KEY is not configured in backend/.env.")
            self.client = AsyncGroq(api_key=api_key)
        return self.client

    async def get_available_models(self) -> List[str]:
        """Fetches active chat models authorized for the current API key."""
        try:
            client = self.get_client()
            res = await client.models.list()
            return [m.id for m in res.data if not m.id.startswith("whisper") and "guard" not in m.id.lower()]
        except Exception as e:
            logger.warning(f"Could not fetch Groq models list: {e}")
            return []

    async def synthesize(self, question: str, graph_context: str) -> str:
        """Synthesizes a grounded lore narrative using Groq LLM with automatic model failover."""
        if not settings.GROQ_API_KEY or not settings.GROQ_API_KEY.strip():
            return (
                "⚔️ **Groq API Key Not Configured:**\n\n"
                "Graph context was retrieved from Neo4j, but no `GROQ_API_KEY` was found in `backend/.env`.\n\n"
                "Please configure your key in `backend/.env`:\n"
                "```env\nGROQ_API_KEY=gsk_your_key_here\nGROQ_MODEL=openai/gpt-oss-120b\n```"
            )

        client = self.get_client()

        user_content = (
            f"User Question: {question}\n\n"
            f"{graph_context}\n\n"
            f"Synthesize an eloquent, immersive lore narrative answering the question based STRICTLY on the in-game sources and graph relationships above."
        )

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        # Prioritize cached model, configured model, then production fallback list
        configured = settings.GROQ_MODEL.strip()
        candidate_models: List[str] = []
        if self._cached_working_model:
            candidate_models.append(self._cached_working_model)
        if configured and configured not in candidate_models:
            candidate_models.append(configured)
        for m in PRODUCTION_MODELS:
            if m not in candidate_models:
                candidate_models.append(m)

        last_error = None

        for model_id in candidate_models:
            try:
                logger.info(f"Synthesizing narrative with Groq model: '{model_id}'")
                response = await client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=1024,
                )
                answer = response.choices[0].message.content
                self._cached_working_model = model_id
                return answer or "The lore remains obscured within the fog of the Lands Between."

            except (NotFoundError, APIError) as e:
                err_str = str(e).lower()
                if isinstance(e, NotFoundError) or "model_not_found" in err_str or "decommissioned" in err_str:
                    logger.warning(f"Model '{model_id}' unavailable on Groq. Trying fallback...")
                    last_error = e
                    continue
                logger.error(f"Groq API error with model '{model_id}': {e}")
                raise RuntimeError(f"Groq API error: {str(e)}")

            except Exception as e:
                logger.error(f"Unexpected error with model '{model_id}': {e}")
                last_error = e
                break

        # Dynamic fallback: query API directly
        discovered = await self.get_available_models()
        for model_id in discovered:
            if model_id in candidate_models:
                continue
            try:
                logger.info(f"Trying discovered Groq model: '{model_id}'")
                response = await client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=1024,
                )
                answer = response.choices[0].message.content
                self._cached_working_model = model_id
                return answer or "The lore remains obscured within the fog of the Lands Between."
            except Exception as e:
                last_error = e

        raise RuntimeError(f"Failed to generate completion from Groq API. Last error: {str(last_error)}")


# ===========================================================================
# 4. Master GraphRAG Pipeline Orchestrator
# ===========================================================================
class GraphRAGEngine:
    """Production GraphRAG orchestrator unifying Vector Embeddings, Neo4j Graph Traversal, and Groq LLM."""

    def __init__(self) -> None:
        self.embedding_engine = EmbeddingEngine()
        self.retrieval_engine = GraphRetrievalEngine(self.embedding_engine)
        self.synthesis_engine = GroqSynthesisEngine()

    async def ask_lore(self, question: str, max_entities: int = 6) -> LoreAskResponse:
        """End-to-end GraphRAG pipeline: question ➔ vector search ➔ graph traversal ➔ Groq synthesis."""
        clean_question = question.strip()
        if not clean_question:
            raise ValueError("Question cannot be empty.")

        # 1. Retrieve hybrid vector + graph context
        context_str, sources, entities = await self.retrieval_engine.retrieve_hybrid_context(
            query=clean_question, max_entities=max_entities
        )

        # 2. Synthesize narrative via Groq
        answer = await self.synthesis_engine.synthesize(
            question=clean_question, graph_context=context_str
        )

        return LoreAskResponse(
            question=clean_question,
            answer=answer,
            sources_used=sources,
            context_used=context_str,
        )

    async def get_context(self, question: str, limit: int = 5) -> LoreContextResponse:
        """Retrieves raw GraphRAG prompt context and citations without invoking the LLM."""
        context_str, sources, entities = await self.retrieval_engine.retrieve_hybrid_context(
            query=question, max_entities=limit
        )
        return LoreContextResponse(
            query=question,
            entities_found=entities,
            synthesized_context=context_str,
            sources=sources,
        )


# Global singleton instance optimized for FastAPI dependency injection
graphrag_engine = GraphRAGEngine()
