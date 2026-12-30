"""Seed initial per-tenant channel settings (web, whatsapp, instagram...)."""

from __future__ import annotations

from collections.abc import Sequence

from salesagent.core.config import settings
from salesagent.core.models import ChannelSetting
from salesagent.core.tenancy import get_tenant_context as _tenant_ctx

DEFAULT_CHANNELS: Sequence[tuple[str, bool]] = [
    ("web", True),
    ("whatsapp", True),
    ("instagram", True),
    ("messenger", False),
    ("email", False),
]


async def seed_channel_settings() -> None:
    """Insert default channel settings for the default tenant if missing."""
    _tenant_ctx(settings.default_tenant_id)
    from salesagent.core.db import async_session_maker

    async with async_session_maker() as session:
        result = await session.execute(select(ChannelSetting))
        existing = {row.channel for row in result.scalars().all()}
        for channel, enabled in DEFAULT_CHANNELS:
            if channel not in existing:
                session.add(ChannelSetting(channel=channel, enabled=enabled))
        await session.commit()
