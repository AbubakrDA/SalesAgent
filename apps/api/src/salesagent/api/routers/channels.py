"""Channel settings endpoints: list and toggle per-channel enablement.

Each tenant manages its own channel settings. The frontend toggles channels
(web, whatsapp, instagram, messenger, email) via these endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from salesagent.api.deps import get_db, tenant_context
from salesagent.api.schemas import ChannelSettingResponse
from salesagent.core.models import ChannelSetting


router = APIRouter(prefix="/api/v1/channels", tags=["channels"])


class ChannelUpdateRequest(BaseModel):
    enabled: bool


@router.get("", response_model=list[ChannelSettingResponse])
async def list_channels(
    tenant: str = Depends(tenant_context),
    session: AsyncSession = Depends(get_db),
) -> list[ChannelSettingResponse]:
    """List all channel settings for the current tenant."""
    stmt = select(ChannelSetting).order_by(ChannelSetting.channel)
    result = await session.execute(stmt)
    channels = result.scalars().all()
    return [ChannelSettingResponse(channel=c.channel, enabled=c.enabled) for c in channels]


@router.put("/{channel}", response_model=ChannelSettingResponse)
async def set_channel(
    body: ChannelUpdateRequest,
    channel: str = Path(pattern="^(web|whatsapp|instagram|messenger|email)$"),
    tenant: str = Depends(tenant_context),
    session: AsyncSession = Depends(get_db),
) -> ChannelSettingResponse:
    """Enable or disable a channel for the current tenant (upsert)."""
    stmt = select(ChannelSetting).where(ChannelSetting.channel == channel)
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.enabled = body.enabled
        await session.flush()
        await session.commit()
        return ChannelSettingResponse(channel=existing.channel, enabled=existing.enabled)
    new_setting = ChannelSetting(channel=channel, enabled=body.enabled)
    session.add(new_setting)
    await session.flush()
    await session.commit()
    return ChannelSettingResponse(channel=new_setting.channel, enabled=new_setting.enabled)
