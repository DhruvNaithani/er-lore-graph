import {
  EntityDetailResponse,
  EntityNode,
  LoreAskRequest,
  LoreAskResponse,
  LoreContextResponse,
  PathResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(
      errBody.detail || `API error: ${res.status} ${res.statusText}`
    );
  }
  return res.json();
}

/**
 * Searches the Neo4j knowledge graph for entities by name or description.
 */
export async function searchEntities(
  query: string,
  label?: string,
  limit: number = 10
): Promise<EntityNode[]> {
  const params = new URLSearchParams({ q: query, limit: limit.toString() });
  if (label && label !== "All") {
    params.append("label", label);
  }
  const res = await fetch(`${API_BASE}/api/v1/lore/search?${params.toString()}`, {
    cache: "no-store",
  });
  return handleResponse<EntityNode[]>(res);
}

/**
 * Retrieves full entity details and 1-hop connected neighbors.
 */
export async function getEntityDetails(
  nameOrId: string
): Promise<EntityDetailResponse> {
  const res = await fetch(
    `${API_BASE}/api/v1/lore/entity/${encodeURIComponent(nameOrId)}`,
    { cache: "no-store" }
  );
  return handleResponse<EntityDetailResponse>(res);
}

/**
 * Finds the shortest path between two lore entities.
 */
export async function findLorePath(
  sourceName: string,
  targetName: string,
  maxDepth: number = 3
): Promise<PathResponse> {
  const res = await fetch(`${API_BASE}/api/v1/lore/path`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_name: sourceName,
      target_name: targetName,
      max_depth: maxDepth,
    }),
  });
  return handleResponse<PathResponse>(res);
}

/**
 * Retrieves structured GraphRAG lore context and citations for LLM synthesis.
 */
export async function retrieveLoreContext(
  query: string,
  limit: number = 5
): Promise<LoreContextResponse> {
  const res = await fetch(`${API_BASE}/api/v1/lore/context`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, limit }),
  });
  return handleResponse<LoreContextResponse>(res);
}

/**
 * Asks the Lore Archaeologist a question, invoking the full GraphRAG pipeline + Groq Llama 3.
 */
export async function askLore(
  question: string
): Promise<LoreAskResponse> {
  const res = await fetch(`${API_BASE}/api/v1/lore/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  return handleResponse<LoreAskResponse>(res);
}

/**
 * Checks backend and database health status.
 */
export async function checkHealth(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/health`, { cache: "no-store" });
  return handleResponse<any>(res);
}
