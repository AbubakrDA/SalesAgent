"""Pydantic response schemas for the M1 API.

Field names use the camelCase JSON contract shared by the React frontend
and the widget (see packages/api-types). FastAPI serializes these field
names directly into the JSON responses.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str


class ChannelSettingResponse(BaseModel):
    channel: str
    enabled: bool


class ProductVariantResponse(BaseModel):
    id: str
    label: str


class ProductResponse(BaseModel):
    id: str
    name: str
    price: float
    compareAtPrice: Optional[float] = None
    currency: str
    imageUrl: Optional[str] = None
    variants: list[ProductVariantResponse] = []
    checkoutUrl: str


class ChatMessageResponse(BaseModel):
    id: str
    role: str
    text: str
    createdAt: str
    products: list[ProductResponse] = []


class ConversationResponse(BaseModel):
    id: str
    channel: str
    customerName: str
    status: str
    lastMessageAt: str
    messages: list[ChatMessageResponse] = []


class FunnelStatsResponse(BaseModel):
    chats: int
    sawProducts: int
    clickedProduct: int
    orders: int
    revenue: float
    currency: str
