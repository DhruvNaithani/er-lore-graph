from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Elden Ring Lore Archaeologist"
    API_V1_STR: str = "/api/v1"

    # Neo4j AuraDB Configuration
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = ""

    # Groq Cloud API Key & Model Configuration
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Embedding & Vector Index Configuration
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    VECTOR_INDEX_NAME: str = "lore_embedding_index"
    VECTOR_DIMENSIONS: int = 384

    @field_validator("GROQ_MODEL", mode="before")
    @classmethod
    def normalize_groq_model(cls, v: str) -> str:
        """Map legacy model names or default if empty."""
        legacy_map = {
            "llama3-8b-8192": "openai/gpt-oss-20b",
            "llama3-70b-8192": "openai/gpt-oss-120b",
            "llama-3.1-70b-versatile": "openai/gpt-oss-120b",
            "llama-3.1-8b-instant": "openai/gpt-oss-20b",
            "llama-3.3-70b-versatile": "openai/gpt-oss-120b",
        }
        if isinstance(v, str):
            clean = v.strip().strip("'\"")
            if clean in legacy_map:
                return legacy_map[clean]
            return clean if clean else "openai/gpt-oss-120b"
        return "openai/gpt-oss-120b"

    # Allowed CORS Origins
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
