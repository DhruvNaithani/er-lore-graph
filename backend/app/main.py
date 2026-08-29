import logging
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.database import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown lifecycle events."""
    logger.info("Starting Elden Ring Lore Archaeologist API...")
    await db.connect()

    is_connected = await db.verify_connectivity()
    if is_connected:
        logger.info("Successfully connected and verified Neo4j AuraDB instance.")
    else:
        logger.warning(
            "Could not verify Neo4j connection on startup. Check NEO4J_URI/credentials."
        )

    yield

    logger.info("Shutting down Elden Ring Lore Archaeologist API...")
    await db.close()


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure Cross-Origin Resource Sharing (CORS) for Frontend
cors_origins = settings.BACKEND_CORS_ORIGINS
allow_all = "*" in cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=not allow_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount aggregated API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
async def root() -> Dict[str, str]:
    """Root entry point with welcome message and doc link."""
    return {
        "message": f"Welcome to the {settings.PROJECT_NAME} API.",
        "documentation": "/docs",
        "health": f"{settings.API_V1_STR}/health",
        "lore_search": f"{settings.API_V1_STR}/lore/search?q=Radahn",
    }
