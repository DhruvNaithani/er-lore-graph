"use client";

import React, { useState, useEffect } from "react";
import {
  Sparkles,
  Search,
  GitMerge,
  BookOpen,
  Server,
  Layers,
  ArrowRight,
  RefreshCw,
  ExternalLink,
  Shield,
  MapPin,
  Flame,
  User,
  Sword,
  XCircle,
  MessageSquare,
  Send,
  HelpCircle,
  CheckCircle2,
} from "lucide-react";
import {
  searchEntities,
  getEntityDetails,
  findLorePath,
  retrieveLoreContext,
  checkHealth,
  askLore,
} from "../lib/api";
import {
  EntityNode,
  EntityDetailResponse,
  PathResponse,
  LoreContextResponse,
  LoreAskResponse,
} from "../lib/types";

const CATEGORIES = ["All", "Weapon", "Boss", "NPC", "Location", "Sorcery", "Incantation", "Armor", "Talisman"];

const SAMPLE_PROMPTS = [
  "Give a summary of the world and its main regions.",
  "What is the connection between Merchant Kalé and Church of Elleh?",
  "Tell me about the Abductor Virgins and Volcano Manor.",
  "What lore is attached to the Hand Axe and who wields it?",
];

export default function LoreArchaeologistDashboard() {
  const [activeTab, setActiveTab] = useState<"ask" | "search" | "path" | "rag">("ask");

  // Health State
  const [health, setHealth] = useState<any>(null);

  // Ask LLM State
  const [question, setQuestion] = useState("Give a summary of the world and its main regions.");
  const [askResponse, setAskResponse] = useState<LoreAskResponse | null>(null);
  const [isAsking, setIsAsking] = useState(false);
  const [showContext, setShowContext] = useState(false);

  // Search State
  const [searchQuery, setSearchQuery] = useState("Hand Axe");
  const [selectedLabel, setSelectedLabel] = useState("All");
  const [searchResults, setSearchResults] = useState<EntityNode[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [selectedEntity, setSelectedEntity] = useState<EntityDetailResponse | null>(null);
  const [isLoadingDetails, setIsLoadingDetails] = useState(false);

  // Path Finder State
  const [sourceName, setSourceName] = useState("Merchant Kalé");
  const [targetName, setTargetName] = useState("Church Of Elleh");
  const [pathResult, setPathResult] = useState<PathResponse | null>(null);
  const [isFindingPath, setIsFindingPath] = useState(false);

  // GraphRAG Context State
  const [ragPrompt, setRagPrompt] = useState("What is the connection between Merchant Kalé and the Church of Elleh?");
  const [ragContext, setRagContext] = useState<LoreContextResponse | null>(null);
  const [isRetrievingContext, setIsRetrievingContext] = useState(false);

  // Global Error
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    checkHealth()
      .then(setHealth)
      .catch((err) => setErrorMessage(err.message));
  }, []);

  const handleAsk = async (promptToAsk?: string) => {
    const q = promptToAsk || question;
    if (!q.trim()) return;
    setIsAsking(true);
    setErrorMessage(null);
    try {
      const res = await askLore(q);
      setAskResponse(res);
    } catch (err: any) {
      setErrorMessage(err.message);
    } finally {
      setIsAsking(false);
    }
  };

  const handleSearch = async (query: string, label: string) => {
    if (!query.trim()) return;
    setIsSearching(true);
    setErrorMessage(null);
    try {
      const results = await searchEntities(query, label, 12);
      setSearchResults(results);
      if (results.length > 0) {
        loadDetails(results[0].name);
      } else {
        setSelectedEntity(null);
      }
    } catch (err: any) {
      setErrorMessage(err.message);
    } finally {
      setIsSearching(false);
    }
  };

  const loadDetails = async (name: string) => {
    setIsLoadingDetails(true);
    try {
      const details = await getEntityDetails(name);
      setSelectedEntity(details);
    } catch (err: any) {
      console.error(err);
    } finally {
      setIsLoadingDetails(false);
    }
  };

  const handleFindPath = async () => {
    if (!sourceName.trim() || !targetName.trim()) return;
    setIsFindingPath(true);
    setErrorMessage(null);
    try {
      const res = await findLorePath(sourceName, targetName, 4);
      setPathResult(res);
    } catch (err: any) {
      setErrorMessage(err.message);
    } finally {
      setIsFindingPath(false);
    }
  };

  const handleRetrieveContext = async () => {
    if (!ragPrompt.trim()) return;
    setIsRetrievingContext(true);
    setErrorMessage(null);
    try {
      const res = await retrieveLoreContext(ragPrompt, 5);
      setRagContext(res);
    } catch (err: any) {
      setErrorMessage(err.message);
    } finally {
      setIsRetrievingContext(false);
    }
  };

  const getLabelIcon = (labels: string[]) => {
    if (labels.includes("Weapon")) return <Sword size={16} color="#c6a052" />;
    if (labels.includes("Boss") || labels.includes("NPC")) return <User size={16} color="#f87171" />;
    if (labels.includes("Location")) return <MapPin size={16} color="#38bdf8" />;
    if (labels.includes("Magic") || labels.includes("Sorcery") || labels.includes("Incantation"))
      return <Flame size={16} color="#c084fc" />;
    return <Shield size={16} color="#a1a1aa" />;
  };

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "#0b0c10", color: "#e2e8f0", fontFamily: "sans-serif" }}>
      {/* Top Navbar */}
      <header style={{ borderBottom: "1px solid #1f222e", backgroundColor: "#11131a", padding: "1rem 2rem", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <Sparkles color="#d4af37" size={24} />
          <div>
            <h1 style={{ margin: 0, fontSize: "1.25rem", fontWeight: 700, letterSpacing: "0.05em", color: "#f8fafc" }}>
              ELDEN RING LORE ARCHAEOLOGIST
            </h1>
            <span style={{ fontSize: "0.75rem", color: "#94a3b8" }}>GraphRAG Knowledge Engine & Groq Llama 3</span>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <span style={{
            fontSize: "0.75rem",
            padding: "0.25rem 0.6rem",
            borderRadius: "9999px",
            backgroundColor: health?.database?.connected ? "rgba(34, 197, 94, 0.15)" : "rgba(239, 68, 68, 0.15)",
            color: health?.database?.connected ? "#4ade80" : "#f87171",
            border: `1px solid ${health?.database?.connected ? "rgba(34, 197, 94, 0.3)" : "rgba(239, 68, 68, 0.3)"}`,
            display: "flex",
            alignItems: "center",
            gap: "0.35rem"
          }}>
            <Server size={12} />
            {health?.database?.connected ? "Neo4j AuraDB (427+ Nodes)" : "Neo4j Offline"}
          </span>
        </div>
      </header>

      {/* Navigation Tabs */}
      <div style={{ borderBottom: "1px solid #1f222e", padding: "0 2rem", display: "flex", gap: "1.5rem" }}>
        <button
          onClick={() => setActiveTab("ask")}
          style={{
            padding: "0.85rem 0.25rem",
            background: "none",
            border: "none",
            borderBottom: activeTab === "ask" ? "2px solid #d4af37" : "2px solid transparent",
            color: activeTab === "ask" ? "#d4af37" : "#94a3b8",
            fontWeight: 600,
            fontSize: "0.9rem",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem"
          }}
        >
          <MessageSquare size={16} /> Ask Archaeologist (LLM)
        </button>

        <button
          onClick={() => {
            setActiveTab("search");
            if (searchResults.length === 0) handleSearch("Hand Axe", "All");
          }}
          style={{
            padding: "0.85rem 0.25rem",
            background: "none",
            border: "none",
            borderBottom: activeTab === "search" ? "2px solid #d4af37" : "2px solid transparent",
            color: activeTab === "search" ? "#d4af37" : "#94a3b8",
            fontWeight: 600,
            fontSize: "0.9rem",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem"
          }}
        >
          <Search size={16} /> Knowledge Graph Search
        </button>

        <button
          onClick={() => setActiveTab("path")}
          style={{
            padding: "0.85rem 0.25rem",
            background: "none",
            border: "none",
            borderBottom: activeTab === "path" ? "2px solid #d4af37" : "2px solid transparent",
            color: activeTab === "path" ? "#d4af37" : "#94a3b8",
            fontWeight: 600,
            fontSize: "0.9rem",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem"
          }}
        >
          <GitMerge size={16} /> Path Finder
        </button>

        <button
          onClick={() => setActiveTab("rag")}
          style={{
            padding: "0.85rem 0.25rem",
            background: "none",
            border: "none",
            borderBottom: activeTab === "rag" ? "2px solid #d4af37" : "2px solid transparent",
            color: activeTab === "rag" ? "#d4af37" : "#94a3b8",
            fontWeight: 600,
            fontSize: "0.9rem",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem"
          }}
        >
          <BookOpen size={16} /> Graph Context Inspector
        </button>
      </div>

      {/* Main Content */}
      <main style={{ padding: "2rem", maxWidth: "1400px", margin: "0 auto" }}>
        {errorMessage && (
          <div style={{
            padding: "0.75rem 1rem",
            backgroundColor: "rgba(239, 68, 68, 0.15)",
            border: "1px solid rgba(239, 68, 68, 0.4)",
            borderRadius: "6px",
            color: "#f87171",
            marginBottom: "1.5rem",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem",
            fontSize: "0.875rem"
          }}>
            <XCircle size={18} />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* TAB: ASK ARCHAEOLOGIST (LLM GRAPHRAG) */}
        {activeTab === "ask" && (
          <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            {/* Input Box */}
            <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.75rem", marginBottom: "1.5rem" }}>
              <h2 style={{ margin: "0 0 0.5rem 0", color: "#f8fafc", fontSize: "1.3rem" }}>
                Consult the Lore Archaeologist
              </h2>
              <p style={{ margin: "0 0 1.25rem 0", fontSize: "0.875rem", color: "#94a3b8" }}>
                Ask anything about Elden Ring. Queries are answered by synthesizing in-game item descriptions and Neo4j graph relationships via Groq Llama 3.
              </p>

              <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1rem" }}>
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleAsk()}
                  placeholder="Ask a question about the Lands Between..."
                  style={{
                    flex: 1,
                    padding: "0.85rem 1rem",
                    backgroundColor: "#161822",
                    border: "1px solid #272a38",
                    borderRadius: "6px",
                    color: "#f8fafc",
                    fontSize: "0.95rem"
                  }}
                />
                <button
                  onClick={() => handleAsk()}
                  disabled={isAsking}
                  style={{
                    padding: "0.85rem 1.5rem",
                    backgroundColor: "#d4af37",
                    color: "#0b0c10",
                    fontWeight: 600,
                    borderRadius: "6px",
                    border: "none",
                    cursor: isAsking ? "not-allowed" : "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "0.5rem"
                  }}
                >
                  <Send size={16} />
                  {isAsking ? "Synthesizing..." : "Ask Lore"}
                </button>
              </div>

              {/* Sample Prompt Suggestions */}
              <div>
                <span style={{ fontSize: "0.75rem", color: "#64748b", textTransform: "uppercase", display: "block", marginBottom: "0.5rem" }}>
                  Prompt Suggestions:
                </span>
                <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                  {SAMPLE_PROMPTS.map((p, idx) => (
                    <button
                      key={idx}
                      onClick={() => {
                        setQuestion(p);
                        handleAsk(p);
                      }}
                      style={{
                        padding: "0.3rem 0.65rem",
                        backgroundColor: "#161822",
                        border: "1px solid #232736",
                        borderRadius: "4px",
                        color: "#94a3b8",
                        fontSize: "0.775rem",
                        cursor: "pointer",
                        textAlign: "left"
                      }}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Answer Display */}
            {isAsking && (
              <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "2.5rem", textAlign: "center", color: "#d4af37" }}>
                <RefreshCw size={28} style={{ animation: "spin 1s linear infinite" }} />
                <p style={{ marginTop: "1rem", fontSize: "0.95rem", color: "#cbd5e1" }}>
                  Traversing Neo4j knowledge graph & synthesizing narrative with Groq Llama 3...
                </p>
              </div>
            )}

            {askResponse && !isAsking && (
              <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.75rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.25rem", borderBottom: "1px solid #232736", paddingBottom: "0.75rem" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <Sparkles color="#d4af37" size={20} />
                    <h3 style={{ margin: 0, color: "#f8fafc", fontSize: "1.1rem" }}>Archaeologist Narrative</h3>
                  </div>
                  <button
                    onClick={() => setShowContext(!showContext)}
                    style={{
                      background: "none",
                      border: "1px solid #272a38",
                      color: "#94a3b8",
                      padding: "0.3rem 0.6rem",
                      borderRadius: "4px",
                      fontSize: "0.75rem",
                      cursor: "pointer"
                    }}
                  >
                    {showContext ? "Hide Graph Context" : "Inspect Graph Context"}
                  </button>
                </div>

                {/* Narrative Text */}
                <div style={{
                  color: "#e2e8f0",
                  lineHeight: 1.7,
                  fontSize: "0.975rem",
                  whiteSpace: "pre-wrap",
                  marginBottom: "1.5rem"
                }}>
                  {askResponse.answer}
                </div>

                {/* In-Game Citations */}
                {askResponse.sources_used.length > 0 && (
                  <div style={{ borderTop: "1px solid #232736", paddingTop: "1rem" }}>
                    <span style={{ fontSize: "0.75rem", color: "#d4af37", textTransform: "uppercase", letterSpacing: "0.05em", fontWeight: 600, display: "block", marginBottom: "0.5rem" }}>
                      In-Game Sources Cited ({askResponse.sources_used.length}):
                    </span>
                    <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                      {askResponse.sources_used.map((s, idx) => (
                        <div
                          key={idx}
                          style={{
                            padding: "0.35rem 0.75rem",
                            backgroundColor: "#161822",
                            border: "1px solid #272a38",
                            borderRadius: "6px",
                            fontSize: "0.8rem",
                            display: "flex",
                            alignItems: "center",
                            gap: "0.4rem"
                          }}
                        >
                          {getLabelIcon(s.labels)}
                          <span style={{ color: "#f8fafc", fontWeight: 500 }}>{s.name}</span>
                          <span style={{ color: "#64748b", fontSize: "0.7rem" }}>({s.category_or_type})</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Raw Context Collapsible */}
                {showContext && (
                  <div style={{ marginTop: "1.5rem", borderTop: "1px dashed #272a38", paddingTop: "1rem" }}>
                    <span style={{ fontSize: "0.75rem", color: "#94a3b8", textTransform: "uppercase", display: "block", marginBottom: "0.5rem" }}>
                      Underlying GraphRAG Prompt Context:
                    </span>
                    <pre style={{
                      backgroundColor: "#0b0c10",
                      padding: "1rem",
                      borderRadius: "6px",
                      border: "1px solid #232736",
                      color: "#a7f3d0",
                      fontSize: "0.8rem",
                      fontFamily: "monospace",
                      whiteSpace: "pre-wrap",
                      maxHeight: "350px",
                      overflowY: "auto"
                    }}>
                      {askResponse.context_used}
                    </pre>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: KNOWLEDGE GRAPH SEARCH */}
        {activeTab === "search" && (
          <div>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
              <div style={{ flex: 1, minWidth: "300px", display: "flex", position: "relative" }}>
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleSearch(searchQuery, selectedLabel)}
                  placeholder="Search weapons, bosses, spells, locations, or lore fragments..."
                  style={{
                    width: "100%",
                    padding: "0.75rem 1rem",
                    backgroundColor: "#161822",
                    border: "1px solid #272a38",
                    borderRadius: "6px",
                    color: "#f8fafc",
                    fontSize: "0.95rem"
                  }}
                />
              </div>
              <button
                onClick={() => handleSearch(searchQuery, selectedLabel)}
                disabled={isSearching}
                style={{
                  padding: "0.75rem 1.5rem",
                  backgroundColor: "#d4af37",
                  color: "#0b0c10",
                  fontWeight: 600,
                  borderRadius: "6px",
                  border: "none",
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem"
                }}
              >
                <Search size={16} />
                {isSearching ? "Querying Cypher..." : "Search Graph"}
              </button>
            </div>

            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1.75rem", overflowX: "auto", paddingBottom: "0.5rem" }}>
              {CATEGORIES.map((cat) => (
                <button
                  key={cat}
                  onClick={() => {
                    setSelectedLabel(cat);
                    handleSearch(searchQuery, cat);
                  }}
                  style={{
                    padding: "0.35rem 0.85rem",
                    borderRadius: "9999px",
                    fontSize: "0.8rem",
                    fontWeight: 500,
                    border: selectedLabel === cat ? "1px solid #d4af37" : "1px solid #272a38",
                    backgroundColor: selectedLabel === cat ? "rgba(212, 175, 55, 0.15)" : "#161822",
                    color: selectedLabel === cat ? "#d4af37" : "#94a3b8",
                    cursor: "pointer"
                  }}
                >
                  {cat}
                </button>
              ))}
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1.2fr", gap: "1.5rem" }}>
              <div>
                <h3 style={{ fontSize: "0.9rem", color: "#94a3b8", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
                  Entities Found ({searchResults.length})
                </h3>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", maxHeight: "650px", overflowY: "auto" }}>
                  {searchResults.map((node) => (
                    <div
                      key={node.id || node.name}
                      onClick={() => loadDetails(node.name)}
                      style={{
                        padding: "1rem",
                        backgroundColor: selectedEntity?.entity.name === node.name ? "#1c1f2e" : "#13151e",
                        border: selectedEntity?.entity.name === node.name ? "1px solid #d4af37" : "1px solid #232736",
                        borderRadius: "8px",
                        cursor: "pointer",
                        transition: "all 0.15s ease"
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.35rem" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                          {getLabelIcon(node.labels)}
                          <span style={{ fontWeight: 600, color: "#f8fafc", fontSize: "0.95rem" }}>{node.name}</span>
                        </div>
                        <span style={{ fontSize: "0.75rem", color: "#d4af37", backgroundColor: "rgba(212, 175, 55, 0.1)", padding: "0.15rem 0.4rem", borderRadius: "4px" }}>
                          {node.labels.filter((l) => l !== "LoreNode").join(" : ")}
                        </span>
                      </div>
                      {node.description && (
                        <p style={{ margin: 0, fontSize: "0.825rem", color: "#94a3b8", overflow: "hidden", textOverflow: "ellipsis", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical" }}>
                          {node.description}
                        </p>
                      )}
                    </div>
                  ))}
                  {searchResults.length === 0 && !isSearching && (
                    <div style={{ padding: "2rem", textAlign: "center", color: "#64748b", border: "1px dashed #272a38", borderRadius: "8px" }}>
                      No nodes found matching your query.
                    </div>
                  )}
                </div>
              </div>

              <div>
                <h3 style={{ fontSize: "0.9rem", color: "#94a3b8", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
                  Selected Lore Node & 1-Hop Graph
                </h3>
                {isLoadingDetails ? (
                  <div style={{ padding: "3rem", textAlign: "center", color: "#d4af37" }}>
                    <RefreshCw size={24} style={{ animation: "spin 1s linear infinite" }} />
                    <p style={{ marginTop: "0.75rem", fontSize: "0.875rem" }}>Traversing Graph Neighborhood...</p>
                  </div>
                ) : selectedEntity ? (
                  <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.5rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", borderBottom: "1px solid #232736", paddingBottom: "1rem", marginBottom: "1rem" }}>
                      <div>
                        <h2 style={{ margin: 0, fontSize: "1.4rem", color: "#f8fafc" }}>{selectedEntity.entity.name}</h2>
                        <div style={{ display: "flex", gap: "0.35rem", marginTop: "0.35rem" }}>
                          {selectedEntity.entity.labels
                            .filter((l) => l !== "LoreNode")
                            .map((l) => (
                              <span key={l} style={{ fontSize: "0.75rem", backgroundColor: "#232736", color: "#cbd5e1", padding: "0.15rem 0.5rem", borderRadius: "4px" }}>
                                {l}
                              </span>
                            ))}
                        </div>
                      </div>
                      {selectedEntity.entity.image && (
                        <img
                          src={selectedEntity.entity.image}
                          alt={selectedEntity.entity.name}
                          style={{ width: "64px", height: "64px", objectFit: "contain", borderRadius: "6px", backgroundColor: "#0b0c10", border: "1px solid #272a38" }}
                        />
                      )}
                    </div>

                    {selectedEntity.entity.description && (
                      <div style={{ marginBottom: "1.25rem" }}>
                        <h4 style={{ margin: "0 0 0.4rem 0", fontSize: "0.8rem", color: "#d4af37", textTransform: "uppercase" }}>In-Game Lore Description</h4>
                        <p style={{ margin: 0, fontSize: "0.875rem", color: "#cbd5e1", lineHeight: 1.5, backgroundColor: "#0b0c10", padding: "0.85rem", borderRadius: "6px", borderLeft: "3px solid #d4af37" }}>
                          "{selectedEntity.entity.description}"
                        </p>
                      </div>
                    )}

                    {Object.entries(selectedEntity.entity.properties).filter(([k, v]) => k !== "embedding" && k !== "id" && k !== "elementId" && !Array.isArray(v)).length > 0 && (
                      <div style={{ marginBottom: "1.25rem" }}>
                        <h4 style={{ margin: "0 0 0.4rem 0", fontSize: "0.8rem", color: "#94a3b8", textTransform: "uppercase" }}>Attributes & Flavor</h4>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                          {Object.entries(selectedEntity.entity.properties)
                            .filter(([k, v]) => k !== "embedding" && k !== "id" && k !== "elementId" && !Array.isArray(v))
                            .map(([k, v]) => (
                              <span key={k} style={{ fontSize: "0.775rem", backgroundColor: "#1c1f2e", padding: "0.25rem 0.5rem", borderRadius: "4px", color: "#94a3b8" }}>
                                <strong style={{ color: "#e2e8f0" }}>{k}:</strong> {String(v)}
                              </span>
                            ))}
                        </div>
                      </div>
                    )}

                    <div>
                      <h4 style={{ margin: "0 0 0.6rem 0", fontSize: "0.8rem", color: "#d4af37", textTransform: "uppercase" }}>
                        Graph Connections ({selectedEntity.relationships.length})
                      </h4>
                      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                        {selectedEntity.relationships.map((rel, idx) => (
                          <div
                            key={idx}
                            style={{
                              padding: "0.6rem 0.85rem",
                              backgroundColor: "#161822",
                              borderRadius: "6px",
                              border: "1px solid #232736",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              fontSize: "0.825rem"
                            }}
                          >
                            <span style={{ color: "#cbd5e1", fontWeight: 600 }}>{rel.source_name}</span>
                            <span style={{ color: "#d4af37", fontFamily: "monospace", fontSize: "0.75rem", backgroundColor: "rgba(212, 175, 55, 0.1)", padding: "0.1rem 0.4rem", borderRadius: "4px" }}>
                              -[:{rel.type}]-&gt;
                            </span>
                            <span
                              onClick={() => loadDetails(rel.target_name)}
                              style={{ color: "#38bdf8", cursor: "pointer", textDecoration: "underline" }}
                            >
                              {rel.target_name}
                            </span>
                          </div>
                        ))}
                        {selectedEntity.relationships.length === 0 && (
                          <span style={{ fontSize: "0.8rem", color: "#64748b" }}>No direct outgoing relationships stored.</span>
                        )}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div style={{ padding: "3rem", textAlign: "center", color: "#64748b", border: "1px dashed #272a38", borderRadius: "8px" }}>
                    Select an entity from the left to view its connected knowledge graph.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: PATH FINDER */}
        {activeTab === "path" && (
          <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.75rem", marginBottom: "1.5rem" }}>
              <h3 style={{ margin: "0 0 0.5rem 0", color: "#f8fafc" }}>Semantic Path Traversal</h3>
              <p style={{ margin: "0 0 1.25rem 0", fontSize: "0.875rem", color: "#94a3b8" }}>
                Find the shortest Cypher traversal path connecting two disparate Elden Ring entities.
              </p>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr auto", gap: "1rem", alignItems: "flex-end" }}>
                <div>
                  <label style={{ display: "block", fontSize: "0.75rem", color: "#94a3b8", marginBottom: "0.25rem" }}>Origin Entity</label>
                  <input
                    type="text"
                    value={sourceName}
                    onChange={(e) => setSourceName(e.target.value)}
                    placeholder="e.g. Merchant Kalé"
                    style={{ width: "100%", padding: "0.65rem 0.85rem", backgroundColor: "#161822", border: "1px solid #272a38", borderRadius: "6px", color: "#f8fafc" }}
                  />
                </div>
                <div>
                  <label style={{ display: "block", fontSize: "0.75rem", color: "#94a3b8", marginBottom: "0.25rem" }}>Target Entity</label>
                  <input
                    type="text"
                    value={targetName}
                    onChange={(e) => setTargetName(e.target.value)}
                    placeholder="e.g. Church Of Elleh"
                    style={{ width: "100%", padding: "0.65rem 0.85rem", backgroundColor: "#161822", border: "1px solid #272a38", borderRadius: "6px", color: "#f8fafc" }}
                  />
                </div>
                <button
                  onClick={handleFindPath}
                  disabled={isFindingPath}
                  style={{
                    padding: "0.65rem 1.25rem",
                    backgroundColor: "#d4af37",
                    color: "#0b0c10",
                    fontWeight: 600,
                    borderRadius: "6px",
                    border: "none",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "0.5rem"
                  }}
                >
                  <GitMerge size={16} />
                  {isFindingPath ? "Traversing..." : "Find Path"}
                </button>
              </div>
            </div>

            {pathResult && (
              <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.5rem" }}>
                <h4 style={{ margin: "0 0 1rem 0", color: "#d4af37", textTransform: "uppercase", fontSize: "0.85rem" }}>
                  Traversal Outcome: {pathResult.found ? `Connection Found (${pathResult.length} hops)` : "No Connection"}
                </h4>

                {pathResult.found ? (
                  <div>
                    <div style={{ padding: "1rem", backgroundColor: "#0b0c10", borderRadius: "6px", border: "1px solid #232736", fontFamily: "monospace", fontSize: "0.9rem", color: "#38bdf8", marginBottom: "1rem" }}>
                      {pathResult.summary}
                    </div>

                    <h5 style={{ margin: "1rem 0 0.5rem 0", color: "#94a3b8" }}>Path Steps:</h5>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                      {pathResult.nodes.map((node, i) => (
                        <React.Fragment key={i}>
                          <div style={{ padding: "0.5rem 0.85rem", backgroundColor: "#1c1f2e", border: "1px solid #d4af37", borderRadius: "6px" }}>
                            <span style={{ fontWeight: 600, color: "#f8fafc", fontSize: "0.85rem" }}>{node.name}</span>
                            <span style={{ display: "block", fontSize: "0.7rem", color: "#d4af37" }}>{node.labels.join(" : ")}</span>
                          </div>
                          {i < pathResult.relationships.length && (
                            <div style={{ display: "flex", alignItems: "center", color: "#94a3b8", fontSize: "0.75rem", gap: "0.25rem" }}>
                              <ArrowRight size={14} color="#d4af37" />
                              <span style={{ fontFamily: "monospace" }}>[:{pathResult.relationships[i]}]</span>
                              <ArrowRight size={14} color="#d4af37" />
                            </div>
                          )}
                        </React.Fragment>
                      ))}
                    </div>
                  </div>
                ) : (
                  <p style={{ margin: 0, color: "#94a3b8", fontSize: "0.875rem" }}>{pathResult.summary}</p>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 4: GRAPHRAG CONTEXT PREVIEW */}
        {activeTab === "rag" && (
          <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.75rem", marginBottom: "1.5rem" }}>
              <h3 style={{ margin: "0 0 0.5rem 0", color: "#f8fafc" }}>GraphRAG Retrieval Context Generator</h3>
              <p style={{ margin: "0 0 1.25rem 0", fontSize: "0.875rem", color: "#94a3b8" }}>
                Test the exact structured context and in-game item citations retrieved for LLM narrative synthesis.
              </p>

              <div style={{ display: "flex", gap: "1rem" }}>
                <input
                  type="text"
                  value={ragPrompt}
                  onChange={(e) => setRagPrompt(e.target.value)}
                  placeholder="e.g. What is the connection between Merchant Kalé and Church of Elleh?"
                  style={{ flex: 1, padding: "0.65rem 0.85rem", backgroundColor: "#161822", border: "1px solid #272a38", borderRadius: "6px", color: "#f8fafc" }}
                />
                <button
                  onClick={handleRetrieveContext}
                  disabled={isRetrievingContext}
                  style={{
                    padding: "0.65rem 1.25rem",
                    backgroundColor: "#d4af37",
                    color: "#0b0c10",
                    fontWeight: 600,
                    borderRadius: "6px",
                    border: "none",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "0.5rem"
                  }}
                >
                  <BookOpen size={16} />
                  {isRetrievingContext ? "Extracting..." : "Generate Context"}
                </button>
              </div>
            </div>

            {ragContext && (
              <div style={{ backgroundColor: "#13151e", border: "1px solid #272a38", borderRadius: "8px", padding: "1.5rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                  <h4 style={{ margin: 0, color: "#d4af37", textTransform: "uppercase", fontSize: "0.85rem" }}>
                    Retrieved Graph Context ({ragContext.entities_found.length} Entities Cited)
                  </h4>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    {ragContext.sources.map((s, idx) => (
                      <span key={idx} style={{ fontSize: "0.75rem", backgroundColor: "#232736", color: "#38bdf8", padding: "0.15rem 0.4rem", borderRadius: "4px" }}>
                        {s.name} ({s.category_or_type})
                      </span>
                    ))}
                  </div>
                </div>

                <pre style={{
                  backgroundColor: "#0b0c10",
                  padding: "1rem",
                  borderRadius: "6px",
                  border: "1px solid #232736",
                  color: "#a7f3d0",
                  fontSize: "0.85rem",
                  fontFamily: "monospace",
                  whiteSpace: "pre-wrap",
                  lineHeight: 1.5,
                  maxHeight: "500px",
                  overflowY: "auto",
                  margin: 0
                }}>
                  {ragContext.synthesized_context}
                </pre>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
