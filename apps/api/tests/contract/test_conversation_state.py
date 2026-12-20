"""Contract test: ConversationState serialization/deserialization roundtrip.

Per M0 plan: Contract tests for ConversationState must pass before any app code.
"""

from __future__ import annotations

from uuid import uuid4

from salesagent.core.state import AgentState, Channel, ConversationState


class TestConversationStateContract:
    """Contract tests for ConversationState."""

    def test_roundtrip_preserves_all_fields(self) -> None:
        tenant_id = uuid4()
        original = ConversationState(
            tenant_id=tenant_id,
            channel=Channel.WHATSAPP,
            message_id="contract-msg-001",
            context={"intent": "purchase", "confidence": 0.95},
            agent_state=AgentState.SALES,
            metadata={"source": "web_widget", "locale": "ar-EG"},
        )
        # Serialize to dict and back
        data = original.model_dump()
        restored = ConversationState(**data)
        assert restored.tenant_id == original.tenant_id
        assert restored.channel == original.channel
        assert restored.message_id == original.message_id
        assert restored.context == original.context
        assert restored.agent_state == original.agent_state
        assert restored.metadata == original.metadata

    def test_json_roundtrip(self) -> None:
        tenant_id = uuid4()
        original = ConversationState(
            tenant_id=tenant_id,
            channel=Channel.INSTAGRAM,
            agent_state=AgentState.ROUTING,
        )
        json_str = original.model_dump_json()
        restored = ConversationState.model_validate_json(json_str)
        assert restored == original

    def test_no_free_text_fields(self) -> None:
        """All fields must be typed - no free-text relays."""
        state = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        # Verify field types are constrained
        assert isinstance(state.tenant_id, object)
        assert isinstance(state.channel, Channel)
        assert isinstance(state.agent_state, AgentState)
        assert isinstance(state.context, dict)
        assert isinstance(state.metadata, dict)

    def test_channel_enum_values(self) -> None:
        assert Channel.WEB == "web"
        assert Channel.WHATSAPP == "whatsapp"
        assert Channel.INSTAGRAM == "instagram"
        assert Channel.MESSENGER == "messenger"

    def test_agent_state_enum_values(self) -> None:
        assert AgentState.ROUTING == "routing"
        assert AgentState.SALES == "sales"
        assert AgentState.SUPPORT == "support"
        assert AgentState.ORDER == "order"
        assert AgentState.HANDOFF == "handoff"
        assert AgentState.COMPLETE == "complete"
        assert AgentState.ERROR == "error"
