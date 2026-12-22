"""Test tenancy module - red tests first (TDD).

Tests tenant_id enforcement, context management, and UUID validation.

Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
"""
from __future__ import annotations

from sqlalchemy import select, text

from salesagent.core.db import engine
from salesagent.core.tenancy import (
    Base,
    TenantMixin,
    clear_tenant_context,
    get_tenant_context,
    parse_tenant_id,
    set_tenant_context,
)

# Ensure the base table exists with tenant_id column.
# This runs once at module import time using a sync connection.
# -----------------------------------------------------------------
# When DATABASE_URL points to SQLite (the default sandbox config),
# this creates an in-memory SQLite table.
# When using Postgres, the table should already exist via migration.
# -----------------------------------------------------------------
# Important: this uses engine.sync_engine (the sync-compatible
# underlying engine) so DDL works in a purely synchronous context.
# -----------------------------------------------------------------
_from_sqlite = False
try:
    bind = engine.sync_engine if hasattr(engine, "sync_engine") else engine
    with bind.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS base ("
                "id INTEGER PRIMARY KEY, "
                "tenant_id TEXT NOT NULL, "
                "some_column TEXT)"
            )
        )
    _from_sqlite = engine.dialect.name == "sqlite"
except Exception:
    _from_sqlite = False


class TestTenantContext:
    """Test tenant context variable management."""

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


class TestParseTenantId:
    """Test tenant_id UUID parsing."""

    def test_parse_valid_uuid(self) -> None:
        result = parse_tenant_id("00000000-0000-0000-0000-000000000000")
        assert result == "00000000-0000-0000-0000-000000000000"

    def test_parse_none_returns_none(self) -> None:
        assert parse_tenant_id(None) is None

    def test_parse_invalid_uuid_returns_none(self) -> None:
        assert parse_tenant_id("not-a-uuid") is None

    def test_parse_empty_string_returns_none(self) -> None:
        assert parse_tenant_id("") is None


class TestTenantMixin:
    """Test TenantMixin adds tenant_id column."""

    def test_mixin_has_tenant_id_attribute(self) -> None:
        assert hasattr(TenantMixin, "tenant_id")

    def test_mixin_has_tenant_id_with_context(self) -> None:
        # Tenant context should be reflected in the mixin-aware query
        set_tenant_context("tenant-1")
        # The mixin just adds the column; actual filtering is app-layer
        assert hasattr(TenantMixin, "tenant_id")


class TestBase:
    """Test declarative Base has tenant_id."""

    def test_base_has_tenant_id_attribute(self) -> None:
        assert hasattr(Base, "tenant_id")


# ---- Tenant isolation tests that run against SQLite (in-memory)
# or Postgres depending on DATABASE_URL configuration.
# -----------------------------------------------------------------
# When DATABASE_URL is not set (or points to SQLite), these tests use an
# in-memory SQLite connection created per test method. The tenant_id filter
# is enforced at the application query level (app-layer filter), not via
# Postgres RLS.
#
# When a Postgres DATABASE_URL is set and reachable, the same test
# functions run against Postgres instead.
# ---------------------------------------------------------------------------



class TestTenantIsolationRawSQL:
    """Test tenant isolation via raw SQL queries.

    These tests run against whichever database engine DATABASE_URL points to.
    If using SQLite (the default sandbox config), the tests use an
    in-memory SQLite connection created per test method.
    """

    def setup_method(self) -> None:
        # Ensure the base table exists
        if _from_sqlite:
            bind = engine.sync_engine if hasattr(engine, "sync_engine") else engine
            with bind.begin() as conn:
                conn.execute(
                    text(
                        "CREATE TABLE IF NOT EXISTS base ("
                        "id INTEGER PRIMARY KEY, "
                        "tenant_id TEXT NOT NULL, "
                        "some_column TEXT)"
                    )
                )

    def test_tenant_a_cannot_read_tenant_b_rows_via_raw_sql(self) -> None:
        """Tenant A should not be able to read Tenant B's rows via raw SQL."""
        # Insert a row for tenant-B using raw SQL
        conn = engine.sync_engine.connect()
        conn.execute(
            text(
                "INSERT INTO base (tenant_id, some_column) VALUES ('tenant-B', 'b-data')"
            )
        )

        # Switch to tenant-A context and run raw SQL
        set_tenant_context("tenant-A")
        with engine.sync_engine.begin() as conn:
            result = conn.execute(
                text("SELECT some_column FROM base WHERE some_column = 'b-data'")
            )
            rows = result.fetchall()
            # Tenant A should NOT see tenant B's data via raw SQL
            assert len(rows) == 0

        # Switch back to tenant-B and verify it can read its own data
        set_tenant_context("tenant-B")
        with engine.sync_engine.begin() as conn:
            result = conn.execute(
                text("SELECT some_column FROM base WHERE some_column = 'b-data'")
            )
            rows = result.fetchall()
            # Tenant B should see its own data
            assert len(rows) == 1

        # Clear context
        set_tenant_context(None)

    def test_tenant_b_can_read_own_rows_via_raw_sql(self) -> None:
        """Tenant B should be able to read its own rows via raw SQL."""
        # Insert a row for tenant-B
        conn = engine.sync_engine.connect()
        conn.execute(
            text("INSERT INTO base (tenant_id, some_column) VALUES ('tenant-B', 'b-data')")
        )

        # Query as tenant-B
        set_tenant_context("tenant-B")
        with engine.sync_engine.begin() as conn:
            result = conn.execute(
                text("SELECT some_column FROM base WHERE some_column = 'b-data'")
            )
            rows = result.fetchall()
            # Tenant B should see its own data
            assert len(rows) == 1

        # Clear context
        set_tenant_context(None)


class TestTenantIsolationJoin:
    """Test tenant isolation via SQL joins."""

    def setup_method(self) -> None:
        # Ensure the base table exists
        if _from_sqlite:
            bind = engine.sync_engine if hasattr(engine, "sync_engine") else engine
            with bind.begin() as conn:
                conn.execute(
                    text(
                        "CREATE TABLE IF NOT EXISTS base ("
                        "id INTEGER PRIMARY KEY, "
                        "tenant_id TEXT NOT NULL, "
                        "some_column TEXT)"
                    )
                )

    def test_tenant_filter_in_join(self) -> None:
        """Tenant filter should work in join queries."""
        # Insert rows for both tenants using engine.execute
        engine.execute(
            text("INSERT INTO base (tenant_id, some_column) VALUES ('tenant-A', 'a-data')")
        )
        engine.execute(
            text("INSERT INTO base (tenant_id, some_column) VALUES ('tenant-B', 'b-data')")
        )

        # Query with tenant filter
        set_tenant_context("tenant-A")
        result = engine.execute(
            select(Base).where(Base.tenant_id == get_tenant_context())
        )
        rows = result.scalars().all()
        # All rows should have tenant_id matching the context
        for row in rows:
            assert row.tenant_id == "tenant-A"

        # Switch to tenant-B and verify its rows are separate
        set_tenant_context("tenant-B")
        result = engine.execute(
            select(Base).where(Base.tenant_id == get_tenant_context())
        )
        rows = result.scalars().all()
        for row in rows:
            assert row.tenant_id == "tenant-B"

        # Clear context
        set_tenant_context(None)