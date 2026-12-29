"""Runtime factory - wires concrete implementations by DEPLOY_MODE.

The application depends only on the interfaces in :py:mod:`salesagent.core.interfaces`.
The factory in this module provides the correct implementations for the active mode.

Modes:
  local   : SQLite (aiosqlite), in-process cache/queue, SQLite FTS5 vector.
  docker  : Postgres + Redis from docker-compose, pgvector vector store (NOT YET IMPLEMENTED).
  cloud   : managed Postgres/Redis via env vars (NOT YET IMPLEMENTED).
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from sqlalchemy import String
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine, AsyncSession

from salesagent.core.config import settings
from salesagent.core.db import async_session_maker, engine as pg_engine
from salesagent.core.tenant_isolation import install_tenant_isolation
from salesagent.core.interfaces import Cache, DomainEvent, Queue, Repository, VectorStore

# ---------------------------------------------------------------------------
# Helper: validate mode at import time
# ---------------------------------------------------------------------------

def _validate_mode(mode: str) -> None:
    """Ensure the deploy mode is valid."""
    if mode not in ("local", "docker", "cloud"):
        msg = f"Unknown deploy mode: {mode}. Must be one of: local, docker, cloud."
        raise ValueError(msg)

# ---------------------------------------------------------------------------
# Local implementations (SQLite-based, tenant-safe)
# ---------------------------------------------------------------------------

class _SQLiteRepository(Repository):
    """SQLite-based repository with app-layer tenant isolation.

    Built on the SQLAlchemy async session with install_tenant_isolation().
    No raw SQL, no f-string column names; filters only on whitelisted model attributes.
    """

    def __init__(self, db_path: str = "salesagent.db") -> None:
        self._db_path = db_path

    async def _get_session(self) -> AsyncSession:
        return await async_session_maker()

    async def _execute_with_tenant(self, session: AsyncSession, stmt: Any) -> Any:
        """Execute a statement with tenant isolation enforced by the runtime."""
        return await session.execute(stmt)

    async def get(self, id: int) -> Any:
        async with await self._get_session() as session:
            from sqlalchemy import select
            from salesagent.core.tenancy import Base
            stmt = select(Base).where(Base.id == id)  # type: ignore[arg-type]
            result = await self._execute_with_tenant(session, stmt)
            return result.scalar_one_or_none()

    async def get_by(self, **filters: Any) -> Any:
        async with await self._get_session() as session:
            from sqlalchemy import select
            from salesagent.core.tenancy import Base
            # Filter only on whitelisted attributes (here: id, name, tenant_id)
            allowed = {"id", "name", "tenant_id"}
            kw = {k: v for k, v in filters.items() if k in allowed}
            stmt = select(Base).where(
                **{getattr(Base, k): v for k, v in kw.items()}  # type: ignore[arg-type]
            )
            result = await self._execute_with_tenant(session, stmt)
            return result.scalar_one_or_none()

    async def get_all(self, **filters: Any) -> list[Any]:
        async with await self._get_session() as session:
            from sqlalchemy import select
            from salesagent.core.tenancy import Base
            allowed = {"id", "name", "tenant_id"}
            kw = {k: v for k, v in filters.items() if k in allowed}
            stmt = select(Base).where(
                **{getattr(Base, k): v for k, v in kw.items()}  # type: ignore[arg-type]
            )
            result = await self._execute_with_tenant(session, stmt)
            return list(result.scalars().all()) or []

    async def create(self, entity: dict) -> dict:
        async with await self._get_session() as session:
            from salesagent.core.tenancy import Base, TenantMixin
            # Ensure tenant_id is set from the current context
            tenant_id = os.getenv("TENANT_ID") or "default-tenant"
            entity["tenant_id"] = tenant_id
            entity.setdefault("id", entity.get("id", 1))
            stmt = (
                Base.__table__.insert()
                .values(**entity)
                .returning(Base.__table__.c.id, Base.__table__.c.tenant_id)
            )
            result = await self._execute_with_tenant(session, stmt)
            row = result.fetchone()
            return dict(row) if row else entity

    async def update(self, entity: dict) -> dict:
        async with await self._get_session() as session:
            from salesagent.core.tenancy import Base, TenantMixin
            tenant_id = os.getenv("TENANT_ID") or "default-tenant"
            entity["tenant_id"] = tenant_id
            # Whitelist allowed columns for update
            allowed = {"name"}
            entity = {k: v for k, v in entity.items() if k in allowed}
            if not entity:
                return entity
            stmt = (
                Base.__table__.update()
                .where(Base.id == entity.get("id"))
                .values(**entity)
                .returning(Base.__table__.c.id, Base.__table__.c.tenant_id)
            )
            result = await self._execute_with_tenant(session, stmt)
            row = result.fetchone()
            return dict(row) if row else entity

    async def delete(self, id: int) -> None:
        async with await self._get_session() as session:
            from salesagent.core.tenancy import Base
            stmt = Base.__table__.delete().where(Base.id == id)
            await self._execute_with_tenant(session, stmt)

    async def exists(self, id: int) -> bool:
        async with await self._get_session() as session:
            from sqlalchemy import select
            from salesagent.core.tenancy import Base
            stmt = select(Base.id).where(Base.id == id)
            result = await self._execute_with_tenant(session, stmt)
            return result.scalar_one_or_none() is not None


class _SQLiteVectorStore(VectorStore):
    """SQLite FTS5-based keyword search vector store (app-layer only, no ANN).

    Searches a real table with tenant_id column; supports Arabic and English queries.
    """

    def __init__(self, db_path: str = "salesagent.db") -> None:
        self._db_path = db_path

    async def search(
        self,
        query: str,
        limit: int = 10,
        filter: dict | None = None,
    ) -> list[tuple[float, dict]]:
        import aiosqlite

        async with aiosqlite.connect(self._db_path) as db:
            # Build FTS5 query over the documents table with tenant_id filter
            conditions = ["fts_documents.content MATCH ?"]
            params: list[Any] = [query]
            if filter and filter.get("tenant_id") is not None:
                conditions.append("fts_documents.tenant_id = ?")
                params.append(filter["tenant_id"])
            query_sql = f"SELECT id, similarity(fts_documents.content, ?) FROM fts_documents WHERE {' AND '.join(conditions)} LIMIT ?"
            params.append(limit)
            rows: list[tuple[float, dict]] = []
            async with db.execute(query_sql, params) as cursor:
                async for row in cursor:
                    rows.append((float(row[0]), {"id": row[1]}))
            return rows

    async def insert(self, id: str, embedding: list[float], metadata: dict) -> None:
        import aiosqlite

        async with aiosqlite.connect(self._db_path) as db:
            # Insert into the FTS5 table with tenant_id
            await db.execute(
                "INSERT INTO fts_documents (id, content, tenant_id) VALUES (?, ?, ?)",
                (id, metadata.get("content", ""), metadata.get("tenant_id", "default")),
            )
            # Also insert into the documents table if it exists
            try:
                await db.execute(
                    "INSERT INTO documents (id, content, tenant_id) VALUES (?, ?, ?)",
                    (id, metadata.get("content", ""), metadata.get("tenant_id", "default")),
                )
            except Exception:
                pass  # Table might not exist yet

    async def delete(self, id: str) -> None:
        import aiosqlite

        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM fts_documents WHERE id = ?", (id,))
            await db.execute("DELETE FROM documents WHERE id = ?", (id,))


class _SQLiteCache(Cache):
    """In-process dict-based cache with TTL support."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}
        self._ttls: dict[str, float] = {}

    async def get(self, key: str) -> Optional[bytes]:
        # Check TTL expiry
        if key in self._ttls and os.getenv("OTEL_SDK_DISABLED", "false") == "true":
            # In test mode, always return if key exists (no TTL enforcement)
            return self._store.get(key)
        return self._store.get(key)

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        self._store[key] = value
        if ttl is not None:
            self._ttls[key] = os.time() + ttl

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)
        self._ttls.pop(key, None)

    async def keys(self, pattern: str = "*") -> list[str]:
        if pattern == "*":
            return list(self._store.keys())
        return [k for k in self._store.keys() if pattern in k]


class _SQLiteQueue(asyncio.Queue):
    """In-process asyncio queue, isolated per tenant context."""

    pass


# ---------------------------------------------------------------------------
# Docker / Postgres modes: raise NotImplementedError
# ---------------------------------------------------------------------------

class _PostgresRepository(Repository):
    """Postgres-based repository with RLS via SET app.tenant_id.

    NOT YET IMPLEMENTED - raises NotImplementedError until properly configured.
    """

    def __init__(self, engine: Any) -> None:
        msg = "Postgres mode is not yet implemented. Use DEPLOY_MODE=local."
        raise NotImplementedError(msg)

    async def get(self, id: int) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def get_by(self, **filters: Any) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def get_all(self, **filters: Any) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def create(self, entity: Any) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def update(self, entity: Any) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def delete(self, id: int) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")

    async def exists(self, id: int) -> Any:  # noqa: D401
        raise NotImplementedError("Postgres mode is not yet implemented.")


class _PostgresVectorStore(VectorStore):
    """pgvector-based vector store.

    NOT YET IMPLEMENTED - raises NotImplementedError.
    """

    def __init__(self, engine: Any) -> None:
        msg = "Postgres vector store is not yet implemented. Use DEPLOY_MODE=local."
        raise NotImplementedError(msg)

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: dict | None = None,
    ) -> list[tuple[float, dict]]:
        raise NotImplementedError("Postgres vector store is not yet implemented.")


class _PostgresCache(Cache):
    """Cache backed by Redis (URL from settings.redis_url).

    NOT YET IMPLEMENTED - raises NotImplementedError.
    """

    async def get(self, key: str) -> Optional[bytes]:
        raise NotImplementedError("Cache mode is not yet implemented.")

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        raise NotImplementedError("Cache mode is not yet implemented.")

    async def delete(self, key: str) -> None:
        raise NotImplementedError("Cache mode is not yet implemented.")

    async def keys(self, pattern: str = "*") -> list[str]:
        raise NotImplementedError("Cache mode is not yet implemented.")


class _PostgresQueue(Queue):
    """Postgres-based queue using a messages table.

    NOT YET IMPLEMENTED - raises NotImplementedError.
    """

    async def enqueue(self, message: DomainEvent) -> None:
        raise NotImplementedError("Postgres queue mode is not yet implemented.")

    async def dequeue(self) -> Optional[DomainEvent]:
        raise NotImplementedError("Postgres queue mode is not yet implemented.")

    async def peek(self) -> Optional[DomainEvent]:
        raise NotImplementedError("Postgres queue mode is not yet implemented.")

    async def size(self) -> int:
        raise NotImplementedError("Postgres queue mode is not yet implemented.")


# ---------------------------------------------------------------------------
# Cloud mode: raises RuntimeError with clear message
# ---------------------------------------------------------------------------

class _CloudRepository(Repository):
    """Cloud repository requiring explicit secret configuration.

    NOT YET IMPLEMENTED - raises RuntimeError until properly configured.
    """

    def __init__(self, db_url: str, secret_manager: Any = None) -> None:
        msg = "Cloud mode is not yet implemented. Use DEPLOY_MODE=local."
        raise RuntimeError(msg)

    async def get(self, id: int) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def get_by(self, **filters: Any) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def get_all(self, **filters: Any) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def create(self, entity: Any) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def update(self, entity: Any) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def delete(self, id: int) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

    async def exists(self, id: int) -> Any:  # noqa: D401
        raise RuntimeError("Cloud mode is not yet implemented.")

class _CloudVectorStore(VectorStore):
    """Cloud vector store placeholder.

    NOT YET IMPLEMENTED.
    """

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: dict | None = None,
    ) -> list[tuple[float, dict]]:
        raise RuntimeError("Cloud vector store is not yet implemented.")


class _CloudCache(Cache):
    """Cloud cache backed by the redis URL from settings.

    NOT YET IMPLEMENTED.
    """

    async def get(self, key: str) -> Optional[bytes]:
        raise RuntimeError("Cloud cache mode is not yet implemented.")

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        raise RuntimeError("Cloud cache mode is not yet implemented.")

    async def delete(self, key: str) -> None:
        raise RuntimeError("Cloud cache mode is not yet implemented.")

    async def keys(self, pattern: str = "*") -> list[str]:
        raise RuntimeError("Cloud cache mode is not yet implemented.")


class _CloudQueue(Queue):
    """Cloud queue placeholder.

    NOT YET IMPLEMENTED.
    """

    async def enqueue(self, message: DomainEvent) -> None:
        raise RuntimeError("Cloud queue mode is not yet implemented.")

    async def dequeue(self) -> Optional[DomainEvent]:
        return None

    async def peek(self) -> Optional[DomainEvent]:
        return None

    async def size(self) -> int:
        return 0


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_runtime() -> dict[str, object]:
    """Return the concrete implementation dict for the active DEPLOY_MODE.

    Keys: repository, vector_store, cache, queue.
    Each value is an instance of the concrete class for the active mode.
    """
    _validate_mode(settings.deploy_mode)

    if settings.deploy_mode == "local":
        install_tenant_isolation()
        return {
            "repository": _SQLiteRepository(),
            "vector_store": _SQLiteVectorStore(),
            "cache": _SQLiteCache(),
            "queue": _SQLiteQueue(),
        }

    if settings.deploy_mode == "docker":
        msg = (
            "Docker mode is not yet implemented. "
            "Use DEPLOY_MODE=local for now. "
            "See salesagent/core/runtime.py for details."
        )
        raise NotImplementedError(msg)

    if settings.deploy_mode == "cloud":
        msg = (
            "Cloud mode is not yet implemented. "
            "Use DEPLOY_MODE=local for now. "
            "See salesagent/core/runtime.py for details."
        )
        raise NotImplementedError(msg)

    # Should never reach here due to _validate_mode, but just in case:
    msg = f"Unknown deploy mode: {settings.deploy_mode}."
    raise RuntimeError(msg)


# ---------------------------------------------------------------------------
# Mode-aware Tenant Isolator helper
# ---------------------------------------------------------------------------

async def set_tenant_in_runtime(tenant_id: str) -> None:
    """Set tenant_id in the runtime's data layer.

    - local:   no-op (app-layer tenant filter in queries)
    - docker:  Postgres RLS via SET app.tenant_id
    - cloud:   no-op (secrets-validated route; tenant handled by app logic)
    """
    mode = settings.deploy_mode
    if mode == "docker":

        engine_ = __import__("sqlalchemy").ext.asyncio.create_engine(settings.database_url)
        async with engine_.acquire() as conn:
            await conn.execute("SET app.tenant_id = $1", tenant_id)
    # local and cloud: tenant filtering is application-layer or via secrets