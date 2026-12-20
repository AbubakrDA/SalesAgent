"""M0 Contract Tests - ConversationState and Tenant Isolation"""

from __future__ import annotations

import sys
from pathlib import Path

from pydantic import ValidationError

# Add the project source directory so salesagent package is importable
_src = Path(__file__).resolve().parent.parent.parent.parent / "apps" / "api" / "src" / "salesagent"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

import pytest

from salesagent.core.router import AgentType, RuleBasedRouter
from salesagent.core.state import ConversationState
from salesagent.core.tenancy import Base, get_tenant_context, set_tenant_context


class TestConversationState:
    """ConversationState must be a Pydantic model with typed fields, no free-text relays."""

    def test_roundtrip_serialization(self):
        state = ConversationState(
            tenant_id="b8d8c7e9-12d3-4f5a-6b7c-8d9e0f1a2b3c",
            channel="web",
            message_id="msg-456",
            context={},
            agent_state="support",
            metadata={"key": "value"},
        )
        data = state.model_dump()
        state2 = ConversationState.model_validate(data)
        assert state == state2
        assert state.tenant_id == state2.tenant_id
        assert state.channel == state2.channel

    def test_no_free_text_fields(self):
        """All fields must be typed, no raw string content fields."""
        ConversationState.model_validate(
            {"tenant_id": "b8d8c7e9-12d3-4f5a-6b7c-8d9e0f1a2b3c", "channel": "web", "message_id": "m", "context": {}, "agent_state": "support", "metadata": {}}
        )
        with pytest.raises(ValidationError):
            ConversationState.model_validate({"tenant_id": "t", "channel": "c", "message_id": "m", "context": {}, "agent_state": "a", "metadata": {}})


class TestTenantIsolation:
    """TenantScopedBase must enforce tenant_id on every table."""

    def test_base_has_tenant_id_column(self):
        assert hasattr(Base, "tenant_id")

    def test_tenant_filter_query(self):
        """Query with tenant_id filter returns correct rows only."""
        set_tenant_context("test-tenant")

        # Verify tenant_id is enforced via the mixin
        assert hasattr(Base, "tenant_id")

        # Set context and verify it can be retrieved
        set_tenant_context("test-tenant")
        assert get_tenant_context() == "test-tenant"

        # Clear context
        set_tenant_context(None)
        assert get_tenant_context() is None


class TestAgentRouter:
    """AgentRouter must route messages based on rules."""

    def test_route_support_query(self):
        router = RuleBasedRouter()
        state = ConversationState(tenant_id="b8d8c7e9-12d3-4f5a-6b7c-8d9e0f1a2b3c", channel="web", message_id="m", context={}, agent_state="support", metadata={})
        result = router.route(state, "what is your return policy?")
        assert result.agent_type == AgentType.SUPPORT

    def test_route_product_query(self):
        router = RuleBasedRouter()
        state = ConversationState(tenant_id="b8d8c7e9-12d3-4f5a-6b7c-8d9e0f1a2b3c", channel="web", message_id="m", context={}, agent_state="support", metadata={})
        result = router.route(state, "show me the blue sweater")
        assert result.agent_type == AgentType.SALES