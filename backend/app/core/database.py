import logging
from typing import AsyncGenerator, Optional
from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession
from neo4j.exceptions import DriverError, Neo4jError

from app.core.config import settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages the Neo4j Async Driver connection pool and session lifecycle."""

    def __init__(self) -> None:
        self.driver: Optional[AsyncDriver] = None

    async def connect(self) -> None:
        """Initialize the Neo4j asynchronous driver connection pool."""
        if not settings.NEO4J_URI or not settings.NEO4J_PASSWORD:
            logger.warning(
                "Neo4j URI or Password not provided in configuration. Skipping connection."
            )
            return

        try:
            logger.info("Initializing Neo4j Async Driver connection pool...")
            self.driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
            )
            logger.info("Neo4j driver connection pool successfully initialized.")
        except Exception as e:
            logger.error(f"Failed to create Neo4j driver: {e}")
            self.driver = None

    async def close(self) -> None:
        """Gracefully terminate the Neo4j driver connection pool."""
        if self.driver:
            logger.info("Closing Neo4j Async Driver connection pool...")
            await self.driver.close()
            self.driver = None
            logger.info("Neo4j driver closed.")

    async def verify_connectivity(self) -> bool:
        """Check if Neo4j connection is active and healthy."""
        if not self.driver:
            return False
        try:
            await self.driver.verify_connectivity()
            return True
        except (DriverError, Neo4jError, Exception) as e:
            logger.error(f"Neo4j connectivity check failed: {e}")
            return False

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """FastAPI dependency to yield an async Neo4j session."""
        if not self.driver:
            raise RuntimeError(
                "Neo4j driver is uninitialized or connection failed. Check credentials."
            )
        async with self.driver.session() as session:
            yield session


# Singleton database instance
db = DatabaseManager()
