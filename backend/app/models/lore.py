from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EntityNode(BaseModel):
    """Represents a node entity from the Neo4j Lore Graph."""
    id: Optional[str] = None
    name: str
    labels: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    image: Optional[str] = None
    properties: Dict[str, Any] = Field(default_factory=dict)


class GraphRelationship(BaseModel):
    """Represents a directional relationship between two entities."""
    source_name: str
    type: str
    target_name: str
    properties: Dict[str, Any] = Field(default_factory=dict)


class EntityDetailResponse(BaseModel):
    """Full detail view of an entity and its 1-hop graph neighborhood."""
    entity: EntityNode
    relationships: List[GraphRelationship] = Field(default_factory=list)
    connected_nodes: List[EntityNode] = Field(default_factory=list)


class PathRequest(BaseModel):
    """Request payload for finding a relationship path between two entities."""
    source_name: str = Field(..., description="Starting entity name (e.g., 'Ranni')")
    target_name: str = Field(..., description="Target entity name (e.g., 'Radahn')")
    max_depth: int = Field(default=3, ge=1, le=5, description="Maximum hops to traverse")


class PathResponse(BaseModel):
    """Response containing the shortest path between two lore entities."""
    found: bool
    source: str
    target: str
    length: int = 0
    nodes: List[Dict[str, Any]] = Field(default_factory=list)
    relationships: List[str] = Field(default_factory=list)
    summary: str = ""


class LoreContextRequest(BaseModel):
    """Request for extracting GraphRAG lore context for LLM synthesis."""
    query: str = Field(..., min_length=2, description="User's lore question or prompt")
    limit: int = Field(default=5, ge=1, le=20, description="Max entities to retrieve")


class SourceCitation(BaseModel):
    """A cited in-game lore source."""
    name: str
    labels: List[str]
    category_or_type: Optional[str] = None


class LoreContextResponse(BaseModel):
    """Structured context retrieved from Neo4j, formatted for LLM consumption."""
    query: str
    entities_found: List[str] = Field(default_factory=list)
    synthesized_context: str
    sources: List[SourceCitation] = Field(default_factory=list)


class LoreAskRequest(BaseModel):
    """Natural language question to be answered by GraphRAG."""
    question: str = Field(..., min_length=2, description="Natural language lore question")


class LoreAskResponse(BaseModel):
    """Complete answer produced by GraphRAG LLM narrative synthesis."""
    question: str
    answer: str
    sources_used: List[SourceCitation] = Field(default_factory=list)
    context_used: str

