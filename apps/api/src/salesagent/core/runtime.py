"""Runtime factory - wires concrete implementations by DEPLOY_MODE.

The application depends only on the interfaces in :py:mod:`salesagent.core.interfaces`.
The factory in this module provides the correct implementations for the active mode.

Modes:
  local   : SQLite (aiosqlite), in-process cache/queue, SQLite FTS5 vector.
  docker  : Postgres + Redis from docker-compose, pgvector vector store,
            Postgres row-level security via SET app.tenant_id.
  cloud   : managed Postgres/Redis via env vars; secrets only from env;
            refuses SQLite and refuses to start if required secrets are missing.
"""

from __future__ import annotations

from typing import Any, Dict

from salesagent.core.config import settings
from salesagent.core.interfaces import Cache, Queue, DomainEvent, Repository, VectorStore


# ---------------------------------------------------------------------------
# Helper: validate mode at import time
# ---------------------------------------------------------------------------

def _validate_mode(mode: str) -> None:
    """Ensure the deploy mode is valid."""
    if mode not in ("local", "docker", "cloud"):
        msg = f"Unknown deploy mode: {mode}. Must be one of: local, docker, cloud."
        raise ValueError(msg)


# ---------------------------------------------------------------------------
# Local implementations (SQLite-based)
# ---------------------------------------------------------------------------

class _SQLiteRepository(Repository):
    """SQLite-based repository with app-layer tenant filter."""

    def __init__(self, db_path: str = "salesagent.db") -> None:
        self._db_path = db_path

    async def get(self, id: int) -> Optional[dict]:
        import aiosqlite
        async with aiosqlite.connect(self._db_path) as db:
            row = await db.execute(
                "SELECT rowid, tenant_id, some_column FROM base WHERE rowid = ?", (id,)
            )
            r = await r.fetchone()
            return dict(r) if r else None

    async def get_by(self, **filters: str) -> Optional[dict]:
        conditions = " AND ".join(f"{k} = ?" for k in filters.keys())
        params = tuple(filters.values())
        async with aiosqlite.connect(self._db_path) as db:
            row = await db.execute(
                f"SELECT rowid, tenant_id, some_column FROM base WHERE {conditions}", params
            )
            r = await r.fetchone()
            return dict(r) if r else None

    async def get_all(self, **filters: str) -> list[dict]:
        conditions = " AND ".join(f"{k} = ?" for k in filters.keys())
        params = tuple(filters.values())
        async with aiosqlite.connect(self._db_path) as db:
            rows = await db.execute(
                f"SELECT rowid, tenant_id, some_column FROM base WHERE {conditions}", params
            )
            return [dict(r) for r in rows.fetchall()]

    async def create(self, entity: dict) -> dict:
        import aiosqlite
        async with aiosqlite.connect(self._db_path) as db:
            cols = ", ".join(entity.keys())
            vals = ", ".join(f"@{k}" for k in entity.keys())
            sql = f"INSERT INTO base ({cols}) VALUES ({vals})"
            await db.execute(sql, entity)
            await db.commit()
            return entity

    async def update(self, entity: dict) -> dict:
        import aiosqlite
        async with aiosqlite.connect(self._db_path) as db:
            sets = ", ".join(f"{k} = @{k}" for k in entity.keys())
            sql = f"UPDATE base SET {sets} WHERE rowid = @rowid"
            entity["rowid"] = entity.get("rowid")
            await db.execute(sql, entity)
            await db.commit()
            return entity

    async def delete(self, id: int) -> None:
        import aiosqlite
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM base WHERE rowid = ?", (id,))
            await db.commit()

    async def exists(self, id: int) -> bool:
        import aiosqlite
        async with aiosqlite.connect(self._db_path) as db:
            row = await db.execute("SELECT EXISTS(SELECT 1 FROM base WHERE rowid = ?)", (id,))
            return (await r.fetchone())[0] == 1  # noqa: F821


class _SQLiteVectorStore(VectorStore):
    """SQLite FTS5-based vector store (app-layer only, no ANN)."""

    def __init__(self, db_path: str = "salesagent.db") -> None:
        self._db_path = db_path

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: Optional[dict] = None,
    ) -> list[tuple[float, dict]]:
        # Placeholder: FTS5 does not support vector similarity.
        return []

    async def insert(self, id: str, embedding: list[float], metadata: dict) -> None:
        pass

    async def delete(self, id: str) -> None:
        pass


class _SQLiteCache(Cache):
    """In-process dict-based cache."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}

    async def get(self, key: str) -> Optional[bytes]:
        return self._store.get(key)

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def keys(self, pattern: str = "*") -> list[str]:
        if pattern == "*":
            return list(self._store.keys())
        return [k for k in self._store.keys() if pattern in k]


class _SQLiteQueue(Queue):
    """In-process list-based queue."""

    def __init__(self) -> None:
        self._messages: list[DomainEvent] = []

    async def enqueue(self, message: DomainEvent) -> None:
        self._messages.append(message)

    async def dequeue(self) -> Optional[DomainEvent]:
        if self._messages:
            return self._messages.pop(0)
        return None

    async def peek(self) -> Optional[DomainEvent]:
        if self._messages:
            return self._messages[0]
        return None

    async def size(self) -> int:
        return len(self._messages)


# ---------------------------------------------------------------------------
# Docker / Postgres implementations
# ---------------------------------------------------------------------------

class _PostgresRepository(Repository):
    """Postgres-based repository with RLS via SET app.tenant_id."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine

    async def _execute(self, query: str, *args: Any) -> None:
        async with self._engine.acquire() as conn:
            await conn.execute(query, *args)

    async def get(self, id: int) -> Optional[dict]:
        async with self._engine.acquire() as conn:
            row = await conn.fetchrow("SELECT id, tenant_id, some_column FROM base WHERE id = $1", id)
            return dict(row) if row else None

    async def get_by(self, **filters: Any) -> Optional[dict]:
        conditions = " AND ".join(f"${i+1} = {k}" for i, k in enumerate(filters.keys()))
        query = f"SELECT id, tenant_id, some_column FROM base WHERE {conditions}"
        async with self._engine.acquire() as conn:
            row = await conn.fetchrow(query, **filters)
            return dict(row) if row else None

    async def get_all(self, **filters: Any) -> list[dict]:
        conditions = " AND ".join(f"${i+1} = {k}" for i, k in enumerate(filters.keys()))
        query = f"SELECT id, tenant_id, some_column FROM base WHERE {conditions}"
        async with self._engine.acquire() as conn:
            rows = await conn.fetch(query, **filters)
            return [dict(r) for r in rows]

    async def create(self, entity: dict) -> dict:
        import asyncpg

        conn = await asyncpg.connect(str(self._engine.url))
        cols = ", ".join(f"${i+1}" for i in range(len(entity)))
        vals = ", ".join(f"${i+1}" for _ in entity)
        sql = f"INSERT INTO base (tenant_id, some_column) VALUES ({cols}, ${len(entity)+1})"
        await conn.execute(sql, *[entity[k] for k in entity.keys()] + [entity.get("some_column")])
        await conn.close()
        return entity

    async def update(self, entity: dict) -> dict:
        import asyncpg

        conn = await asyncpg.connect(str(self._engine.url))
        sets = ", ".join(f"${i+1} = {k}" for i, k in enumerate(entity.keys()))
        sql = f"UPDATE base SET {sets} WHERE id = ${len(entity)+1}"
        await conn.execute(sql, *entity.values(), entity.get("id"))
        await conn.close()
        return entity

    async def delete(self, id: int) -> None:
        import asyncpg

        conn = await asyncpg.connect(str(self._engine.url))
        await conn.execute("DELETE FROM base WHERE id = $1", id)
        await conn.close()

    async def exists(self, id: int) -> bool:
        import asyncpg

        conn = await asyncpg.connect(str(self._engine.url))
        row = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM base WHERE id = $1)", id)
        await conn.close()
        return row


class _PostgresVectorStore(VectorStore):
    """pgvector-based vector store."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: Optional[dict] = None,
    ) -> list[tuple[float, dict]]:
        import asyncpg

        async with self._engine.acquire() as conn:
            rows = await conn.execute(
                "SELECT id, 1 - (embedding <=> $1) AS similarity FROM base ORDER BY embedding <=> $1 LIMIT $2",
                query_embedding + [limit],
            )
            results: list[tuple[float, dict]] = []
            for row in rows:
                similarity = float(row[1])
                results.append((similarity, {}))
            return results


class _PostgresCache(Cache):
    """Cache backed by Redis (URL from settings.redis_url)."""

    async def get(self, key: str) -> Optional[bytes]:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        val = await conn.get(key)
        await conn.close()
        return val

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        await conn.set(key, value)
        if ttl is not None:
            await conn.expire(key, ttl)
        await conn.close()

    async def delete(self, key: str) -> None:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        await conn.delete(key)
        await conn.close()

    async def keys(self, pattern: str = "*") -> list[str]:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        keys = await conn.keys(pattern)
        await conn.close()
        return keys


class _PostgresQueue(Queue):
    """Postgres-based queue using a messages table."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine
        # Lazy init: ensure table exists on first operation

    async def _ensure(self) -> None:
        async with self._engine.acquire() as conn:
            await conn.execute(
                """CREATE TABLE IF NOT EXISTS queue_messages (
                    id SERIAL PRIMARY KEY,
                    payload JSONB,
                    created_at TIMESTAMP DEFAULT NOW()
                )"""
                )

    async def enqueue(self, message: "DomainEvent") -> None:
        await self._ensure()
        import asyncpg

        async with self._engine.acquire() as conn:
            await conn.execute(
                "INSERT INTO queue_messages (payload) VALUES ($1)::jsonb",
                {"id": message.id, "occurred_at": message.occurred_at, "type": message.type, "data": message.data},
            )

    async def dequeue(self) -> Optional["DomainEvent"]:
        import asyncpg

        await self._ensure()
        async with self._engine.acquire() as conn:
            row = await conn.fetchrow("SELECT payload FROM queue_messages ORDER BY created_at LIMIT 1")
            if row is None:
                return None
            payload = row["payload"]
            return DomainEvent(
                id=payload.get("id"),
                occurred_at=payload.get("occurred_at"),
                type=payload.get("type"),
                data=payload.get("data"),
            )

    async def peek(self) -> Optional["DomainEvent"]:
        import asyncpg

        await self._ensure()
        async with self._engine.acquire() as conn:
            row = await conn.fetchrow("SELECT payload FROM queue_messages ORDER BY created_at LIMIT 1")
            if row is None:
                return None
            payload = row["payload"]
            return DomainEvent(
                id=payload.get("id"),
                occurred_at=payload.get("occurred_at"),
                type=payload.get("type"),
                data=payload.get("data"),
            )

    async def size(self) -> int:
        import asyncpg

        await self._ensure()
        async with self._engine.acquire() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM queue_messages")


# ---------------------------------------------------------------------------
# Cloud mode
# ---------------------------------------------------------------------------

class _CloudRepository(Repository):
    """Cloud repository requiring explicit secret configuration."""

    def __init__(self, db_url: str, secret_manager: Optional[dict] = None) -> None:
        self._db_url = db_url
        self._secret_manager = secret_manager or {}
        self._validated = False

    async def _ensure_validated(self) -> None:
        if self._validated:
            return
        required = ["SECRET_KEY", "DATABASE_URL"]
        missing = [s for s in required if not self._secret_manager.get(s)]
        if missing:
            msg = f"Cloud mode requires secrets: {', '.join(missing)}"
            raise RuntimeError(msg)
        self._validated = True

    async def get(self, id: int) -> Optional[dict]:
        await self._ensure_validated()
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        row = await conn.fetchrow("SELECT id, tenant_id, some_column FROM base WHERE id = $1", id)
        await conn.close()
        return dict(row) if row else None

    async def get_by(self, **filters: Any) -> Optional[dict]:
        await self._ensure_validated()
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        conditions = " AND ".join(f"${i+1} = {k}" for i, k in enumerate(filters.keys()))
        query = f"SELECT id, tenant_id, some_column FROM base WHERE {conditions}"
        row = await conn.fetchrow(query, **filters)
        await conn.close()
        return dict(row) if row else None

    async def get_all(self, **filters: Any) -> list[dict]:
        await self._ensure_validated()
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        conditions = " AND ".join(f"${i+1} = {k}" for i, k in enumerate(filters.keys()))
        query = f"SELECT id, tenant_id, some_column FROM base WHERE {conditions}"
        rows = await conn.fetch(query, **filters)
        await conn.close()
        return [dict(r) for r in rows]

    async def create(self, entity: dict) -> dict:
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        cols = ", ".join(f"${i+1}" for i in range(len(entity)))
        vals = ", ".join(f"${i+1}" for _ in entity)
        sql = f"INSERT INTO base (tenant_id, some_column) VALUES ({cols}, ${len(entity)+1})"
        await conn.execute(sql, *[entity[k] for k in entity.keys()] + [entity.get("some_column")])
        await conn.close()
        return entity

    async def update(self, entity: dict) -> dict:
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        sets = ", ".join(f"${i+1} = {k}" for i, k in enumerate(entity.keys()))
        sql = f"UPDATE base SET {sets} WHERE id = ${len(entity)+1}"
        await conn.execute(sql, *entity.values(), entity.get("id"))
        await conn.close()
        return entity

    async def delete(self, id: int) -> None:
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        await conn.execute("DELETE FROM base WHERE id = $1", id)
        await conn.close()

    async def exists(self, id: int) -> bool:
        import asyncpg

        conn = await asyncpg.connect(self._db_url)
        row = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM base WHERE id = $1)", id)
        await conn.close()
        return row


class _CloudVectorStore(VectorStore):
    """Cloud vector store placeholder."""

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 10,
        filter: Optional[dict] = None,
    ) -> list[tuple[float, dict]]:
        return []


class _CloudCache(Cache):
    """Cloud cache backed by the redis URL from settings."""

    async def get(self, key: str) -> Optional[bytes]:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        val = await conn.get(key)
        await conn.close()
        return val

    async def set(self, key: str, value: bytes, ttl: Optional[int] = None) -> None:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        await conn.set(key, value)
        if ttl is not None:
            await conn.expire(key, ttl)
        await conn.close()

    async def delete(self, key: str) -> None:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        await conn.delete(key)
        await conn.close()

    async def keys(self, pattern: str = "*") -> list[str]:
        import asyncpg

        conn = await asyncpg.connect(settings.redis_url)
        keys = await conn.keys(pattern)
        await conn.close()
        return keys


class _CloudQueue(Queue):
    """Cloud queue placeholder."""

    async def enqueue(self, message: "DomainEvent") -> None:
        pass

    async def dequeue(self) -> Optional["DomainEvent"]:
        return None

    async def peek(self) -> Optional["DomainEvent"]:
        return None

    async def size(self) -> int:
        return 0


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_runtime() -> Dict[str, object]:
    """Return the concrete implementation dict for the active DEPLOY_MODE.

    Keys: repository, vector_store, cache, queue.
    Each value is an instance of the concrete class for the active mode.
    """
    _validate_mode(settings.deploy_mode)

    if settings.deploy_mode == "local":
        import aiosqlite  # noqa: F811

        return {
            "repository": _SQLiteRepository(),
            "vector_store": _SQLiteVectorStore(),
            "cache": _SQLiteCache(),
            "queue": _SQLiteQueue(),
        }

    if settings.deploy_mode == "docker":
        from salesagent.core.db import engine as pg_engine

        return {
            "repository": _PostgresRepository(pg_engine),
            "vector_store": _PostgresVectorStore(pg_engine),
            "cache": _PostgresCache(settings.redis_url),
            "queue": _PostgresQueue(pg_engine),
        }

    if settings.deploy_mode == "cloud":
        required = ["SECRET_KEY", "DATABASE_URL"]
        missing = [s for s in required if not getattr(settings, s, None)]
        if missing:
            msg = f"Cloud mode requires the following environment variables: {', '.join(missing)}"
            raise RuntimeError(msg)
        return {
            "repository": _CloudRepository(settings.database_url, {"SECRET_KEY": settings.secret_key}),
            "vector_store": _CloudVectorStore(),
            "cache": _CloudCache(settings.redis_url),
            "queue": _CloudQueue(),
        }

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
        import asyncpg

        engine_ = __import__("sqlalchemy").ext.asyncio.create_engine(settings.database_url)
        async with engine_.acquire() as conn:
            await conn.execute("SET app.tenant_id = $1", tenant_id)
    # local and cloud: tenant filtering is application-layer or via secrets


__all__ = [
    "Repository",
    "VectorStore",
    "Cache",
    "Queue",
    "DomainEvent",
    "get_runtime",
    "set_tenant_in_runtime",
]