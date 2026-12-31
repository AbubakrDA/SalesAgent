"""ConversationState contract shared between all agents.

Pydantic model with typed fields only - no free-text relays.
Fields: tenant_id, channel, message_id, context, agent_state, metadata.

Per AGENTS.md: this is the shared contract between all agents; do not
parallelize work that touches it without landing the contract first.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class Channel(StrEnum):
    """Supported communication channels."""

    WEB = "web"
    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"
    MESSENGER = "messenger"


class AgentState(StrEnum):
    """Current agent processing state."""

    ROUTING = "routing"
    SALES = "sales"
    SUPPORT = "support"
    ORDER = "order"
    HANDOFF = "handoff"
    COMPLETE = "complete"
    ERROR = "error"


class ConversationState(BaseModel):
    """Shared conversation state passed between all agents."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_default=True,
    )

    tenant_id: UUID = Field(..., description="Tenant identifier for multi-tenant isolation")
    channel: Channel = Field(..., description="Communication channel")
    message_id: str = Field(
        default_factory=lambda: str(uuid4()), description="Unique message identifier"
    )
    context: dict[str, Any] = Field(
        default_factory=dict, description="Arbitrary conversation context"
    )
    agent_state: AgentState = Field(default=AgentState.ROUTING, description="Current agent state")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    def model_copy_tenant_isolated(self, tenant_id: UUID) -> ConversationState:
        """Return a copy with a different tenant_id (for testing isolation)."""
        return self.model_copy(update={"tenant_id": tenant_id})
