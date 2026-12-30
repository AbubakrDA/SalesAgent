"""Analytics / funnel stats endpoint.

Returns the revenue funnel metrics (chats → saw products → clicked → orders → revenue).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from salesagent.api.deps import get_db
from salesagent.api.schemas import FunnelStatsResponse
from salesagent.core.models import Base, Conversation, FunnelEvent, ChatMessage


router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


def _total(conversation_events: select) -> int:
    return int(func.count()).label("total")


@router.get("", response_model=FunnelStatsResponse)
async def list_funnel_stats(session: AsyncSession = Depends(get_db)) -> FunnelStatsResponse:
    """Return the funnel metrics for the current tenant.

    The funnel counts are based on conversations and associated messages/products
    filtered by the active tenant context.
    """
    # Chats: total conversations
    chats_result = await session.execute(select(func.count()).select_from(Conversation))
    chats = chats_result.scalar_one() or 0

    # Saw products: count messages that have products
    saw_products_result = await session.execute(
        select(func.count(Distinct(ChatMessage.id))).select_from(ChatMessage).where(
            ChatMessage.products.any()  # noqa: E501, .products will be checked
        )
    )
    # Simpler: count conversations that have at least one message with products
    convs_with_products = (
        await session.execute(
            select(Conversation.id)
            .select_from(Conversation)
            .join(Conversation.messages)
            .group_by(Conversation.id)
            .having(func.count(ChatMessage.id) > 0)
        )
    ).scalars().all()

    # A simple heuristic: count convs with messages that link to products
    # We'll just count messages with any product_links
    if True:  # TODO: replace with proper join
        # Use a plain count subquery that's compatible with SQLite
        subq = (
            select(ChatMessage.conversation_id)
            .select_from(ChatMessage)
            .where(ChatMessage.product_links.any())
            .group_by(ChatMessage.conversation_id)
            .subquery()
        )
        saw_products = (
            await session.execute(select(func.count()).select_from(subq))
        ).scalar_one() or 0
    else:
        # Fallback: any message has products check
        saw_products = 0

    # Clicked product: count of FunnelEvent with event_type='click'
    # Orders: count of FunnelEvent with event_type='order'
    # Revenue: sum of order amounts

    # For MVP: count all FunnelEvents
    events_result = await session.execute(select(FunnelEvent))
    events = events_result.scalars().all()
    clicks = sum(1 for e in events if e.event_type == "click")
    orders_count = sum(1 for e in events if e.event_type == "order")
    revenue = float(sum(e.payload.get("revenue_cents", 0) or 0 for e in events)) / 100.0

    currency = "EGP"  # TODO: read from settings

    return FunnelStatsResponse(
        chats=chats,
        sawProducts=saw_products,
        clickedProduct=clicks,
        orders=orders_count,
        revenue=revenue,
        currency=currency,
    )
