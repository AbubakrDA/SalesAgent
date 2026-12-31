"""Tenancy base: tenant context and a declarative Base with tenant_id on every table.

Per AGENTS.md: tenant_id on every row, enforced in the data layer, tested.
"""

from __future__ import annotations

import contextvars
import uuid

from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

_tenant_context: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "tenant_id", default=None
)


def set_tenant_context(tenant_id: str | None) -> None:
    _tenant_context.set(tenant_id)


def get_tenant_context() -> str | None:
    return _tenant_context.get()


def clear_tenant_context() -> None:
    _tenant_context.set(None)


def parse_tenant_id(value: str | None) -> str | None:
    """Return the canonical UUID string, or None if invalid."""
    if value is None:
        return None
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError):
        return None


class TenantMixin:
    """Marker mixin for models that are tenant scoped (Base already adds tenant_id)."""


class Base(DeclarativeBase):
    """Declarative base: every table gets a non-null, indexed tenant_id."""

    @declared_attr
    def tenant_id(cls) -> Mapped[str]:  # noqa: N805
        return mapped_column(String(36), nullable=False, index=True)
