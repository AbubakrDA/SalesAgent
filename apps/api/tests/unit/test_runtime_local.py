"""VectorStore and Repository local implementation tests (async SQLite). Self-contained: models, fixtures, and tests."""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import String
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.pool import StaticPool

from salesagent.core.runtime import (
    _SQLiteCache,
    _SQLiteQueue,
    _SQLiteRepository,
    _SQLiteVectorStore,
)
from salesagent.core.tenancy import Base, clear_tenant_context, set_tenant_context
from salesagent.core.tenant_isolation import (
    install_tenant_isolation,
    run_raw,
)

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    content: Mapped[str] = mapped_column(String(500))
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)


class Widget(Base):
    __tablename__ = "widgets"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))


@pytest_asyncio.fixture
async def engine():
    install_tenant_isolation()
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Create FTS5 virtual table for vector store tests
        from sqlalchemy import text

        await conn.execute(
            text(
                "CREATE VIRTUAL TABLE IF NOT EXISTS fts_documents "
                "USING fts5(content, tenant_id UNINDEXED, doc_id UNINDEXED, "
                "tokenize='unicode61 remove_diacritics 2')"
            )
        )
    yield eng
    await eng.dispose()
    clear_tenant_context()


@pytest_asyncio.fixture
async def maker(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def seed_documents(maker, tenant, docs):
    set_tenant_context(tenant)
    async with maker() as s:
        for _i, (cid, content) in enumerate(docs):
            d = Document(id=cid, content=content, tenant_id=tenant)
            s.add(d)
        await s.flush()
        await s.commit()
        # Also insert into FTS table for vector store search
        for cid, content in docs:
            await run_raw(
                s,
                "INSERT INTO fts_documents (doc_id, content, tenant_id) VALUES (:doc_id, :content, :tenant_id)",
                {"doc_id": cid, "content": content},
            )
        await s.commit()


async def clear_all(maker):
    clear_tenant_context()
    async with maker() as s:
        await s.execute(Document.__table__.delete())
        await s.execute(Widget.__table__.delete())
        await s.commit()


# VectorStore tests
async def test_vectorstore_insert_and_search_tenant_a(maker):
    await seed_documents(
        maker,
        TENANT_A,
        [
            (
                "d1",
                "Arabic text للبحث",
            ),
            (
                "d2",
                "English search text",
            ),
        ],
    )
    set_tenant_context(TENANT_A)
    vs = _SQLiteVectorStore(maker)
    res = await vs.search("بحث", limit=2)
    assert len(res) >= 1
    assert any("d1" in r[1]["id"] for r in res)

    set_tenant_context(TENANT_B)
    res2 = await vs.search("Arabic", limit=2)
    ids = [r[1]["id"] for r in res2]
    assert not any(x == "d1" for x in ids)


async def test_vectorstore_delete(maker):
    await seed_documents(
        maker,
        TENANT_A,
        [
            (
                "d1",
                "test content",
            )
        ],
    )
    set_tenant_context(TENANT_A)
    vs = _SQLiteVectorStore(maker)
    await vs.delete("d1")
    res = await vs.search("content", limit=2)
    assert len(res) == 0


# Repository tests
async def test_repository_get_set(maker):
    await seed_documents(
        maker,
        TENANT_A,
        [
            (
                "d1",
                "content",
            )
        ],
    )
    set_tenant_context(TENANT_A)
    repo = _SQLiteRepository(maker, table=Document)
    r = await repo.get(1)
    assert r is not None
    assert r["tenant_id"] == TENANT_A


async def test_repository_get_by_tenant(maker):
    await seed_documents(
        maker,
        TENANT_A,
        [
            (
                "d1",
                "content",
            )
        ],
    )
    set_tenant_context(TENANT_A)
    repo = _SQLiteRepository(maker, table=Document)
    r = await repo.get_by(tenant_id=TENANT_A)
    assert r is not None
    assert r["tenant_id"] == TENANT_A


async def test_repository_get_all(maker):
    await seed_documents(
        maker,
        TENANT_A,
        [
            (
                "d1",
                "content1",
            ),
            (
                "d2",
                "content2",
            ),
        ],
    )
    set_tenant_context(TENANT_A)
    repo = _SQLiteRepository(maker, table=Document)
    rows = await repo.get_all()
    assert len(rows) >= 2


# Cache tests
async def test_cache_set_get(maker):
    set_tenant_context(TENANT_A)
    cache = _SQLiteCache()
    await cache.set("key1", b"value1")
    val = await cache.get("key1")
    assert val == b"value1"


async def test_cache_ttl(maker):
    set_tenant_context(TENANT_A)
    cache = _SQLiteCache()
    await cache.set("key2", b"value2", ttl=1)
    val = await cache.get("key2")
    assert val == b"value2"


async def test_cache_delete(maker):
    set_tenant_context(TENANT_A)
    cache = _SQLiteCache()
    await cache.set("key3", b"value3")
    await cache.delete("key3")
    val = await cache.get("key3")
    assert val is None


# Queue tests
async def test_queue_fifo(maker):
    set_tenant_context(TENANT_A)
    queue = _SQLiteQueue()
    await queue.enqueue({"id": "m1", "type": "msg"})
    await queue.enqueue({"id": "m2", "type": "msg"})
    await queue.enqueue({"id": "m3", "type": "msg"})
    assert (await queue.dequeue())["id"] == "m1"
    _ = await queue.dequeue()
    _ = await queue.dequeue()


async def test_queue_size(maker):
    set_tenant_context(TENANT_A)
    queue = _SQLiteQueue()
    assert await queue.size() == 0
    await queue.enqueue({"id": "m1", "type": "msg"})
    assert await queue.size() == 1


# Factory tests
def test_get_runtime_local_mode():
    from salesagent.core.runtime import get_runtime

    rt = get_runtime()
    assert "repository" in rt
    assert "vector_store" in rt
    assert "cache" in rt
    assert "queue" in rt
    assert isinstance(rt["repository"], _SQLiteRepository)
    assert isinstance(rt["vector_store"], _SQLiteVectorStore)
    assert isinstance(rt["cache"], _SQLiteCache)
    assert isinstance(rt["queue"], _SQLiteQueue)


def test_get_runtime_docker_mode():
    from salesagent.core.config import settings
    from salesagent.core.runtime import get_runtime

    original = settings.deploy_mode
    settings.deploy_mode = "docker"
    try:
        with pytest.raises(NotImplementedError):
            get_runtime()
    finally:
        settings.deploy_mode = original


def test_get_runtime_cloud_mode():
    from salesagent.core.config import settings
    from salesagent.core.runtime import get_runtime

    original = settings.deploy_mode
    original_secret = settings.secret_key
    settings.deploy_mode = "cloud"
    settings.secret_key = "real-secret-key-change-me"
    try:
        with pytest.raises(NotImplementedError):
            get_runtime()
    finally:
        settings.deploy_mode = original
        settings.secret_key = original_secret


# Cloud mode validation tests
def test_invalid_deploy_mode_rejected():
    """Settings(deploy_mode="invalid") raises ValidationError at config level."""
    from pydantic import ValidationError

    from salesagent.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(deploy_mode="invalid")


def test_cloud_mode_refuses_sqlite():
    """Cloud mode with SQLite database_url raises RuntimeError BEFORE NotImplementedError."""
    from salesagent.core.config import settings
    from salesagent.core.runtime import get_runtime

    original_mode = settings.deploy_mode
    original_db = settings.database_url
    settings.deploy_mode = "cloud"
    settings.database_url = "sqlite+aiosqlite:///.salesagent.db"
    try:
        with pytest.raises(RuntimeError, match="Cloud mode refuses SQLite"):
            get_runtime()
    finally:
        settings.deploy_mode = original_mode
        settings.database_url = original_db


def test_cloud_mode_refuses_missing_secrets():
    """Cloud mode with default/placeholder SECRET_KEY raises RuntimeError BEFORE NotImplementedError."""
    from salesagent.core.config import settings
    from salesagent.core.runtime import get_runtime

    original_mode = settings.deploy_mode
    original_secret = settings.secret_key
    original_db = settings.database_url
    settings.deploy_mode = "cloud"
    settings.database_url = "postgresql+asyncpg://user:pass@host/db"
    settings.secret_key = "change-me-in-production"  # placeholder
    try:
        with pytest.raises(RuntimeError, match="Cloud mode requires a non-default SECRET_KEY"):
            get_runtime()
    finally:
        settings.deploy_mode = original_mode
        settings.secret_key = original_secret
        settings.database_url = original_db


def test_cloud_mode_valid_config_raises_notimplemented():
    """Cloud mode with valid Postgres URL and real secret raises NotImplementedError (cloud not implemented)."""
    from salesagent.core.config import settings
    from salesagent.core.runtime import get_runtime

    original_mode = settings.deploy_mode
    original_secret = settings.secret_key
    original_db = settings.database_url
    settings.deploy_mode = "cloud"
    settings.database_url = "postgresql+asyncpg://user:pass@host/db"
    settings.secret_key = "real-secret-key-change-me"
    try:
        with pytest.raises(NotImplementedError, match="Cloud mode is not yet implemented"):
            get_runtime()
    finally:
        settings.deploy_mode = original_mode
        settings.secret_key = original_secret
        settings.database_url = original_db
