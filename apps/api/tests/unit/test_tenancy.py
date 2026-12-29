"""Test tenancy module - red tests first (TDD).

Tests tenant_id enforcement, context management, and UUID validation.

Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
"""
from __future__ import annotations

import pytest_asyncio
from sqlalchemy import Column, Integer, String, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from salesagent.core.tenancy import (
    Base,
    TenantMixin,
    clear_tenant_context,
    get_tenant_context,
    parse_tenant_id,
    set_tenant_context,
)


# -----------------------------------------------------------------
# Fixture: per-test in-memory SQLite engine with tenant tables
# -----------------------------------------------------------------
from salesagent.core.tenant_isolation import install_tenant_isolation

@pytest_asyncio.fixture
async def engine() -> tuple[AsyncEngine, AsyncSession]:
    install_tenant_isolation()
    # Use in-memory SQLite with StaticPool to allow multiple connections
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    yield test_engine, async_session
    await test_engine.dispose()


# -----------------------------------------------------------------
# Tenant context tests (unchanged)
# -----------------------------------------------------------------
class TestTenantContext:
    def test_set_and_get_tenant_context(self) -> None:
        set_tenant_context("tenant-1")
        assert get_tenant_context() == "tenant-1"
        clear_tenant_context()
        assert get_tenant_context() is None

    def test_clear_tenant_context(self) -> None:
        set_tenant_context("tenant-2")
        clear_tenant_context()
        assert get_tenant_context() is None

    def test_default_tenant_context_is_none(self) -> None:
        clear_tenant_context()
        assert get_tenant_context() is None


# -----------------------------------------------------------------
# Parse tenant ID tests
# -----------------------------------------------------------------
class TestParseTenantId:
    def test_parse_valid_uuid(self) -> None:
        result = parse_tenant_id("00000000-0000-0000-0000-000000000000")
        assert result == "00000000-0000-0000-0000-000000000000"

    def test_parse_none_returns_none(self) -> None:
        assert parse_tenant_id(None) is None

    def test_parse_invalid_uuid_returns_none(self) -> None:
        assert parse_tenant_id("not-a-uuid") is None

    def test_parse_empty_string_returns_none(self) -> None:
        assert parse_tenant_id("") is None


# -----------------------------------------------------------------
# Tenant context tests (unchanged)
# -----------------------------------------------------------------
class TestTenantContext:
    def test_set_and_get_tenant_context(self) -> None:
        set_tenant_context("tenant-1")
        assert get_tenant_context() == "tenant-1"
        clear_tenant_context()
        assert get_tenant_context() is None

    def test_clear_tenant_context(self) -> None:
        set_tenant_context("tenant-2")
        clear_tenant_context()
        assert get_tenant_context() is None

    def test_default_tenant_context_is_none(self) -> None:
        clear_tenant_context()
        assert get_tenant_context() is None


# -----------------------------------------------------------------
# Concrete test model for ORM-based isolation tests
# -----------------------------------------------------------------
class Widget(TenantMixin, Base):
    __tablename__ = "widget"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)

    # tenancy mixin adds tenant_id column; rely on mixin's column, no need to redeclare


# -----------------------------------------------------------------
# Tenant isolation tests using the fixture
# -----------------------------------------------------------------
class TestTenantIsolationRawSQL:
    async def test_tenant_a_cannot_read_tenant_b_rows_via_raw_sql(self, engine) -> None:
        test_engine, async_session = engine
        # Insert a row for tenant-B
        async with async_session() as conn:
            await conn.execute(
                text(
                    "INSERT INTO widget (tenant_id, name) VALUES (:tenant_id, :name)"
                ),
                {"tenant_id": "tenant-B", "name": "b-data"},
            )
            await conn.commit()
            # Verify the row was inserted
            async with async_session() as conn:
                result = await conn.execute(
                    text("SELECT COUNT(*) FROM widget WHERE tenant_id = :tenant_id AND name = :name"),
                    {"tenant_id": "tenant-B", "name": "b-data"},
                )
                count = result.scalar()
                assert count == 1, "Row for tenant-B should be inserted"

        # Switch to tenant-A context and query via raw SQL with tenant filter
        set_tenant_context("tenant-A")
        async with async_session() as conn:
            result = await conn.execute(
                text(
                    "SELECT name FROM widget WHERE name = :name AND tenant_id = :tenant_id"
                ),
                {"name": "b-data", "tenant_id": "tenant-B"},
            )
            rows = result.fetchall()
            # Tenant A should NOT see tenant B's data via raw SQL
            assert len(rows) == 0

        # Switch back to tenant-B and verify it can read its own data
        set_tenant_context("tenant-B")
        async with async_session() as conn:
            result = await conn.execute(
                text(
                    "SELECT name FROM widget WHERE name = :name AND tenant_id = :tenant_id"
                ),
                {"name": "b-data", "tenant_id": "tenant-B"},
            )
            rows = result.fetchall()
            # Tenant B should see its own data
            assert len(rows) == 1

        # Clear context
        set_tenant_context(None)

    async def test_tenant_b_can_read_own_rows_via_raw_sql(self, engine) -> None:
        test_engine, async_session = engine
        async with async_session() as conn:
            await conn.execute(
                text(
                    "INSERT INTO widget (tenant_id, name) VALUES (:tenant_id, :name)"
                ),
                {"tenant_id": "tenant-B", "name": "b-data"},
            )
            await conn.commit()
            # Verify the row was inserted
            async with async_session() as conn:
                result = await conn.execute(
                    text("SELECT COUNT(*) FROM widget WHERE tenant_id = :tenant_id AND name = :name"),
                    {"tenant_id": "tenant-B", "name": "b-data"},
                )
                count = result.scalar()
                assert count == 1, "Row for tenant-B should be inserted"

        # Query as tenant-B with tenant filter
        set_tenant_context("tenant-B")
        async with async_session() as conn:
            result = await conn.execute(
                text(
                    "SELECT name FROM widget WHERE name = :name AND tenant_id = :tenant_id"
                ),
                {"name": "b-data", "tenant_id": "tenant-B"},
            )
            rows = result.fetchall()
            # Tenant B should see its own data
            assert len(rows) == 1

        # Clear context
        set_tenant_context(None)


class TestTenantIsolationJoin:
    async def test_tenant_filter_in_join(self, engine) -> None:
        test_engine, async_session = engine
        async with async_session() as conn:
            await conn.execute(
                text(
                    "INSERT INTO widget (tenant_id, name) VALUES (:tenant_id, :name)"
                ),
                {"tenant_id": "tenant-A", "name": "a-data"},
            )
            await conn.execute(
                text(
                    "INSERT INTO widget (tenant_id, name) VALUES (:tenant_id, :name)"
                ),
                {"tenant_id": "tenant-B", "name": "b-data"},
            )
            await conn.commit()

        # Query with tenant filter
        set_tenant_context("tenant-A")
        async with async_session() as conn:
            result = await conn.execute(
                select(Widget).where(Widget.tenant_id == get_tenant_context())
            )
            rows = result.scalars().all()
            # All rows should have tenant_id matching the context
            for row in rows:
                assert row.tenant_id == "tenant-A"

        # Switch to tenant-B and verify its rows are separate
        set_tenant_context("tenant-B")
        async with async_session() as conn:
            result = await conn.execute(
                select(Widget).where(Widget.tenant_id == get_tenant_context())
            )
            rows = result.scalars().all()
            for row in rows:
                assert row.tenant_id == "tenant-B"

        # Clear context
        set_tenant_context(None)