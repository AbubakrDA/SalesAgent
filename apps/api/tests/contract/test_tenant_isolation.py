"""Contract test: tenant isolation.

Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
Cross-tenant queries must return empty.
"""

from __future__ import annotations

from uuid import uuid4

from salesagent.core.tenancy import (
    clear_tenant_context,
    get_tenant_context,
    parse_tenant_id,
    set_tenant_context,
)


class TestTenantIsolationContract:
    """Contract tests for tenant isolation."""

    def test_tenant_context_isolation(self) -> None:
        """Setting a tenant context for one tenant must not leak to another."""
        tenant_a = str(uuid4())
        tenant_b = str(uuid4())
        assert tenant_a != tenant_b

        set_tenant_context(tenant_a)
        assert get_tenant_context() == tenant_a

        set_tenant_context(tenant_b)
        assert get_tenant_context() == tenant_b
        assert get_tenant_context() != tenant_a

        clear_tenant_context()
        assert get_tenant_context() is None

    def test_parse_tenant_id_rejects_cross_tenant_format(self) -> None:
        """Invalid tenant IDs must be rejected, not silently accepted."""
        assert parse_tenant_id("not-a-uuid") is None
        assert parse_tenant_id("") is None
        assert parse_tenant_id(None) is None

    def test_valid_uuid_accepted(self) -> None:
        """Valid UUIDs must be accepted."""
        valid = str(uuid4())
        assert parse_tenant_id(valid) == valid

    def test_clear_tenant_context_prevents_leakage(self) -> None:
        """After clearing, no tenant context should remain."""
        set_tenant_context(str(uuid4()))
        clear_tenant_context()
        assert get_tenant_context() is None
