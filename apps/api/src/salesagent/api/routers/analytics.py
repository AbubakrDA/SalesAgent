"""Analytics / funnel stats endpoint.

Returns the revenue funnel metrics (chats → saw products → clicked → orders → revenue).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from salesagent.api.deps import get_db
from salesagent.api.schemas import FunnelStatsResponse
from salesagent.core.models import ChatMessage, Conversation, FunnelEvent, MessageProduct


router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/funnel", response_model=FunnelStatsResponse)
async def get_funnel_stats(session: AsyncSession = Depends(get_db)) -> FunnelStatsResponse:
    """Return the funnel metrics for the current tenant.

    chats       = conversations visible to this tenant
    sawProducts = conversations where an agent message showed at least one product
    clickedProduct = FunnelEvent(event_type="click")
    orders      = FunnelEvent(event_type="order")
    revenue     = sum of payload revenue_cents for order events (major units at the boundary)
    """
    chats = (await session.execute(select(func.count()).select_from(Conversation))).scalar_one() or 0

    saw_stmt = (
        select(func.count(func.distinct(ChatMessage.conversation_id)))
        .select_from(MessageProduct)
        .join(ChatMessage, ChatMessage.id == MessageProduct.message_id)
    )
    saw_products = (await session.execute(saw_stmt)).scalar_one() or 0

    events = (await session.execute(select(FunnelEvent))).scalars().all()
    clicks = sum(1 for e in events if e.event_type == "click")
    orders = sum(1 for e in events if e.event_type == "order")
    revenue_cents = sum(int((e.payload or {}).get("revenue_cents", 0) or 0) for e in events)

    return FunnelStatsResponse(
        chats=chats,
        sawProducts=saw_products,
        clickedProduct=clicks,
        orders=orders,
        revenue=revenue_cents / 100.0,
        currency="EGP",
    )
