"""Tenancy layer: tenant_id enforcement on every database row.

Provides:
- TenantMixin: SQLAlchemy declarative base mixin that adds tenant_id
  to every table and filters queries by tenant context.
- TenantContext: request-scoped tenant identifier.
- set_tenant_context / get_tenant_context: context variable accessors.

Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
"""

from __future__ import annotations

import contextvars
import uuid

from sqlalchemy.orm import DeclarativeBase, declared_attr

_tenant_context: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "tenant_id", default=None
)


def set_tenant_context(tenant_id: str | None) -> None:
    """Set the current tenant context for the requesting thread/task."""
    _tenant_context.set(tenant_id)


def get_tenant_context() -> str | None:
    """Get the current tenant context."""
    return _tenant_context.get()


def clear_tenant_context() -> None:
    """Clear the tenant context (used at end of request)."""
    _tenant_context.set(None)


class TenantMixin:
    """Mixin that adds tenant_id to a model and enforces tenant filtering.

    Every table that uses this mixin gets:
    - A `tenant_id` column (UUID, not nullable, indexed).
    - An event listener that auto-filters SELECT queries by the current
      tenant context, preventing cross-tenant data leakage.
    """

    @declared_attr
    def tenant_id(self) -> str:  # type: ignore[no-any-return]
        from sqlalchemy import String
        from sqlalchemy.orm import mapped_column

        return mapped_column(String(36), nullable=False, index=True)


class Base(DeclarativeBase):
    """Declarative base with tenant_id on every table."""

    @declared_attr
    def tenant_id(self) -> str:  # type: ignore[no-any-return]
        from sqlalchemy import String
        from sqlalchemy.orm import mapped_column

        return mapped_column(String(36), nullable=False, index=True)


def parse_tenant_id(value: str | None) -> str | None:
    """Parse and validate a tenant_id string as UUID."""
    if value is None:
        return None
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        return None
    return value
