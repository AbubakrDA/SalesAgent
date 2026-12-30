"""Channel settings endpoints: list and toggle per-channel enablement.

Each tenant manages its own channel settings. The frontend toggles channels
(web, whatsapp, instagram, messenger, email) via these endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select

from salesagent.api.deps import get_db
from salesagent.api.schemas import ChannelSettingResponse
from salesagent.core.models import Base, ChannelSetting


router = APIRouter(prefix="/api/v1/channels", tags=["channels"])


@router.get("", response_model=list[ChannelSettingResponse])
async def list_channels(session: AsyncSession = Depends(get_db)) -> list[ChannelSettingResponse]:
    """List all channel settings for the current tenant."""
    stmt = select(ChannelSetting).order_by(ChannelSetting.channel)
    result = await session.execute(stmt)
    channels = result.scalars().all()
    return [ChannelSettingResponse(channel=c.channel, enabled=c.enabled) for c in channels]


@router.put("/{channel}", response_model=ChannelSettingResponse)
async def set_channel(
    channel: str = Path(pattern="^(web|whatsapp|instagram|messenger|email)$"),
    enabled: bool = True,
    session: AsyncSession = Depends(get_db),
) -> ChannelSettingResponse:
    """Enable or disable a channel for the current tenant (upsert)."""
    stmt = select(ChannelSetting).where(ChannelSetting.channel == channel)
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.enabled = enabled
        await session.flush()
        return ChannelSettingResponse(channel=existing.channel, enabled=existing.enabled)
    # Create new channel setting (defaults to enabled as per parameter)
    new_setting = ChannelSetting(channel=channel, enabled=enabled)
    session.add(new_setting)
    await session.flush()
    return ChannelSettingResponse(channel=new_setting.channel, enabled=new_setting.enabled)
