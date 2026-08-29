import logging
from typing import List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating dense vector embeddings using local sentence-transformers."""

    def __init__(self) -> None:
        self._model = None

    @property
    def model(self):
        """Lazily initialize the local SentenceTransformer model."""
        if self._model is None:
            logger.info(f"Loading embedding model '{settings.EMBEDDING_MODEL_NAME}' into memory...")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
            logger.info("Embedding model loaded successfully.")
        return self._model

    def embed_query(self, text: str) -> List[float]:
        """Generates a 384-dimensional normalized embedding for a search query."""
        clean_text = text.strip()
        if not clean_text:
            return [0.0] * settings.VECTOR_DIMENSIONS
        embedding = self.model.encode(clean_text, normalize_embeddings=True)
        return [float(x) for x in embedding]

    def embed_documents(self, texts: List[str], batch_size: int = 64) -> List[List[float]]:
        """Generates embeddings for a batch of entity description texts."""
        if not texts:
            return []
        cleaned_texts = [t.strip() if t and t.strip() else "Unknown" for t in texts]
        embeddings = self.model.encode(
            cleaned_texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return [[float(x) for x in emb] for emb in embeddings]


# Singleton instance
embedding_service = EmbeddingService()
