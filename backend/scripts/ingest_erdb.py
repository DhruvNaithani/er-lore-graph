#!/usr/bin/env python3
"""
Elden Ring Lore Archaeologist - Bulk Data Ingestion Pipeline (Phases 3 & 4)
Loads all ERDB JSON datasets into Neo4j AuraDB with schema constraints, indexes,
and semantic knowledge graph relationships.
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from neo4j import GraphDatabase, Driver, Session
from neo4j.exceptions import Neo4jError

# Ensure backend root is on sys.path regardless of working directory
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ERDB_Ingest")

DATA_DIR = BACKEND_DIR / "data"
BATCH_SIZE = 100


# ---------------------------------------------------------------------------
# Neo4j Driver Initializer
# ---------------------------------------------------------------------------
def get_sync_driver() -> Driver:
    """Creates a synchronous Neo4j driver using app settings."""
    if not settings.NEO4J_URI or not settings.NEO4J_PASSWORD:
        raise ValueError(
            "NEO4J_URI or NEO4J_PASSWORD is not configured in environment/.env!"
        )
    return GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
        max_connection_lifetime=30 * 60,
        max_connection_pool_size=50,
    )


# ---------------------------------------------------------------------------
# Phase 3: Schema Constraints & Indexes
# ---------------------------------------------------------------------------
CONSTRAINTS_AND_INDEXES = [
    # Unique Constraints (Prevent duplicate nodes and enforce data integrity)
    "CREATE CONSTRAINT unique_weapon_id IF NOT EXISTS FOR (n:Weapon) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_armor_id IF NOT EXISTS FOR (n:Armor) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_shield_id IF NOT EXISTS FOR (n:Shield) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_item_id IF NOT EXISTS FOR (n:Item) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_talisman_id IF NOT EXISTS FOR (n:Talisman) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_sorcery_id IF NOT EXISTS FOR (n:Sorcery) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_incantation_id IF NOT EXISTS FOR (n:Incantation) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_ash_id IF NOT EXISTS FOR (n:AshOfWar) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_spirit_id IF NOT EXISTS FOR (n:Spirit) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_ammo_id IF NOT EXISTS FOR (n:Ammo) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_boss_id IF NOT EXISTS FOR (n:Boss) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_npc_id IF NOT EXISTS FOR (n:NPC) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_location_id IF NOT EXISTS FOR (n:Location) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_creature_id IF NOT EXISTS FOR (n:Creature) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_concept_id IF NOT EXISTS FOR (n:Concept) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT unique_region_name IF NOT EXISTS FOR (n:Region) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT unique_category_name IF NOT EXISTS FOR (n:Category) REQUIRE n.name IS UNIQUE",
    # Text Indexes for Fast Search & GraphRAG Retrieval
    "CREATE INDEX index_concept_name IF NOT EXISTS FOR (n:Concept) ON (n.name)",
    "CREATE INDEX index_weapon_name IF NOT EXISTS FOR (n:Weapon) ON (n.name)",
    "CREATE INDEX index_item_name IF NOT EXISTS FOR (n:Item) ON (n.name)",
    "CREATE INDEX index_boss_name IF NOT EXISTS FOR (n:Boss) ON (n.name)",
    "CREATE INDEX index_npc_name IF NOT EXISTS FOR (n:NPC) ON (n.name)",
    "CREATE INDEX index_location_name IF NOT EXISTS FOR (n:Location) ON (n.name)",
    "CREATE INDEX index_sorcery_name IF NOT EXISTS FOR (n:Sorcery) ON (n.name)",
    "CREATE INDEX index_incantation_name IF NOT EXISTS FOR (n:Incantation) ON (n.name)",
    "CREATE INDEX index_character_name IF NOT EXISTS FOR (n:Character) ON (n.name)",
]


def setup_schema(session: Session) -> None:
    """Applies unique constraints and indexes to the graph database."""
    logger.info("Initializing Neo4j Graph Schema (Constraints & Indexes)...")
    for statement in CONSTRAINTS_AND_INDEXES:
        try:
            session.run(statement)
        except Neo4jError as e:
            logger.warning(f"Schema statement warning: {e.message}")
    logger.info("Graph schema initialized successfully.")


# ---------------------------------------------------------------------------
# Utility: JSON File Loader
# ---------------------------------------------------------------------------
def load_json_records(filename: str) -> List[Dict[str, Any]]:
    """Loads records from a JSON file in the backend/data directory."""
    file_path = DATA_DIR / filename
    if not file_path.exists():
        logger.warning(f"File not found: {file_path}")
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        elif isinstance(data, list):
            return data
        return []


def chunk_list(data: List[Any], size: int):
    """Yield successive chunks from list."""
    for i in range(0, len(data), size):
        yield data[i : i + size]


# ---------------------------------------------------------------------------
# Ingestion Handlers (Batched Cypher Queries)
# ---------------------------------------------------------------------------

def ingest_locations(session: Session) -> int:
    """Ingests Location and Region nodes and (Location)-[:IN_REGION]->(Region) relationships."""
    records = load_json_records("locations.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS loc
    MERGE (l:Location {id: loc.id})
    SET l.name = loc.name,
        l.image = loc.image,
        l.description = loc.description,
        l.region = loc.region
    WITH l, loc
    WHERE loc.region IS NOT NULL AND trim(loc.region) <> ""
    MERGE (r:Region {name: trim(loc.region)})
    MERGE (l)-[:IN_REGION]->(r)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🏰 Ingested {count} Locations & Regions")
    return count


def ingest_weapons(session: Session) -> int:
    """Ingests Weapon nodes, Category nodes, and (Weapon)-[:BELONGS_TO]->(Category)."""
    records = load_json_records("weapons.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS w
    MERGE (node:Weapon:Item {id: w.id})
    SET node.name = w.name,
        node.image = w.image,
        node.description = w.description,
        node.weight = w.weight,
        node.category = w.category
    WITH node, w
    WHERE w.category IS NOT NULL AND trim(w.category) <> ""
    MERGE (c:Category {name: trim(w.category)})
    MERGE (node)-[:BELONGS_TO]->(c)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"⚔️ Ingested {count} Weapons & Weapon Categories")
    return count


def ingest_armors(session: Session) -> int:
    """Ingests Armor nodes, Category nodes, and (Armor)-[:BELONGS_TO]->(Category)."""
    records = load_json_records("armors.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS a
    MERGE (node:Armor:Item {id: a.id})
    SET node.name = a.name,
        node.image = a.image,
        node.description = a.description,
        node.category = a.category
    WITH node, a
    WHERE a.category IS NOT NULL AND trim(a.category) <> ""
    MERGE (c:Category {name: trim(a.category)})
    MERGE (node)-[:BELONGS_TO]->(c)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🛡️ Ingested {count} Armor pieces")
    return count


def ingest_shields(session: Session) -> int:
    """Ingests Shield nodes, Category nodes, and (Shield)-[:BELONGS_TO]->(Category)."""
    records = load_json_records("shields.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS s
    MERGE (node:Shield:Item {id: s.id})
    SET node.name = s.name,
        node.image = s.image,
        node.description = s.description,
        node.category = s.category,
        node.weight = s.weight
    WITH node, s
    WHERE s.category IS NOT NULL AND trim(s.category) <> ""
    MERGE (c:Category {name: trim(s.category)})
    MERGE (node)-[:BELONGS_TO]->(c)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🛡️ Ingested {count} Shields")
    return count


def ingest_talismans(session: Session) -> int:
    """Ingests Talisman nodes."""
    records = load_json_records("tailisman.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS t
    MERGE (node:Talisman:Item {id: t.id})
    SET node.name = t.name,
        node.image = t.image,
        node.description = t.description,
        node.effect = t.effect
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"💍 Ingested {count} Talismans")
    return count


def ingest_items(session: Session) -> int:
    """Ingests generic Items / Consumables / Reusables."""
    records = load_json_records("items.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS item
    MERGE (node:Item {id: item.id})
    SET node.name = item.name,
        node.image = item.image,
        node.description = item.description,
        node.type = item.type,
        node.effect = item.effect
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🧪 Ingested {count} General Items & Consumables")
    return count


def ingest_sorceries(session: Session) -> int:
    """Ingests Sorcery magic nodes."""
    records = load_json_records("sorceries.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS s
    MERGE (node:Sorcery:Magic {id: s.id})
    SET node.name = s.name,
        node.image = s.image,
        node.description = s.description,
        node.type = s.type,
        node.cost = s.cost,
        node.slots = s.slots,
        node.effects = s.effects
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"✨ Ingested {count} Sorceries")
    return count


def ingest_incantations(session: Session) -> int:
    """Ingests Incantation magic nodes."""
    records = load_json_records("incantations.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS inc
    MERGE (node:Incantation:Magic {id: inc.id})
    SET node.name = inc.name,
        node.image = inc.image,
        node.description = inc.description,
        node.type = inc.type,
        node.cost = inc.cost,
        node.slots = inc.slots,
        node.effects = inc.effects
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🔥 Ingested {count} Incantations")
    return count


def ingest_ashes(session: Session) -> int:
    """Ingests Ashes of War nodes."""
    records = load_json_records("ashes.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS a
    MERGE (node:AshOfWar:Item {id: a.id})
    SET node.name = a.name,
        node.image = a.image,
        node.description = a.description,
        node.affinity = a.affinity,
        node.skill = a.skill
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"⚔️ Ingested {count} Ashes of War")
    return count


def ingest_spirits(session: Session) -> int:
    """Ingests Spirit Ashes nodes."""
    records = load_json_records("spirits.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS s
    MERGE (node:Spirit:Item {id: s.id})
    SET node.name = s.name,
        node.image = s.image,
        node.description = s.description,
        node.fpCost = s.fpCost,
        node.hpCost = s.hpCost,
        node.effect = s.effect
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"👻 Ingested {count} Spirit Ashes")
    return count


def ingest_ammos(session: Session) -> int:
    """Ingests Ammunition nodes."""
    records = load_json_records("ammos.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS a
    MERGE (node:Ammo:Item {id: a.id})
    SET node.name = a.name,
        node.image = a.image,
        node.description = a.description,
        node.type = a.type
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🏹 Ingested {count} Ammos")
    return count


def ingest_classes(session: Session) -> int:
    """Ingests starting Classes."""
    records = load_json_records("classes.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS c
    MERGE (node:Class {id: c.id})
    SET node.name = c.name,
        node.image = c.image,
        node.description = c.description
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🛡️ Ingested {count} Starting Classes")
    return count


def ingest_creatures(session: Session) -> int:
    """Ingests Creatures, drops, and locations."""
    records = load_json_records("creature.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS c
    MERGE (node:Creature {id: c.id})
    SET node.name = c.name,
        node.image = c.image,
        node.description = c.description,
        node.locationRaw = c.location

    // Connect to drops if present
    WITH node, c
    UNWIND (CASE WHEN c.drops IS NOT NULL THEN c.drops ELSE [] END) AS dropName
    WITH node, trim(dropName) AS cleanDrop
    WHERE cleanDrop <> "" AND cleanDrop <> "None"
    MERGE (dropItem:Item {name: cleanDrop})
    MERGE (node)-[:DROPS]->(dropItem)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"🐺 Ingested {count} Creatures & Drops")
    return count


def ingest_bosses(session: Session) -> int:
    """Ingests Bosses, regions, drops, and location links."""
    records = load_json_records("bosses.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS b
    MERGE (node:Boss:Character {id: b.id})
    SET node.name = b.name,
        node.image = b.image,
        node.description = b.description,
        node.healthPoints = b.healthPoints,
        node.region = b.region,
        node.locationRaw = b.location

    // Connect to Region
    WITH node, b
    WHERE b.region IS NOT NULL AND trim(b.region) <> ""
    MERGE (r:Region {name: trim(b.region)})
    MERGE (node)-[:IN_REGION]->(r)

    // Connect to Drops
    WITH node, b
    UNWIND (CASE WHEN b.drops IS NOT NULL THEN b.drops ELSE [] END) AS dropItemName
    WITH node, b, trim(dropItemName) AS cleanDrop
    WHERE cleanDrop <> "" AND cleanDrop <> "None" AND cleanDrop <> "Other Drops"
    MERGE (dropNode:Item {name: cleanDrop})
    MERGE (node)-[:DROPS]->(dropNode)

    // Connect to Location if location is specified
    WITH node, b
    WHERE b.location IS NOT NULL AND trim(b.location) <> ""
    MERGE (loc:Location {name: trim(b.location)})
    MERGE (node)-[:LOCATED_IN]->(loc)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, batch=chunk)
        count += len(chunk)
    logger.info(f"👑 Ingested {count} Bosses with Regions, Drops, & Locations")
    return count


def ingest_concepts(session: Session) -> int:
    """Ingests foundational world lore concepts and inter-concept relationships."""
    records = load_json_records("concepts.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS c
    MERGE (node:Concept {id: c.id})
    SET node.name = c.name,
        node.category = c.category,
        node.description = c.description,
        node.quote = c.quote

    // Connect to Category
    WITH node, c
    WHERE c.category IS NOT NULL AND trim(c.category) <> ""
    MERGE (cat:Category {name: trim(c.category)})
    MERGE (node)-[:BELONGS_TO]->(cat)

    // Connect to Related Concepts
    WITH node, c
    UNWIND (CASE WHEN c.related_concepts IS NOT NULL THEN c.related_concepts ELSE [] END) AS relName
    WITH node, trim(relName) AS cleanRel
    WHERE cleanRel <> ""
    MERGE (targetConcept:Concept {name: cleanRel})
    MERGE (node)-[:RELATED_TO]->(targetConcept)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, parameters={"batch": chunk})
        count += len(chunk)
    logger.info(f"📜 Ingested {count} Foundational World Concepts & Lore Relationships")
    return count


def ingest_npcs(session: Session) -> int:
    """Ingests NPCs, quotes, roles, and locations."""
    records = load_json_records("npcs.json")
    if not records:
        return 0

    query = """
    UNWIND $batch AS n
    MERGE (node:NPC:Character {id: n.id})
    SET node.name = n.name,
        node.image = n.image,
        node.quote = n.quote,
        node.role = trim(n.role),
        node.locationRaw = n.location

    // Connect to Location
    WITH node, n
    WHERE n.location IS NOT NULL AND trim(n.location) <> ""
    MERGE (loc:Location {name: trim(n.location)})
    MERGE (node)-[:LOCATED_IN]->(loc)
    """
    count = 0
    for chunk in chunk_list(records, BATCH_SIZE):
        session.run(query, parameters={"batch": chunk})
        count += len(chunk)
    logger.info(f"🧙 Ingested {count} NPCs & Dialogues")
    return count


# ---------------------------------------------------------------------------
# Statistics Reporter
# ---------------------------------------------------------------------------
def print_graph_stats(session: Session) -> None:
    """Prints a structured summary of nodes and relationships in Neo4j."""
    node_query = """
    MATCH (n)
    RETURN labels(n) AS labels, count(*) AS count
    ORDER BY count DESC
    """
    rel_query = """
    MATCH ()-[r]->()
    RETURN type(r) AS rel_type, count(*) AS count
    ORDER BY count DESC
    """

    print("\n" + "=" * 55)
    print(" 📊 NEO4J GRAPH REPOSITORY SUMMARY")
    print("=" * 55)

    print("\n--- Node Counts by Label ---")
    node_res = session.run(node_query).data()
    total_nodes = 0
    for row in node_res:
        labels_str = ":".join(row["labels"])
        c = row["count"]
        total_nodes += c
        print(f"  • {labels_str:<32} : {c:>5} nodes")
    print(f"  TOTAL NODES: {total_nodes}")

    print("\n--- Relationship Counts by Type ---")
    rel_res = session.run(rel_query).data()
    total_rels = 0
    for row in rel_res:
        t = row["rel_type"]
        c = row["count"]
        total_rels += c
        print(f"  • -[:{t}]->{' ' * (28 - len(t))} : {c:>5} relationships")
    print(f"  TOTAL RELATIONSHIPS: {total_rels}")
    print("=" * 55 + "\n")


# ---------------------------------------------------------------------------
# Main Execution Pipeline
# ---------------------------------------------------------------------------
def main():
    start_time = time.time()
    print("\n" + "=" * 65)
    print(" 🌟 ELDEN RING LORE ARCHAEOLOGIST - DATA INGESTION PIPELINE")
    print("=" * 65)
    logger.info(f"Connecting to Neo4j database: {settings.NEO4J_URI}...")

    driver = None
    try:
        driver = get_sync_driver()
        driver.verify_connectivity()
        logger.info("Successfully connected to Neo4j AuraDB.")

        with driver.session() as session:
            # 1. Setup Constraints & Indexes
            setup_schema(session)

            # 2. Ingest Foundational World Lore & Concepts First
            ingest_concepts(session)

            # 3. Ingest Reference / Geographic Data
            ingest_locations(session)

            # 4. Ingest Armaments, Items & Spells
            ingest_weapons(session)
            ingest_armors(session)
            ingest_shields(session)
            ingest_talismans(session)
            ingest_items(session)
            ingest_sorceries(session)
            ingest_incantations(session)
            ingest_ashes(session)
            ingest_spirits(session)
            ingest_ammos(session)
            ingest_classes(session)

            # 5. Ingest Entities with Rich Relationships
            ingest_creatures(session)
            ingest_bosses(session)
            ingest_npcs(session)

            # 6. Print Graph Summary
            print_graph_stats(session)

        elapsed = time.time() - start_time
        logger.info(f"✨ Bulk ingestion completed in {elapsed:.2f} seconds.")

    except Exception as e:
        logger.error(f"Fatal error during ingestion pipeline: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if driver:
            driver.close()
            logger.info("Neo4j driver connection closed.")


if __name__ == "__main__":
    main()
