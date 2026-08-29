#!/usr/bin/env python3
"""
Elden Ring Lore Archaeologist - Vector Index & Node Embedding Pipeline
Generates 384-dimensional dense vector embeddings for all knowledge graph nodes
and builds a native Neo4j Vector Index for fast semantic similarity search.
"""

import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from neo4j import GraphDatabase, Driver, Session
from neo4j.exceptions import Neo4jError

# Ensure backend root is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.services.embedding_service import embedding_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("Vector_Embedder")

BATCH_SIZE = 100


def get_sync_driver() -> Driver:
    """Initializes a synchronous driver connection to Neo4j."""
    if not settings.NEO4J_URI or not settings.NEO4J_PASSWORD:
        raise ValueError("Neo4j credentials not configured in environment/.env!")
    return GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
    )


def apply_lore_node_labels(session: Session) -> int:
    """Labels all searchable entities with :LoreNode for unified vector indexing."""
    logger.info("Applying :LoreNode label across all entity labels...")
    query = """
    MATCH (n)
    WHERE n:Concept OR n:Weapon OR n:Armor OR n:Shield OR n:Item OR n:Talisman
       OR n:Sorcery OR n:Incantation OR n:AshOfWar OR n:Spirit OR n:Ammo
       OR n:Boss OR n:NPC OR n:Location OR n:Class OR n:Creature
    SET n:LoreNode
    RETURN count(n) AS total
    """
    res = session.run(query).single()
    count = res["total"] if res else 0
    logger.info(f"Tagged {count} nodes with label :LoreNode.")
    return count


def create_vector_index(session: Session) -> None:
    """Creates the native Neo4j Vector Index on :LoreNode(embedding)."""
    index_name = settings.VECTOR_INDEX_NAME
    dimensions = settings.VECTOR_DIMENSIONS

    logger.info(f"Ensuring Neo4j Vector Index '{index_name}' exists ({dimensions} dimensions, cosine)...")
    query = f"""
    CREATE VECTOR INDEX {index_name} IF NOT EXISTS
    FOR (n:LoreNode) ON (n.embedding)
    OPTIONS {{indexConfig: {{
      `vector.dimensions`: {dimensions},
      `vector.similarity_function`: 'cosine'
    }}}}
    """
    try:
        session.run(query)
        logger.info(f"Vector index '{index_name}' is ready.")
    except Neo4jError as e:
        logger.warning(f"Vector index creation notice: {e.message}")


def embed_and_update_nodes(session: Session) -> int:
    """Fetches all :LoreNode records, computes embeddings, and stores them in Neo4j."""
    logger.info("Fetching node descriptions for embedding generation...")

    # Fetch nodes needing embeddings or all nodes
    fetch_query = """
    MATCH (n:LoreNode)
    RETURN elementId(n) AS elem_id,
           n.name AS name,
           labels(n) AS labels,
           n.description AS description,
           n.quote AS quote,
           n.effect AS effect,
           n.category AS category
    """
    records = session.run(fetch_query).data()
    total_nodes = len(records)
    logger.info(f"Found {total_nodes} nodes to embed.")

    if total_nodes == 0:
        return 0

    # Process in batches
    updated_count = 0
    for i in range(0, total_nodes, BATCH_SIZE):
        batch_records = records[i : i + BATCH_SIZE]

        # Prepare rich semantic text per node
        texts_to_embed = []
        for r in batch_records:
            name = r.get("name") or ""
            labels_str = " ".join([l for l in r.get("labels", []) if l != "LoreNode"])
            desc = r.get("description") or ""
            quote = r.get("quote") or ""
            effect = r.get("effect") or ""
            cat = r.get("category") or ""

            # Dense composite text representation
            text = f"Entity: {name}. Type: {labels_str}. {cat}. {desc} {quote} {effect}".strip()
            texts_to_embed.append(text)

        # Batch encode with sentence-transformers
        vectors = embedding_service.embed_documents(texts_to_embed)

        # Prepare payload for Cypher UNWIND
        update_payload = []
        for r, vec in zip(batch_records, vectors):
            update_payload.append({
                "elem_id": r["elem_id"],
                "embedding": vec,
            })

        # Update Neo4j nodes
        update_query = """
        UNWIND $batch AS item
        MATCH (n) WHERE elementId(n) = item.elem_id
        SET n.embedding = item.embedding
        """
        session.run(update_query, parameters={"batch": update_payload})
        updated_count += len(update_payload)
        logger.info(f"  -> Embedded {updated_count}/{total_nodes} nodes...")

    return updated_count


def main():
    start_time = time.time()
    print("\n" + "=" * 65)
    print(" 🧠 ELDEN RING LORE ARCHAEOLOGIST - VECTOR EMBEDDING PIPELINE")
    print("=" * 65)

    driver = None
    try:
        driver = get_sync_driver()
        driver.verify_connectivity()
        logger.info("Connected to Neo4j AuraDB.")

        with driver.session() as session:
            # 1. Apply :LoreNode label
            apply_lore_node_labels(session)

            # 2. Create Vector Index
            create_vector_index(session)

            # 3. Compute and store embeddings
            count = embed_and_update_nodes(session)

        elapsed = time.time() - start_time
        print("\n" + "=" * 65)
        print(f"✨ Success! Embedded {count} knowledge graph nodes in {elapsed:.2f} seconds.")
        print(f"🎯 Native Neo4j Vector Index '{settings.VECTOR_INDEX_NAME}' is now active.")
        print("=" * 65 + "\n")

    except Exception as e:
        logger.error(f"Fatal error during embedding pipeline: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if driver:
            driver.close()
            logger.info("Neo4j driver closed.")


if __name__ == "__main__":
    main()
