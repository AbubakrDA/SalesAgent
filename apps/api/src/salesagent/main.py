"""FastAPI application entry point.

Creates the FastAPI app with core middleware, routers, and the /health endpoint.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from salesagent.api.routers.analytics import router as analytics_router
from salesagent.api.routers.auth import router as auth_router
from salesagent.api.routers.channels import router as channels_router
from salesagent.api.routers.conversations import router as conversations_router
from salesagent.api.routers.health import router as health_router
from salesagent.core.config import settings
from salesagent.core.logging import configure_logging
from salesagent.core.tenant_isolation import install_tenant_isolation
from salesagent.core.tracing import init_tracing

configure_logging(level=20 if settings.app_debug else 30, json_logs=not settings.app_debug)
init_tracing()

# Install tenant isolation (idempotent) - registers SQLAlchemy event listeners
install_tenant_isolation()

app = FastAPI(
    title="SalesAgent API",
    description="Multi-tenant, multi-agent AI sales platform",
    version="0.1.0",
    debug=settings.app_debug,
)

app.include_router(health_router, prefix="", tags=["health"])
app.include_router(auth_router, prefix="", tags=["auth"])
app.include_router(conversations_router, prefix="", tags=["conversations"])
app.include_router(channels_router, prefix="", tags=["channels"])
app.include_router(analytics_router, prefix="", tags=["analytics"])


@asynccontextmanager
async def lifespan(_: object) -> AsyncIterator[None]:
    """Create tables (local mode) before serving requests."""
    from salesagent.core.db import init_db

    await init_db()
    yield


app.router.lifespan_context = lifespan


if settings.app_debug:
    @app.get("/debug/settings", tags=["debug"])
    async def debug_settings() -> dict[str, str]:
        """Return non-sensitive settings for debugging."""
        return {
            "app_env": settings.app_env,
            "app_debug": str(settings.app_debug),
            "otel_service_name": settings.otel_service_name,
        }
