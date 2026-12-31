"""Per-request tenant context dependency.

Derives tenant_id ONLY from the signature-verified JWT principal claim.
The tenant id from client body or headers is NEVER trusted.

JWT verification is a documented stub until the auth service lands (M2):
it uses the project ``SECRET_KEY`` with PyJWT HS256 and rejects alg=none,
forged, expired, and invalid tokens.  When the auth service lands, swap
this out for a real verifier that pulls signing keys from a secret manager.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

import jwt  # PyJWT
from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from salesagent.core.config import get_settings
from salesagent.core.db import async_session_maker
from salesagent.core.tenancy import clear_tenant_context, parse_tenant_id, set_tenant_context

settings = get_settings()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session per request; the session closes after the request."""
    async with async_session_maker() as session:
        yield session


def _decode_verified_token(request: Request) -> dict[str, Any] | None:
    """Verify the Bearer JWT signature and decode its claims.

    Rejects:
      - missing / malformed Authorization header
      - malformed or forged tokens
      - alg=none (PyJWT enforces HS256 only)
      - expired tokens (require_exp)
    Returns the decoded payload dict, or None if verification fails.
    """
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            options={"require_exp": True},
        )
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        # Covers: bad signature, alg=none, wrong key, malformed JWT, etc.
        return None
    return payload if isinstance(payload, dict) else None


async def tenant_context(request: Request) -> AsyncGenerator[str, None]:
    """FastAPI dependency: set tenant context for the request.

    - Derives tenant_id ONLY from the signature-verified JWT principal.
    - No tenant / invalid tenant -> 403, handler never runs (never reaches DB).
    - Client-supplied tenant ids (body, headers) are never trusted.
    - Context is cleared after the request (fail-safe cleanup).
    """
    payload = _decode_verified_token(request)
    if payload is None:
        raise HTTPException(status_code=403, detail="Missing or invalid credentials")
    tenant = parse_tenant_id(payload.get("tenant_id"))
    if tenant is None:
        raise HTTPException(status_code=403, detail="No valid tenant in token")
    set_tenant_context(tenant)
    try:
        yield tenant
    finally:
        clear_tenant_context()
