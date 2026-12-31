"""Repository, VectorStore, Cache, and Queue interfaces.

All application code depends only on these interfaces.
Concrete implementations are provided by the runtime factory
according to the DEPLOY_MODE setting.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

# Type variables for generic interfaces
T = TypeVar("T")
PK = TypeVar("PK")  # Primary key type
ID = TypeVar("ID")  # Identity type


class DomainEvent(BaseModel):
    """Base domain event for event sourcing/queue."""

    id: str
    occurred_at: str
    type: str
    data: dict


# ---------------------------------------------------------------------------
# Repository interface
# ---------------------------------------------------------------------------


class Repository[T, PK](ABC):
    """Abstract repository for CRUD operations on domain entities.

    All concrete repositories must implement tenant isolation via the
    `tenant_id` filter or Postgres row-level security.
    """

    @abstractmethod
    async def get(self, id: PK) -> T | None:
        """Get one entity by id."""

    @abstractmethod
    async def get_by(self, **filters) -> T | None:
        """Get one entity by arbitrary filters."""

    @abstractmethod
    async def get_all(self, **filters) -> list[T]:
        """Get all entities matching filters."""

    @abstractmethod
    async def create(self, entity: T) -> T:
        """Create a new entity."""

    @abstractmethod
    async def update(self, entity: T) -> T:
        """Update an existing entity."""

    @abstractmethod
    async def delete(self, id: PK) -> None:
        """Delete an entity by id."""

    @abstractmethod
    async def exists(self, id: PK) -> bool:
        """Check if an entity exists."""


# ---------------------------------------------------------------------------
# VectorStore interface
# ---------------------------------------------------------------------------


class VectorStore(ABC):
    """Abstract vector store for similarity search.

    Implementations should support:
    - Embedding-based similarity search
    - Filtering by metadata (including tenant_id)
    - Hybrid search (keyword + vector)
    """

    @abstractmethod
    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: dict | None = None,
    ) -> list[tuple[float, dict]]:
        """Search for similar vectors.

        Returns list of (similarity_score, metadata_dict) tuples.
        """

    @abstractmethod
    async def insert(self, id: str, embedding: list[float], metadata: dict) -> None:
        """Insert a vector embedding."""

    @abstractmethod
    async def delete(self, id: str) -> None:
        """Delete a vector embedding."""


# ---------------------------------------------------------------------------
# Cache interface
# ---------------------------------------------------------------------------


class Cache(ABC):
    """Abstract cache interface for fast lookups."""

    @abstractmethod
    async def get(self, key: str) -> bytes | None:
        """Get a value from cache."""

    @abstractmethod
    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        """Set a value in cache with optional TTL."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a value from cache."""

    @abstractmethod
    async def keys(self, pattern: str = "*") -> list[str]:
        """Get keys matching pattern."""


# ---------------------------------------------------------------------------
# Queue interface
# ---------------------------------------------------------------------------


class Queue(ABC):
    """Abstract message queue interface for async events."""

    @abstractmethod
    async def enqueue(self, message: DomainEvent) -> None:
        """Enqueue a message."""

    @abstractmethod
    async def dequeue(self) -> DomainEvent | None:
        """Dequeue a message."""

    @abstractmethod
    async def peek(self) -> DomainEvent | None:
        """Peek at the next message without removing it."""

    @abstractmethod
    async def size(self) -> int:
        """Get the number of messages in the queue."""
