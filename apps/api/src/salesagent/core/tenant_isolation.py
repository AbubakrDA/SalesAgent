"""Query-level tenant isolation for SQLite/Postgres (app-layer enforcement).

- Every ORM SELECT/UPDATE/DELETE is automatically filtered by the current tenant.
- Inserts get tenant_id set automatically; writing another tenant's id is rejected.
- No tenant context => fail closed (TenantContextMissing).
- Raw SQL is only allowed through run_raw(), which binds :tenant_id itself.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.engine import Result
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria
from sqlalchemy.sql.elements import TextClause

from salesagent.core.tenancy import Base, get_tenant_context


class TenantContextMissing(RuntimeError):
    """Raised when data access happens without a tenant context."""


class TenantViolation(RuntimeError):
    """Raised when code tries to write or address another tenant's data."""


class TenantSQLError(ValueError):
    """Raised when a raw SQL statement does not satisfy the tenant rules."""


def require_tenant() -> str:
    tenant = get_tenant_context()
    if tenant is None:
        raise TenantContextMissing("No valid tenant context set; refusing data access.")
    return tenant


_installed = False


def install_tenant_isolation() -> None:
    """Register the global session listeners once (idempotent)."""
    global _installed  # noqa: PLW0603
    if _installed:
        return
    _installed = True

    @event.listens_for(Session, "do_orm_execute")
    def _filter(state: ORMExecuteState) -> None:
        if state.execution_options.get("tenant_unscoped", False):
            return
        if isinstance(state.statement, TextClause):
            try:
                tenant = require_tenant()
            except TenantContextMissing:
                return
            params = state.parameters
            if isinstance(params, dict):
                state.parameters = {**params, "tenant_id": tenant}
            elif isinstance(params, list):
                state.parameters = [
                    {**p, "tenant_id": tenant} if isinstance(p, dict) else p
                    for p in params
                ]
            else:
                state.parameters = {"tenant_id": tenant}
            return
        if not (state.is_select or state.is_update or state.is_delete):
            return
        tenant = require_tenant()
        state.statement = state.statement.options(
            with_loader_criteria(
                Base,
                lambda cls: cls.tenant_id == tenant,
                include_aliases=True,
            )
        )

    @event.listens_for(Session, "before_flush")
    def _stamp(session: Session, flush_context: Any, instances: Any) -> None:
        tenant = require_tenant()
        for obj in session.new:
            if not hasattr(obj, "tenant_id"):
                continue
            current = getattr(obj, "tenant_id", None)
            if current is None:
                obj.tenant_id = tenant
            elif current != tenant:
                raise TenantViolation("Cannot insert a row for another tenant.")
        for obj in session.dirty:
            if hasattr(obj, "tenant_id") and obj.tenant_id != tenant:
                raise TenantViolation("Cannot modify a row of another tenant.")
        for obj in session.deleted:
            if hasattr(obj, "tenant_id") and obj.tenant_id != tenant:
                raise TenantViolation("Cannot delete a row of another tenant.")


async def run_raw(
    session: AsyncSession,
    sql: str,
    params: Mapping[str, Any] | None = None,
) -> Result[Any]:
    """The ONLY allowed way to run raw SQL.

    The statement must contain a ':tenant_id' placeholder (one per tenant table
    it touches); the value is bound here from the tenant context. Callers cannot
    pass tenant_id themselves. This is a guard, not a SQL parser: it cannot prove
    every joined table is filtered, so reviewers must check joins.
    """
    tenant = require_tenant()
    params = dict(params or {})
    if "tenant_id" in params:
        raise TenantSQLError("Do not pass tenant_id; it is bound from the tenant context.")
    if ":tenant_id" not in sql:
        raise TenantSQLError("Raw SQL must filter on :tenant_id.")
    if ";" in sql.strip().rstrip(";"):
        raise TenantSQLError("Multiple statements are not allowed.")
    return await session.execute(text(sql), {**params, "tenant_id": tenant})