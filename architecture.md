## backend/
├── app/
│   ├── __init__.py
│   ├── main.py                   # FastAPI initialization, CORS, and middleware
│   ├── core/                     # Application configuration & connections
│   │   ├── __init__.py
│   │   ├── config.py             # Pydantic BaseSettings (.env loader)
│   │   └── database.py           # Neo4j driver connection pool & lifecycle
│   ├── api/                      # Versioned HTTP API layer
│   │   ├── __init__.py
│   │   ├── router.py             # Main router aggregating v1 endpoints
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── lore.py       # POST /api/v1/lore/ask endpoint
│   │           └── health.py     # GET /api/v1/health status endpoint
│   ├── models/                   # Pydantic Schemas (Data Contracts)
│   │   ├── __init__.py
│   │   └── lore.py               # LoreRequest, LoreResponse, SourceNode models
│   └── services/                 # Core AI & GraphRAG Business Logic
│       ├── __init__.py
│       ├── graph_service.py      # Neo4j Cypher query execution & node retrieval
│       ├── embedding_service.py  # Local sentence-transformers (all-MiniLM-L6-v2)
│       └── llm_service.py        # Groq/Ollama LLM prompting & context synthesis
├── scripts/                      # Offline Data Ingestion Pipeline
│   ├── __init__.py
│   ├── ingest_erdb.py            # Parses ERDB JSON files into entity documents
│   └── build_graph.py            # LLMGraphTransformer pipeline for Neo4j injection
├── tests/                        # Automated Testing
│   ├── __init__.py
│   ├── test_lore_api.py          # Endpoint integration tests
│   └── test_graph_service.py    # Neo4j query unit tests
├── .env.example                  # Environment variable keys template
├── .gitignore                    # Excludes venv, .env, __pycache__
├── Dockerfile                    # Containerization config for deployment
├── README.md                     # Setup instructions & API usage docs
└── requirements.txt              # Dependencies (fastapi, uvicorn, neo4j, etc.)

## frontend/
├── public/                       # Static assets (fonts, background textures, logos)
│   ├── favicon.ico
│   └── eldritch-bg.webp          # Atmospheric Elden Ring theme background
├── src/                          # Source code root
│   ├── app/                      # Next.js App Router (File-based page routing)
│   │   ├── favicon.ico
│   │   ├── globals.css           # Global Tailwind CSS directives & dark theme styling
│   │   ├── layout.tsx            # Root layout wrapping all pages (fonts, metadata, providers)
│   │   └── page.tsx              # Home / Main Search Page (The core lore interface)
│   ├── components/               # Reusable React UI components
│   │   ├── ui/                   # Atomic UI building blocks (Buttons, Inputs, Spinners)
│   │   │   ├── Button.tsx
│   │   │   ├── Input.tsx
│   │   │   └── GraceLoader.tsx   # Custom loading animation (e.g., golden grace glow)
│   │   ├── LoreSearchBox.tsx     # The interactive search input for character/lore queries
│   │   ├── LoreResultCard.tsx    # Displays the synthesized LLM narrative and markdown text
│   │   └── SourceCitation.tsx    # Renders the cited in-game item descriptions and source nodes
│   ├── lib/                      # Helper utilities and network layer
│   │   ├── api.ts                # HTTP client configuration (fetch wrapper pointing to FastAPI)
│   │   └── types.ts              # TypeScript interfaces matching backend Pydantic models
│   └── hooks/                    # Custom React Hooks
│       └── useLoreSearch.ts      # Manages loading states, API errors, and response caching
├── .env.local                    # Local environment variables (e.g., NEXT_PUBLIC_API_URL)
├── .eslintrc.json                # Linting configuration rules
├── .gitignore                    # Excludes .next, node_modules, and local build files
├── next.config.ts                # Next.js compiler and build configuration
├── package.json                  # Node.js dependencies (next, react, tailwindcss, framer-motion, lucide-react)
├── postcss.config.mjs            # PostCSS configuration for Tailwind CSS
├── README.md                     # Frontend setup instructions and component docs
└── tsconfig.json                 # TypeScript compiler options and path aliases