from typing import Any, Dict
from fastapi import APIRouter, status

from app.core.config import settings
from app.core.database import db

router = APIRouter()


@router.get("", status_code=status.HTTP_200_OK)
async def health_check() -> Dict[str, Any]:
    """Health check endpoint for Next.js frontend and monitoring."""
    db_connected = await db.verify_connectivity()

    return {
        "status": "healthy" if db_connected else "degraded",
        "service": settings.PROJECT_NAME,
        "database": {
            "type": "Neo4j AuraDB",
            "connected": db_connected,
            "uri": settings.NEO4J_URI if db_connected else "unreachable",
        },
        "version": "1.0.0",
    }
