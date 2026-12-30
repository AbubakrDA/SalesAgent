"""Seed initial per-tenant channel settings (web, whatsapp, instagram...)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select

from salesagent.core.db import async_session_maker
from salesagent.core.models import ChannelSetting

DEFAULT_CHANNELS: Sequence[tuple[str, bool]] = [
    ("web", True),
    ("whatsapp", True),
    ("instagram", True),
    ("messenger", False),
    ("email", False),
]


async def seed_channel_settings(session=None, tenant_id=None) -> None:
    """Insert default channel settings for a tenant if they don't exist yet."""
    session_factory = session.__class__ if session else None
    use_session = session if session is not None else None

    if use_session is None:
        use_session = async_session_maker()

    _use_own = session is None

    try:
        if use_session is not None:
            result = await use_session.execute(select(ChannelSetting))
            existing_channels = {row.channel for row in result.scalars().all()}
            to_insert = [
                ChannelSetting(channel=ch, enabled=en)
                for ch, en in DEFAULT_CHANNELS
                if ch not in existing_channels
            ]
            if to_insert:
                use_session.add_all(to_insert)
                await use_session.commit()
    finally:
        if _use_own:
            await use_session.close()
