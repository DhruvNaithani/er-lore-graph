<PROJECT_CONTEXT_BOX>
### PROJECT OVERVIEW: ELDEN RING LORE ARCHAEOLOGIST

#### 1. Core Purpose & Concept
- **App Name / Concept:** Elden Ring Lore Archaeologist
- **Goal:** A full-stack AI web application acting as a lore engine for Elden Ring. It synthesizes fragmented, cryptic in-game lore (item descriptions, dialogue, armor sets) into cohesive stories and answers user questions accurately using GraphRAG.
- **Budget Constraint:** Strict $0-cost stack across all layers (free tiers & open-source tools).

#### 2. Domain & Data Sources
- **Domain:** Elden Ring (Soulsborne lore: characters, items, magic, locations, faction relationships).
- **Data Sets:**
  - **ERDB (Elden Ring Database):** Open-source JSON files (`items.json`, `spells.json`, etc.) containing structured item names and flavor text.
  - **Carian Archive:** Text dumps of all in-game NPC dialogue and menu text.

#### 3. Full-Stack Tech Architecture
- **Architecture Pattern:** Decoupled Full-Stack Monorepo (Clean boundary between Frontend & Backend).
- **Backend (The Brain - Python):**
  - **Framework:** FastAPI + Uvicorn + Pydantic (Data validation & HTTP API routing).
  - **AI / RAG Framework:** LangChain / `neo4j-graphrag` / `sentence-transformers`.
  - **Embedding Model:** `all-MiniLM-L6-v2` (Local, $0 cost via Hugging Face).
  - **LLM Execution:** Groq API (Free Tier for Llama 3) OR Ollama (Local Llama 3 execution).
  - **Hosting:** Render / Railway (Free tier).
- **Frontend (The Face - TypeScript):**
  - **Framework:** Next.js (React) + TypeScript.
  - **Styling & UI:** Tailwind CSS + Framer Motion (Animations) + Lucide React (Icons).
  - **Data Fetching:** SWR or `@tanstack/react-query` (Managing HTTP state & loading states).
  - **Hosting:** Vercel (Free tier).
- **Database (The Library - Graph DB):**
  - **Engine:** Neo4j (Neo4j AuraDB Free Cloud Tier or Local Neo4j Desktop).
  - **Data Structure:** Knowledge Graph storing Entities (Nodes: Characters, Items, Magic, Locations) and Relationships (Edges: `WIELDS`, `LEARNED_FROM`, `LOCATED_IN`, `RELATED_TO`).

#### 4. Data Processing & Pipeline Strategy
- **Entity-Centric Chunking:** Ingests JSON items as discrete entity documents rather than arbitrary text splits.
- **Graph Extraction:** Uses an LLM transformer (`LLMGraphTransformer`) to read raw flavor text and extract Nodes and Edges into Neo4j.
- **RAG Query Lifecycle:**
  1. User inputs a prompt into Next.js UI (e.g., *"Why did Malenia fight Radahn?"*).
  2. Next.js sends an HTTP `POST` JSON request (`/api/ask-lore`) to FastAPI.
  3. FastAPI queries Neo4j for connected nodes/edges and retrieves relevant context.
  4. FastAPI passes the context and user query to the LLM (Groq/Ollama).
  5. LLM generates a grounded lore response.
  6. FastAPI returns a JSON payload (`{ "lore_answer": "...", "sources_used": [...] }`) back to Next.js.

#### 5. Project Directory Structure
elden-ring-lore-engine/
├── data/              # Raw ERDB JSONs and text dumps
├── backend/           # Python FastAPI backend
│   ├── main.py        # API routes and CORS handling
│   ├── services/      # GraphRAG & LLM logic
│   ├── models/        # Pydantic schemas (Request/Response contracts)
│   └── scripts/       # One-time ingestion script for Neo4j
└── frontend/          # TypeScript Next.js frontend
    ├── app/           # Next.js pages/routes
    ├── components/    # UI components (SearchBar, LoreCard)
    └── lib/           # API fetch helpers (HTTP requests to backend)

#### 6. Key System Boundaries & Rules
- **Boundary of Ignorance:** Frontend never connects directly to Neo4j or LLMs; Backend never renders HTML/UI. They communicate strictly over HTTP using JSON.
- **Stateless API:** The FastAPI server treats each request as independent, retrieving fresh context from Neo4j per query.
- **Validation & Fallbacks:** Inputs breaking data-types trigger FastAPI Pydantic `422` validation errors. Inputs out of domain (e.g., `"145"`) trigger a clean "No lore found" response rather than LLM hallucinations.
</PROJECT_CONTEXT_BOX>