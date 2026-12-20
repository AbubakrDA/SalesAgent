"""Contract test: AgentRouter routing behavior.

Per M0 plan: routes web chat to sales, support queries to support.
"""

from __future__ import annotations

from uuid import uuid4

from salesagent.core.router import AgentType, RuleBasedRouter
from salesagent.core.state import Channel, ConversationState


class TestAgentRouterContract:
    """Contract tests for AgentRouter."""

    def setup_method(self) -> None:
        self.router = RuleBasedRouter()

    def test_routes_web_chat_to_sales(self) -> None:
        """Web chat messages about products should route to sales."""
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        result = self.router.route(state, "I want to buy a product")
        assert result.agent_type == AgentType.SALES

    def test_routes_support_queries_to_support(self) -> None:
        """Support queries should route to support agent."""
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        result = self.router.route(state, "I need help with my account")
        assert result.agent_type == AgentType.SUPPORT

    def test_router_returns_confidence_score(self) -> None:
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        result = self.router.route(state, "help")
        assert 0 <= result.confidence <= 1

    def test_router_returns_reason(self) -> None:
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        result = self.router.route(state, "help")
        assert isinstance(result.reason, str)
        assert len(result.reason) > 0

    def test_llm_supervisor_hook_exists(self) -> None:
        """M2 hook point: route_with_llm_supervisor must exist."""
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        result = self.router.route_with_llm_supervisor(state, "refund request")
        assert result.agent_type == AgentType.SUPPORT
