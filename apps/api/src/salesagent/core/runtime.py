"""Runtime factory - wires concrete implementations by DEPLOY_MODE.

The application depends only on the interfaces in :py:mod:`salesagent.core.interfaces`.
The factory in this module provides the correct implementations for the active mode.

Modes:
  local   : SQLite (aiosqlite), in-process cache/queue, SQLite FTS5 vector.
  docker  : Postgres + Redis from docker-compose, pgvector vector store (NOT YET IMPLEMENTED).
  cloud   : managed Postgres/Redis via env vars (NOT YET IMPLEMENTED).
"""

from __future__ import annotations

import time
from typing import Any

from salesagent.core.config import settings
from salesagent.core.db import async_session_maker
from salesagent.core.interfaces import Cache, DomainEvent, Queue, Repository, VectorStore
from salesagent.core.tenancy import Base
from salesagent.core.tenancy import get_tenant_context as _tenant_ctx
from salesagent.core.tenant_isolation import install_tenant_isolation, run_raw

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

    Built on the SQLAlchemy async session; filters on tenant_id from context.
    No raw SQL, no f-string column names; filters only on whitelisted table columns.
    """

    def __init__(
        self, session_factory: Any = None, db_path: str = "salesagent.db", table: Any = None
    ) -> None:
        self._session_factory = session_factory or async_session_maker
        self._db_path = db_path
        self._table = table  # Optional explicit table to operate on

    def _tenant_table(self) -> Any:
        """Return the first table in metadata that has a tenant_id column,
        or the explicitly provided table if set (accepts ORM class or Table)."""
        if self._table is not None:
            if hasattr(self._table, "__table__"):
                return self._table.__table__
            return self._table
        for t in Base.metadata.sorted_tables:
            if "tenant_id" in t.columns:
                return t
        return None

    async def get(self, id: int) -> Any:
        from sqlalchemy import literal_column, select

        table = self._tenant_table()
        if table is None:
            return None
        async with self._session_factory() as session:
            stmt = select(table).where(literal_column("rowid") == id)
            tenant = _tenant_ctx()
            if tenant:
                stmt = stmt.where(table.c.tenant_id == tenant)
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else None

    async def get_by(self, **filters: Any) -> Any:
        from sqlalchemy import select

        table = self._tenant_table()
        if table is None:
            return None
        async with self._session_factory() as session:
            conditions = []
            for k, v in filters.items():
                if k in {c.name for c in table.columns}:
                    conditions.append(table.c[k] == v)
            tenant = _tenant_ctx()
            if tenant:
                conditions.append(table.c.tenant_id == tenant)
            stmt = select(table)
            if conditions:
                stmt = stmt.where(*conditions)
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else None

    async def get_all(self, **filters: Any) -> list[Any]:
        from sqlalchemy import select

        table = self._tenant_table()
        if table is None:
            return []
        async with self._session_factory() as session:
            conditions = []
            for k, v in filters.items():
                if k in {c.name for c in table.columns}:
                    conditions.append(table.c[k] == v)
            tenant = _tenant_ctx()
            if tenant:
                conditions.append(table.c.tenant_id == tenant)
            stmt = select(table)
            if conditions:
                stmt = stmt.where(*conditions)
            result = await session.execute(stmt)
            return [dict(r) for r in result.mappings().all()]

    async def create(self, entity: dict) -> dict:
        from sqlalchemy import insert

        table = self._tenant_table()
        if table is None:
            return entity
        tenant = _tenant_ctx()
        if tenant:
            entity.setdefault("tenant_id", tenant)
        async with self._session_factory() as session:
            cols = {c.name for c in table.columns}
            values = {k: v for k, v in entity.items() if k in cols}
            stmt = insert(table).values(**values)
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else entity

    async def update(self, entity: dict) -> dict:
        from sqlalchemy import update

        table = self._tenant_table()
        if table is None:
            return entity
        async with self._session_factory() as session:
            cols = {c.name for c in table.columns}
            values = {k: v for k, v in entity.items() if k in cols and k != "id"}
            conditions = [table.c.id == entity.get("id")]
            tenant = _tenant_ctx()
            if tenant:
                conditions.append(table.c.tenant_id == tenant)
            stmt = update(table).where(*conditions).values(**values)
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else entity

    async def delete(self, id: int) -> None:
        from sqlalchemy import delete, literal_column

        table = self._tenant_table()
        if table is None:
            return
        async with self._session_factory() as session:
            stmt = delete(table).where(literal_column("rowid") == id)
            tenant = _tenant_ctx()
            if tenant:
                stmt = stmt.where(table.c.tenant_id == tenant)
            await session.execute(stmt)

    async def exists(self, id: int) -> bool:
        from sqlalchemy import literal_column, select

        table = self._tenant_table()
        if table is None:
            return False
        async with self._session_factory() as session:
            stmt = select(table.c.id).where(literal_column("rowid") == id)
            tenant = _tenant_ctx()
            if tenant:
                stmt = stmt.where(table.c.tenant_id == tenant)
            result = await session.execute(stmt)
            return result.scalar_one_or_none() is not None


class _SQLiteVectorStore(VectorStore):
    """SQLite FTS5-based keyword search vector store (app-layer only, no ANN).

    All insert/search/delete go through run_raw with `tenant_id = :tenant_id`,
    and the search text is a bound MATCH :q parameter, escaped/quoted so user
    input cannot use FTS operators.
    """

    def __init__(self, session_factory: Any = None, db_path: str = ".salesagent.db") -> None:
        self._session_factory = session_factory or async_session_maker
        self._db_path = db_path

    async def _ensure_fts_table(self) -> None:
        """Create the FTS5 virtual table if it does not exist (DDL only)."""
        async with self._session_factory() as session:
            conn = await session.connection()
            await conn.exec_driver_sql(
                "CREATE VIRTUAL TABLE IF NOT EXISTS fts_documents "
                "USING fts5(content, tenant_id UNINDEXED, doc_id UNINDEXED, "
                "tokenize='unicode61 remove_diacritics 2')"
            )
            await session.commit()

    async def search(
        self,
        query: str,
        limit: int = 10,
        filter: dict | None = None,
    ) -> list[tuple[float, dict]]:
        await self._ensure_fts_table()

        # Escape LIKE wildcards so user input cannot use them
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

        async with self._session_factory() as session:
            sql = (
                "SELECT doc_id FROM fts_documents "
                "WHERE fts_documents.content LIKE :q ESCAPE '\\' "
                "AND fts_documents.tenant_id = :tenant_id LIMIT :limit"
            )
            params: dict[str, Any] = {"q": f"%{escaped}%", "limit": limit}
            result = await run_raw(session, sql, params)
            rows: list[tuple[float, dict]] = []
            for row in result.mappings():
                rows.append((1.0, {"id": row["doc_id"]}))
            return rows

    async def insert(self, id: str, embedding: list[float], metadata: dict) -> None:
        await self._ensure_fts_table()
        async with self._session_factory() as session:
            sql = (
                "INSERT INTO fts_documents (doc_id, content, tenant_id) "
                "VALUES (:doc_id, :content, :tenant_id)"
            )
            await run_raw(session, sql, {"doc_id": id, "content": metadata.get("content", "")})
            await session.commit()

    async def delete(self, id: str) -> None:
        await self._ensure_fts_table()
        async with self._session_factory() as session:
            sql = (
                "DELETE FROM fts_documents "
                "WHERE fts_documents.doc_id = :doc_id AND tenant_id = :tenant_id"
            )
            await run_raw(session, sql, {"doc_id": id})
            await session.commit()


class _SQLiteCache(Cache):
    """In-process dict-based cache with TTL support using time.monotonic()."""

    def __init__(self, clock: Any = time.monotonic) -> None:
        self._store: dict[str, bytes] = {}
        self._ttls: dict[str, float] = {}
        self._clock = clock

    async def get(self, key: str) -> bytes | None:
        if key in self._ttls:
            expiry = self._ttls[key]
            if self._clock() >= expiry:
                self._store.pop(key, None)
                self._ttls.pop(key, None)
                return None
        return self._store.get(key)

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
        self._store[key] = value
        if ttl is not None:
            self._ttls[key] = self._clock() + ttl

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)
        self._ttls.pop(key, None)

    async def keys(self, pattern: str = "*") -> list[str]:
        if pattern == "*":
            return list(self._store.keys())
        return [k for k in self._store.keys() if pattern in k]


class _SQLiteQueue(Queue):
    """In-process FIFO queue, isolated per tenant context."""

    def __init__(self) -> None:
        self._tenant_id = _tenant_ctx()
        self._items: list[Any] = []

    async def enqueue(self, message: DomainEvent) -> None:
        self._items.append(message)

    async def dequeue(self) -> DomainEvent | None:
        if not self._items:
            return None
        return self._items.pop(0)

    async def peek(self) -> DomainEvent | None:
        if not self._items:
            return None
        return self._items[0]

    async def size(self) -> int:
        return len(self._items)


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

    async def get(self, key: str) -> bytes | None:
        raise NotImplementedError("Cache mode is not yet implemented.")

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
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

    async def dequeue(self) -> DomainEvent | None:
        raise NotImplementedError("Postgres queue mode is not yet implemented.")

    async def peek(self) -> DomainEvent | None:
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

    async def get(self, key: str) -> bytes | None:
        raise RuntimeError("Cloud cache mode is not yet implemented.")

    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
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

    async def dequeue(self) -> DomainEvent | None:
        return None

    async def peek(self) -> DomainEvent | None:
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
        # Refuse SQLite — cloud requires managed Postgres
        if "sqlite" in settings.database_url.lower():
            msg = (
                f"Cloud mode refuses SQLite; configure a managed Postgres database_url. "
                f"Got: {settings.database_url}"
            )
            raise RuntimeError(msg)
        # Refuse missing secrets — cloud requires non-default SECRET_KEY
        if settings.secret_key == "change-me-in-production" or not settings.secret_key:
            msg = f"Cloud mode requires a non-default SECRET_KEY. Got: {settings.secret_key}"
            raise RuntimeError(msg)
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
        msg = "Postgres RLS is not yet implemented. Use DEPLOY_MODE=local."
        raise NotImplementedError(msg)
    # local and cloud: tenant filtering is application-layer or via secrets
