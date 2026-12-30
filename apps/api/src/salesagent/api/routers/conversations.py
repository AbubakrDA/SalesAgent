"""Conversations endpoints: CRUD for customer conversations.

The response payloads use camelCase JSON fields matching the React frontend
and widget contracts. All ORM queries automatically filter by the active
tenant context via the SQLAlchemy event listeners installed in
install_tenant_isolation().
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from salesagent.api.deps import get_db, tenant_context
from salesagent.api.schemas import ConversationResponse
from salesagent.api.serializers import conversation_to_response
from salesagent.core.models import ChatMessage, Conversation, MessageProduct


router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(
    tenant: str = Depends(tenant_context),
    session: AsyncSession = Depends(get_db),
) -> list[ConversationResponse]:
    """List all conversations for the current tenant, newest first."""
    stmt = (
        select(Conversation)
        .options(
            selectinload(Conversation.messages)
            .selectinload(ChatMessage.product_links)
            .selectinload(MessageProduct.product)
        )
        .order_by(Conversation.updated_at.desc())
    )
    result = await session.execute(stmt)
    conversations = result.scalars().unique().all()
    return [conversation_to_response(c) for c in conversations]
