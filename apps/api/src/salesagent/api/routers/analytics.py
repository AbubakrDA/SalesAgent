"""Analytics / funnel stats endpoint.

Returns the revenue funnel metrics (chats → saw products → clicked → orders → revenue).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from salesagent.api.deps import get_db, tenant_context
from salesagent.api.schemas import FunnelStatsResponse
from salesagent.core.models import ChatMessage, Conversation, FunnelEvent

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/funnel", response_model=FunnelStatsResponse)
async def get_funnel_stats(
    tenant: str = Depends(tenant_context),
    session: AsyncSession = Depends(get_db),
) -> FunnelStatsResponse:
    """Return the funnel metrics for the current tenant.

    chats       = number of conversations visible to the tenant
    sawProducts = number of distinct conversations with at least one message
                   that has at least one attached product
    clickedProduct = number of FunnelEvent rows with event_type 'click'
    orders      = number of FunnelEvent rows with event_type 'order'
    revenue     = sum of payload revenue_cents over order events (major units)
    """
    conv_stmt = select(Conversation).options(
        selectinload(Conversation.messages).selectinload(ChatMessage.product_links)
    )
    convs = (await session.execute(conv_stmt)).scalars().all()
    chats = len(convs)

    saw_conversations = set()
    for c in convs:
        for m in c.messages or []:
            if m.product_links:
                saw_conversations.add(c.id)
    saw_products = len(saw_conversations)

    events = (await session.execute(select(FunnelEvent))).scalars().all()
    clicks = sum(1 for e in events if e.event_type == "click")
    orders = sum(1 for e in events if e.event_type == "order")
    revenue_cents = sum(
        int((e.payload or {}).get("revenue_cents", 0) or 0)
        for e in events if e.event_type == "order"
    )

    return FunnelStatsResponse(
        chats=chats,
        sawProducts=saw_products,
        clickedProduct=clicks,
        orders=orders,
        revenue=revenue_cents / 100.0,
        currency="EGP",
    )
