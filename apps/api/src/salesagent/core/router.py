"""AgentRouter interface - rule-based routing with LLM supervisor hook.

Protocol: route(message) -> AgentType

Rule-based first (pattern matching, intent detection).
LLM supervisor hook point for M2.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from salesagent.core.state import ConversationState


class AgentType(StrEnum):
    """Available agent types."""

    SALES = "sales"
    SUPPORT = "support"
    ORDER = "order"
    HANDOFF = "handoff"
    ROUTER = "router"


class RouterResult:
    """Result of routing a message to an agent."""

    def __init__(self, agent_type: AgentType, confidence: float = 1.0, reason: str = "") -> None:
        self.agent_type = agent_type
        self.confidence = confidence
        self.reason = reason


@runtime_checkable
class AgentRouter(Protocol):
    """Router protocol - route a message to the appropriate agent type."""

    def route(self, state: ConversationState, message: str) -> RouterResult:
        """Route a message to an agent based on the conversation state and message content."""
        ...


class RuleBasedRouter:
    """Rule-based router using pattern matching and intent detection.

    Routes:
    - Sales: buy, price, product, catalog, cart, checkout, purchase
    - Support: help, refund, return, problem, issue, broken, kb, policy
    - Order: order status, tracking, delivery, my order
    - Handoff: human, agent, talk to person, escalate
    """

    _sales_patterns = (
        "buy",
        "price",
        "product",
        "catalog",
        "cart",
        "checkout",
        "purchase",
        "cost",
        "egp",
        "usd",
        "variant",
        "in stock",
    )
    _support_patterns = (
        "help",
        "refund",
        "return",
        "problem",
        "issue",
        "broken",
        "kb",
        "knowledge",
        "policy",
        "faq",
        "support",
    )
    _order_patterns = (
        "order status",
        "track",
        "tracking",
        "delivery",
        "my order",
        "order number",
        "where is my order",
    )
    _handoff_patterns = (
        "human",
        "talk to person",
        "real person",
        "escalate",
        "handoff",
        "agent",
        "representative",
    )

    def route(self, state: ConversationState, message: str) -> RouterResult:
        """Route a message using rule-based pattern matching."""
        text = message.lower().strip()

        # Check handoff first (highest priority - user wants human)
        if any(p in text for p in self._handoff_patterns):
            return RouterResult(
                AgentType.HANDOFF, confidence=0.9, reason="handoff keyword detected"
            )

        # Check support-related
        if any(p in text for p in self._support_patterns):
            return RouterResult(
                AgentType.SUPPORT, confidence=0.8, reason="support keyword detected"
            )

        # Check order-related
        if any(p in text for p in self._order_patterns):
            return RouterResult(AgentType.ORDER, confidence=0.85, reason="order keyword detected")

        # Check sales-related
        if any(p in text for p in self._sales_patterns):
            return RouterResult(AgentType.SALES, confidence=0.8, reason="sales keyword detected")

        # Default to sales for general inquiries
        return RouterResult(AgentType.SALES, confidence=0.5, reason="default fallback to sales")

    # Hook point for M2: LLM supervisor
    def route_with_llm_supervisor(self, state: ConversationState, message: str) -> RouterResult:
        """LLM-supervised routing hook (M2).

        Currently delegates to rule-based routing. In M2, this will
        call a fast LLM to determine routing when rules are ambiguous.
        """
        return self.route(state, message)
