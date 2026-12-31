"""Seed initial per-tenant channel settings (web, whatsapp, instagram...)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from salesagent.core.config import settings
from salesagent.core.models import ChannelSetting
from salesagent.core.tenancy import set_tenant_context as _set_tenant_ctx

DEFAULT_CHANNELS: Sequence[tuple[str, bool]] = [
    ("web", True),
    ("whatsapp", True),
    ("instagram", True),
    ("messenger", False),
    ("email", False),
]


async def seed_channel_settings(session: AsyncSession) -> None:
    """Insert default channel settings for the default tenant if missing.

    *session* is the async SQLAlchemy session (always provided by the caller).
    """
    _set_tenant_ctx(settings.default_tenant_id)
    result = await session.execute(select(ChannelSetting))
    existing = {row.channel for row in result.scalars().all()}
    for channel, enabled in DEFAULT_CHANNELS:
        if channel not in existing:
            session.add(ChannelSetting(channel=channel, enabled=enabled))
    await session.commit()