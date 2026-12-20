"""Test tenancy module - red tests first (TDD).

Tests tenant_id enforcement, context management, and UUID validation.
Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
"""

from __future__ import annotations

from salesagent.core.tenancy import (
    Base,
    TenantMixin,
    clear_tenant_context,
    get_tenant_context,
    parse_tenant_id,
    set_tenant_context,
)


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


class TestBase:
    """Test declarative Base has tenant_id."""

    def test_base_has_tenant_id_attribute(self) -> None:
        assert hasattr(Base, "tenant_id")
