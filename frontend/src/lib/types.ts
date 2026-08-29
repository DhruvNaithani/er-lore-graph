export interface EntityNode {
  id?: string;
  name: string;
  labels: string[];
  description?: string;
  image?: string;
  properties: Record<string, any>;
}

export interface GraphRelationship {
  source_name: string;
  type: string;
  target_name: string;
  properties: Record<string, any>;
}

export interface EntityDetailResponse {
  entity: EntityNode;
  relationships: GraphRelationship[];
  connected_nodes: EntityNode[];
}

export interface PathRequest {
  source_name: string;
  target_name: string;
  max_depth?: number;
}

export interface PathResponse {
  found: boolean;
  source: string;
  target: string;
  length: number;
  nodes: Array<{ name: string; labels: string[]; id?: string }>;
  relationships: string[];
  summary: string;
}

export interface SourceCitation {
  name: string;
  labels: string[];
  category_or_type?: string;
}

export interface LoreContextResponse {
  query: string;
  entities_found: string[];
  synthesized_context: string;
  sources: SourceCitation[];
}

export interface LoreAskRequest {
  question: string;
}

export interface LoreAskResponse {
  question: string;
  answer: string;
  sources_used: SourceCitation[];
  context_used: string;
}

