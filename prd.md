<PRD_DOCUMENT>
# PRODUCT REQUIREMENTS DOCUMENT (PRD)
## Project Name: Elden Ring Lore Archaeologist

---

### 1. Product Vision & Scope
*   **Elevator Pitch:** A GraphRAG-powered full-stack web application that synthesizes cryptic, fragmented Elden Ring in-game lore (item descriptions, dialogue, armor sets) into cohesive narratives, mapping entity relationships through a knowledge graph to answer complex lore queries accurately.
*   **Target Audience:** Soulsborne players, lore hunters, and tabletop RPG modders looking for deep, context-aware narrative exploration.
*   **Strict Out-of-Scope (Crucial for $0 Scope Management):**
    *   No user authentication, login systems, or persistent user profiles.
    *   No 3D asset rendering or interactive web-gl weapon models.
    *   No direct user-facing database writing or node editing from the UI.
    *   No payment gateways, subscriptions, or premium tiers.

---

### 2. Technical Architecture & Constraints
*   **The $0 Budget Rule:**
    *   **Frontend Hosting:** Vercel (Free tier).
    *   **Backend Hosting:** Render or Railway (Free tier).
    *   **Database:** Neo4j AuraDB (Permanent Free Tier: up to 200k nodes / 400k relationships).
    *   **LLM Inference:** Groq API (Free Tier for Llama 3) or local Ollama runtime.
    *   **Embeddings:** Hugging Face (`all-MiniLM-L6-v2` running locally via Python).
*   **Tech Stack Definition:**
    *   **Backend:** Python 3.10+ with FastAPI, Uvicorn, Pydantic, LangChain, and Neo4j GraphRAG drivers.
    *   **Frontend:** TypeScript, Next.js (React), Tailwind CSS, Framer Motion, and Lucide React.
*   **System Boundaries:**
    *   Strict separation of concerns via Monorepo (`/backend` and `/frontend`).
    *   The frontend communicates exclusively via HTTP JSON contracts (`POST /api/v1/lore/ask`) and is completely decoupled from Neo4j or LLM drivers.

---

### 3. User Stories
*   **Relationship Discovery:** *"As a user, I want to type a character's name and see how they are connected to other characters or items across the game universe."*
*   **Provenance & Citation:** *"As a user, I want to see exactly which in-game item descriptions or dialogue dumps the AI referenced to build its narrative answer."*
*   **Graceful Degradation:** *"As a user, I want a clear, polite error or fallback message if I search for an out-of-domain input (like '145') instead of experiencing an app crash or LLM hallucination."*

---

### 4. Data & AI Strategy
*   **Ingestion Plan:**
    *   Acquire open-source ERDB JSON datasets (`items.json`, `spells.json`) and Carian Archive dialogue text dumps.
    *   Process data via offline Python scripts (`scripts/ingest_erdb.py`) using entity-centric chunking to treat each item/dialogue block as a distinct, unified document.
*   **Graph Schema (Neo4j):**
    *   **Allowed Nodes:** `Character`, `Item`, `Location`, `Magic`, `Concept`.
    *   **Allowed Relationships (Edges):** `WIELDS`, `LOCATED_IN`, `LEARNED_FROM`, `RELATED_TO`, `CREATED_BY`.
*   **System Prompt Template:**
    ```text
    You are the Elden Ring Lore Archaeologist, an expert historian of the Lands Between. 
    Answer the user's question using ONLY the retrieved Neo4j graph context and item descriptions provided below. 
    If the context does not contain enough information to answer the question, state gracefully that the lore remains obscured. 
    Do not answer questions outside the Elden Ring universe. 
    Always cite the specific item names or sources used in your explanation.
    ```
</PRD_DOCUMENT>