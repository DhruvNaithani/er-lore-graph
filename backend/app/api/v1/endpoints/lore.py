from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.models.lore import (
    EntityDetailResponse,
    EntityNode,
    LoreAskRequest,
    LoreAskResponse,
    LoreContextRequest,
    LoreContextResponse,
    PathRequest,
    PathResponse,
)
from app.services.graph_service import graph_service
from app.services.llm_service import llm_service
from app.services.lore_service import lore_service

router = APIRouter()


@router.post("/ask", response_model=LoreAskResponse, status_code=status.HTTP_200_OK)
async def ask_lore(payload: LoreAskRequest) -> LoreAskResponse:
    """
    Primary GraphRAG endpoint: Extracts Neo4j context for a user question and synthesizes
    an accurate, grounded lore narrative using Groq's Llama 3 with in-game source citations.
    """
    try:
        # 1. Retrieve dense GraphRAG context from Neo4j
        graph_context, sources, entities = await lore_service.retrieve_context_for_query(
            query=payload.question, max_entities=6
        )

        # 2. Generate narrative via Groq LLM
        answer = await llm_service.generate_lore_answer(
            question=payload.question, graph_context=graph_context
        )

        return LoreAskResponse(
            question=payload.question,
            answer=answer,
            sources_used=sources,
            context_used=graph_context,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating lore response: {str(e)}",
        )


@router.get("/search", response_model=List[EntityNode], status_code=status.HTTP_200_OK)
async def search_entities(
    q: str = Query(..., min_length=1, description="Search term across name and description"),
    label: Optional[str] = Query(None, description="Optional entity label filter (e.g. Weapon, Boss, NPC, Location, Item)"),
    limit: int = Query(10, ge=1, le=50, description="Max results to return"),
) -> List[EntityNode]:
    """Search for lore entities across the knowledge graph."""
    try:
        return await graph_service.search_entities(query=q, label=label, limit=limit)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error executing graph search: {str(e)}",
        )


@router.get("/entity/{name_or_id}", response_model=EntityDetailResponse, status_code=status.HTTP_200_OK)
async def get_entity_details(name_or_id: str) -> EntityDetailResponse:
    """Retrieve full entity lore attributes, citations, and 1-hop connected neighbors."""
    try:
        detail = await graph_service.get_entity_neighborhood(name_or_id=name_or_id)
        if not detail:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Entity '{name_or_id}' was not found in the lore knowledge graph.",
            )
        return detail
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving entity details: {str(e)}",
        )


@router.post("/path", response_model=PathResponse, status_code=status.HTTP_200_OK)
async def find_lore_path(payload: PathRequest) -> PathResponse:
    """Find the shortest semantic connection path between two entities in the lore graph."""
    try:
        return await graph_service.find_lore_path(
            source_name=payload.source_name,
            target_name=payload.target_name,
            max_depth=payload.max_depth,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error computing lore path: {str(e)}",
        )


@router.post("/context", response_model=LoreContextResponse, status_code=status.HTTP_200_OK)
async def retrieve_lore_context(payload: LoreContextRequest) -> LoreContextResponse:
    """Retrieve structured GraphRAG lore context and citations for downstream LLM synthesis."""
    try:
        return await graph_service.retrieve_lore_context(
            query=payload.query, limit=payload.limit
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving GraphRAG context: {str(e)}",
        )

