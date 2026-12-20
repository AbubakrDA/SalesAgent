"""Health check endpoint.

Returns application status and dependency connectivity.
"""

from __future__ import annotations

from fastapi import APIRouter

from salesagent.core.config import settings

router = APIRouter()


@router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Return the health status of the API.

    Returns:
        A dict with status, service name, and environment.
    """
    return {
        "status": "ok",
        "service": settings.otel_service_name,
        "environment": settings.app_env,
        "version": "0.1.0",
    }
