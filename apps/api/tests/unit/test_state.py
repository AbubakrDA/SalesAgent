"""Test ConversationState contract - red tests first (TDD).

Tests Pydantic model serialization/deserialization roundtrip
and tenant isolation. Per AGENTS.md: this is the shared contract
between all agents.
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from salesagent.core.state import AgentState, Channel, ConversationState


class TestConversationStateCreation:
    """Test ConversationState creation with required fields."""

    def test_create_with_required_fields(self) -> None:
        state = ConversationState(
            tenant_id=uuid4(),
            channel=Channel.WEB,
        )
        assert isinstance(state.tenant_id, UUID)
        assert state.channel == Channel.WEB
        assert state.message_id != ""
        assert state.context == {}
        assert state.agent_state == AgentState.ROUTING
        assert state.metadata == {}

    def test_create_with_all_fields(self) -> None:
        tenant_id = uuid4()
        state = ConversationState(
            tenant_id=tenant_id,
            channel=Channel.WHATSAPP,
            message_id="msg-123",
            context={"key": "value"},
            agent_state=AgentState.SALES,
            metadata={"source": "api"},
        )
        assert state.tenant_id == tenant_id
        assert state.channel == Channel.WHATSAPP
        assert state.message_id == "msg-123"
        assert state.context == {"key": "value"}
        assert state.agent_state == AgentState.SALES
        assert state.metadata == {"source": "api"}

    def test_message_id_auto_generated(self) -> None:
        state1 = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        state2 = ConversationState(tenant_id=uuid4(), channel=Channel.WEB)
        assert state1.message_id != state2.message_id


class TestConversationStateSerialization:
    """Test model serialization/deserialization roundtrip."""

    def test_model_dump_roundtrip(self) -> None:
        tenant_id = uuid4()
        original = ConversationState(
            tenant_id=tenant_id,
            channel=Channel.INSTAGRAM,
            message_id="msg-456",
            context={"foo": "bar"},
            agent_state=AgentState.SUPPORT,
        )
        data = original.model_dump()
        restored = ConversationState(**data)
        assert restored == original

    def test_model_json_roundtrip(self) -> None:
        tenant_id = uuid4()
        original = ConversationState(
            tenant_id=tenant_id,
            channel=Channel.MESSENGER,
            agent_state=AgentState.ORDER,
        )
        json_str = original.model_dump_json()
        restored = ConversationState.model_validate_json(json_str)
        assert restored == original

    def test_serialization_preserves_tenant_id(self) -> None:
        tenant_id = uuid4()
        state = ConversationState(tenant_id=tenant_id, channel=Channel.WEB)
        data = state.model_dump()
        assert str(data["tenant_id"]) == str(tenant_id)


class TestConversationStateTenantIsolation:
    """Test tenant isolation in ConversationState."""

    def test_different_tenants_have_different_ids(self) -> None:
        tenant_a = uuid4()
        tenant_b = uuid4()
        assert tenant_a != tenant_b

        state_a = ConversationState(tenant_id=tenant_a, channel=Channel.WEB)
        state_b = ConversationState(tenant_id=tenant_b, channel=Channel.WEB)
        assert state_a.tenant_id != state_b.tenant_id

    def test_model_copy_tenant_isolated(self) -> None:
        tenant_a = uuid4()
        tenant_b = uuid4()
        original = ConversationState(tenant_id=tenant_a, channel=Channel.WEB)
        copied = original.model_copy_tenant_isolated(tenant_b)
        assert copied.tenant_id == tenant_b
        assert original.tenant_id == tenant_a
        assert copied.message_id == original.message_id


class TestConversationStateValidation:
    """Test ConversationState field validation."""

    def test_invalid_channel_raises(self) -> None:
        with pytest.raises(ValidationError):
            ConversationState(tenant_id=uuid4(), channel="invalid_channel")  # type: ignore[arg-type]

    def test_missing_tenant_id_raises(self) -> None:
        with pytest.raises(ValidationError):
            ConversationState(channel=Channel.WEB)  # type: ignore[call-arg]

    def test_invalid_agent_state_raises(self) -> None:
        with pytest.raises(ValidationError):
            ConversationState(tenant_id=uuid4(), channel=Channel.WEB, agent_state="invalid")  # type: ignore[arg-type]
