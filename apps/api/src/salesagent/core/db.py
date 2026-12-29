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

# Create the engine using the effective settings URL
engine = create_async_engine(
    settings.effective_database_url,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    echo=settings.app_debug,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

def get_session() -> AsyncSession:
    """Create a new async session."""
    return async_session_maker()