"""Database session and engine management.

Provides SQLAlchemy async engine/session factory wired to the
application settings. Tenant isolation is enforced via the
TenantMixin in tenancy.py.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from salesagent.core.config import settings
from salesagent.core.tenancy import Base

# Create the engine using the effective settings URL
engine = create_async_engine(
    settings.effective_database_url,
    echo=settings.app_debug,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Create all tables defined on Base.metadata (idempotent)."""
    # Import models so every table is registered on Base.metadata.
    from salesagent.core import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed default channel settings for the default tenant (if any).
    from salesagent.core.seed import seed_channel_settings

    async with async_session_maker() as session:
        await seed_channel_settings(session)


def get_session() -> AsyncSession:
    """Create a new async session."""
    return async_session_maker()
