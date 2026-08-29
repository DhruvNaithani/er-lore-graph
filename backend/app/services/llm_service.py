import logging
from typing import List, Optional

from groq import AsyncGroq, NotFoundError, APIError
from app.core.config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Elden Ring Lore Archaeologist, an expert historian of the Lands Between. 
Answer the user's question using ONLY the retrieved Neo4j graph context and item descriptions provided below. 
If the context does not contain enough information to answer the question, state gracefully that the lore remains obscured. 
Do not answer questions outside the Elden Ring universe. 
Always cite the specific item names or sources used in your explanation."""

# Supported active production models for your API key
PREFERRED_TEXT_MODELS: List[str] = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "qwen/qwen3.6-27b",
    "groq/compound",
    "allam-2-7b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]


class LLMService:
    """Service for interacting with Groq Cloud LLM API for GraphRAG narrative generation."""

    def __init__(self) -> None:
        self.client: Optional[AsyncGroq] = None
        self._cached_working_model: Optional[str] = None

    def get_client(self) -> AsyncGroq:
        """Lazily initialize the AsyncGroq client."""
        if not self.client:
            api_key = settings.GROQ_API_KEY.strip()
            if not api_key:
                raise ValueError(
                    "GROQ_API_KEY is not configured in backend/.env. Please provide a Groq API key."
                )
            self.client = AsyncGroq(api_key=api_key)
        return self.client

    async def get_available_text_models(self) -> List[str]:
        """Dynamically fetch all active text generation models available for this API key."""
        try:
            client = self.get_client()
            models_res = await client.models.list()
            all_ids = [m.id for m in models_res.data]
            
            # Filter out non-chat / audio / guard models
            text_models = [
                m_id for m_id in all_ids 
                if not m_id.startswith("whisper") 
                and not "guard" in m_id.lower()
            ]
            logger.info(f"Available Groq text models: {text_models}")
            return text_models
        except Exception as e:
            logger.warning(f"Could not dynamically list Groq models: {e}")
            return []

    async def generate_lore_answer(self, question: str, graph_context: str) -> str:
        """
        Generates a grounded lore narrative from the user question and Neo4j graph context.
        Uses intelligent model resolution with automatic fallback.
        """
        if not settings.GROQ_API_KEY or not settings.GROQ_API_KEY.strip():
            return (
                "⚔️ **Groq API Key Not Configured:**\n\n"
                "The GraphRAG context was successfully retrieved from Neo4j (see citations below), "
                "but no `GROQ_API_KEY` was detected in `backend/.env`.\n\n"
                "To enable narrative synthesis, add your Groq API key to `backend/.env`:\n"
                "```env\nGROQ_API_KEY=gsk_your_groq_api_key\nGROQ_MODEL=openai/gpt-oss-120b\n```"
            )

        client = self.get_client()

        user_content = (
            f"User Question: {question}\n\n"
            f"{graph_context}\n\n"
            f"Please synthesize a cohesive lore narrative answering the question based strictly on the in-game facts and citations provided."
        )

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        # Build candidate models
        configured_model = settings.GROQ_MODEL.strip()
        candidates: List[str] = []

        if self._cached_working_model:
            candidates.append(self._cached_working_model)
        if configured_model and configured_model not in candidates:
            candidates.append(configured_model)
        for m in PREFERRED_TEXT_MODELS:
            if m not in candidates:
                candidates.append(m)

        last_error = None

        for model_id in candidates:
            try:
                logger.info(f"Attempting Groq completion with model: '{model_id}'")
                response = await client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=1024,
                )
                answer = response.choices[0].message.content
                self._cached_working_model = model_id
                return answer or "The lore remains obscured within the fog of the Lands Between."

            except (NotFoundError, APIError) as e:
                error_msg = str(e).lower()
                if isinstance(e, NotFoundError) or "model_not_found" in error_msg or "decommissioned" in error_msg:
                    logger.warning(f"Model '{model_id}' is unavailable on Groq. Trying fallback...")
                    last_error = e
                    continue
                else:
                    logger.error(f"Groq API error with model '{model_id}': {e}")
                    raise RuntimeError(f"Groq API error: {str(e)}")

            except Exception as e:
                logger.error(f"Unexpected error with model '{model_id}': {e}")
                last_error = e
                break

        # If static candidates fail, try dynamic models from API
        discovered_models = await self.get_available_text_models()
        for model_id in discovered_models:
            if model_id in candidates:
                continue
            try:
                logger.info(f"Trying discovered Groq model: '{model_id}'")
                response = await client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=1024,
                )
                answer = response.choices[0].message.content
                self._cached_working_model = model_id
                return answer or "The lore remains obscured within the fog of the Lands Between."
            except Exception as e:
                logger.warning(f"Failed with discovered model '{model_id}': {e}")
                last_error = e

        raise RuntimeError(
            f"Failed to generate completion from Groq API. Please verify your GROQ_API_KEY. "
            f"Last error: {str(last_error)}. Available models found: {discovered_models}"
        )


llm_service = LLMService()
