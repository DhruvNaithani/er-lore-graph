from fastapi import APIRouter

from app.api.v1.endpoints import health, lore

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["Health"])
api_router.include_router(lore.router, prefix="/lore", tags=["Lore Knowledge Graph"])
