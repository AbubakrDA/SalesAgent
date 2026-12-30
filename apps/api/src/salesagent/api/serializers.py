"""Model-to-response serializers for the M1 API.

Converts ORM models (conversation, message, product) into the shared JSON
contract (camelCase field names) used by the React frontend and widget.
"""

from __future__ import annotations

from salesagent.api.schemas import (
    ChatMessageResponse,
    ConversationResponse,
    ProductResponse,
    ProductVariantResponse,
)
from salesagent.core.models import ChatMessage, Conversation, Product


def product_to_response(product: Product) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        name=product.name,
        price=product.price_cents / 100.0,
        compareAtPrice=(
            product.compare_at_price_cents / 100.0
            if product.compare_at_price_cents is not None
            else None
        ),
        currency=product.currency,
        imageUrl=product.image_url,
        variants=[
            ProductVariantResponse(id=v.id, label=v.label) for v in (product.variants or [])
        ],
        checkoutUrl=product.checkout_url,
    )


def message_to_response(message: ChatMessage) -> ChatMessageResponse:
    products = [product_to_response(link.product) for link in (message.product_links or [])]
    return ChatMessageResponse(
        id=message.id,
        role=message.role,
        text=message.text,
        createdAt=message.created_at.isoformat(),
        products=products,
    )


def conversation_to_response(conversation: Conversation) -> ConversationResponse:
    messages = [message_to_response(m) for m in (conversation.messages or [])]
    last = max((m.created_at for m in (conversation.messages or [])), default=conversation.updated_at)
    return ConversationResponse(
        id=conversation.id,
        channel=conversation.channel,
        customerName=conversation.customer_name,
        status=conversation.status,
        lastMessageAt=last.isoformat(),
        messages=messages,
    )
