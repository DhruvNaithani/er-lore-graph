#!/usr/bin/env python3
"""
Elden Ring Lore Archaeologist - Full ERDB Dataset Downloader
Fetches 100% of in-game records across all categories from the open API with pagination
and saves them directly into `backend/data/` for complete GraphRAG lore coverage.
"""

import json
import logging
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, List

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ERDB_Fetcher")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
BASE_URL = "https://eldenring.fanapis.com/api"

# Endpoints and target file names
CATEGORIES: Dict[str, str] = {
    "weapons": "weapons.json",
    "armors": "armors.json",
    "shields": "shields.json",
    "bosses": "bosses.json",
    "npcs": "npcs.json",
    "locations": "locations.json",
    "items": "items.json",
    "talismans": "tailisman.json",
    "sorceries": "sorceries.json",
    "incantations": "incantations.json",
    "ashes": "ashes.json",
    "spirits": "spirits.json",
    "ammos": "ammos.json",
    "classes": "classes.json",
    "creatures": "creature.json",
}


def fetch_all_for_category(category: str) -> List[Dict[str, Any]]:
    """Fetches all paginated records for a specific category."""
    all_data: List[Dict[str, Any]] = []
    page = 0
    limit = 100

    headers = {"User-Agent": "EldenRingLoreArchaeologist/1.0"}

    while True:
        url = f"{BASE_URL}/{category}?limit={limit}&page={page}"
        logger.info(f"Fetching {category} (page {page}, limit {limit})...")

        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))

                if not payload.get("success"):
                    logger.warning(f"Failed response for {category} page {page}")
                    break

                records = payload.get("data", [])
                total = payload.get("total", 0)

                if not records:
                    break

                all_data.extend(records)
                logger.info(f"  -> Collected {len(all_data)} of {total} {category}")

                if len(all_data) >= total:
                    break

                page += 1
                time.sleep(0.3)  # Respect rate limits

        except urllib.error.HTTPError as e:
            logger.warning(f"HTTP Error {e.code} on {category} page {page}: {e.reason}")
            break
        except Exception as e:
            logger.warning(f"Network error on {category} page {page}: {e}")
            break

    return all_data


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("\n" + "=" * 65)
    print(" 📥 DOWNLOADING COMPLETE ELDEN RING ERDB DATASET")
    print("=" * 65)

    total_records = 0

    for endpoint, filename in CATEGORIES.items():
        records = fetch_all_for_category(endpoint)
        if records:
            output_file = DATA_DIR / filename
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump({"success": True, "count": len(records), "total": len(records), "data": records}, f, indent=2)
            logger.info(f"💾 Saved {len(records)} items to {output_file.name}")
            total_records += len(records)
        else:
            logger.warning(f"⚠️ No new data fetched for {endpoint}; keeping existing file.")

    print("\n" + "=" * 65)
    print(f"✨ Finished! Downloaded a total of {total_records} lore records into backend/data/")
    print("👉 Next step: Run `python -m scripts.ingest_erdb` to populate Neo4j with the full dataset.")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    main()
