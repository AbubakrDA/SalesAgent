"""SalesAgent core package."""

from salesagent.core.config import get_settings, settings
from salesagent.core.db import async_session_maker, engine, get_session
from salesagent.core.errors import ConfigurationError, SalesAgentError, TenantIsolationError
from salesagent.core.logging import configure_logging, get_logger
from salesagent.core.router import AgentRouter, AgentType, RouterResult, RuleBasedRouter
from salesagent.core.state import AgentState, Channel, ConversationState
from salesagent.core.tenancy import (
    Base,
    TenantMixin,
    clear_tenant_context,
    get_tenant_context,
    parse_tenant_id,
    set_tenant_context,
)
from salesagent.core.tracing import get_tracer, init_tracing

__all__ = [
    "settings",
    "get_settings",
    "engine",
    "async_session_maker",
    "get_session",
    "SalesAgentError",
    "TenantIsolationError",
    "ConfigurationError",
    "configure_logging",
    "get_logger",
    "AgentRouter",
    "RouterResult",
    "RuleBasedRouter",
    "AgentType",
    "ConversationState",
    "Channel",
    "AgentState",
    "Base",
    "TenantMixin",
    "set_tenant_context",
    "get_tenant_context",
    "clear_tenant_context",
    "parse_tenant_id",
    "init_tracing",
    "get_tracer",
]
