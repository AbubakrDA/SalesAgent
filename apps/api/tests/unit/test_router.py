"""Test AgentRouter - red tests first (TDD).

Tests rule-based routing: web chat to sales, support queries to support,
etc. Per M0 plan: routes correctly based on rules, LLM supervisor hook exists.
"""

from __future__ import annotations

from uuid import uuid4

from salesagent.core.router import AgentType, RuleBasedRouter
from salesagent.core.state import Channel, ConversationState


class TestRuleBasedRouter:
    """Test rule-based message routing."""

    def setup_method(self) -> None:
        self.router = RuleBasedRouter()

    def _make_state(self, tenant_id=None) -> ConversationState:
        if tenant_id is None:
            tenant_id = uuid4()
        return ConversationState(tenant_id=tenant_id, channel=Channel.WEB)

    def test_routes_sales_keywords_to_sales(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "I want to buy a product")
        assert result.agent_type == AgentType.SALES
        assert result.confidence > 0

    def test_routes_price_keyword_to_sales(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "What is the price?")
        assert result.agent_type == AgentType.SALES

    def test_routes_support_keywords_to_support(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "I need help with a refund")
        assert result.agent_type == AgentType.SUPPORT

    def test_routes_return_keyword_to_support(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "How do I return an item?")
        assert result.agent_type == AgentType.SUPPORT

    def test_routes_order_keywords_to_order(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "Where is my order?")
        assert result.agent_type == AgentType.ORDER

    def test_routes_tracking_to_order(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "Track my package")
        assert result.agent_type == AgentType.ORDER

    def test_routes_handoff_keywords_to_handoff(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "I want to talk to a human")
        assert result.agent_type == AgentType.HANDOFF

    def test_routes_escalate_to_handoff(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "Escalate this to an agent")
        assert result.agent_type == AgentType.HANDOFF

    def test_routes_default_to_sales(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "Hello there")
        assert result.agent_type == AgentType.SALES
        assert result.reason == "default fallback to sales"

    def test_handoff_takes_priority_over_sales(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "Buy now and talk to human")
        assert result.agent_type == AgentType.HANDOFF

    def test_router_result_has_required_fields(self) -> None:
        state = self._make_state()
        result = self.router.route(state, "help")
        assert hasattr(result, "agent_type")
        assert hasattr(result, "confidence")
        assert hasattr(result, "reason")
        assert 0 <= result.confidence <= 1

    def test_routes_llm_supervisor_hook_exists(self) -> None:
        state = self._make_state()
        result = self.router.route_with_llm_supervisor(state, "help")
        assert result.agent_type == AgentType.SUPPORT
