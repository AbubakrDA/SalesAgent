"""Per-request tenant context dependency.

Derives tenant_id from the authenticated principal (JWT claim).
The tenant id from client body or headers is NEVER trusted.

NOTE: token verification is a documented stub until the auth service
lands (M2).  Real signature verification replaces this stub.
"""
from __future__ import annotations

import base64
import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import HTTPException, Request

from salesagent.core.tenancy import clear_tenant_context, parse_tenant_id, set_tenant_context

_JWT_TOKEN_PARTS = 3


def _decode_verified_token(request: Request) -> dict[str, Any] | None:
    """STUB: decode the Bearer token payload without signature verification.

    In production the gateway verifies the JWT signature; this stub only
    parses the payload so M0 can wire per-request tenant context. Replace
    with a real verifier (jose / pyjwt + JWKS) when the auth service lands.
    """
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    token = auth[7:].strip()
    parts = token.split(".")
    if len(parts) != _JWT_TOKEN_PARTS:
        return None
    payload_b64 = parts[1]
    payload_b64 += "=" * (-len(payload_b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


async def tenant_context(request: Request) -> AsyncGenerator[str, None]:
    """FastAPI dependency: set tenant context for the request.

    - Derives tenant_id ONLY from the verified principal (JWT claim).
    - No tenant / invalid tenant -> 403, handler never runs (never reaches the DB).
    - Client-supplied tenant ids (body, headers) are never trusted.
    - Context is cleared after the request (fail-safe cleanup).
    """
    claims = _decode_verified_token(request)
    if claims is None:
        raise HTTPException(status_code=403, detail="Missing or invalid credentials")
    tenant = parse_tenant_id(claims.get("tenant_id"))
    if tenant is None:
        raise HTTPException(status_code=403, detail="No valid tenant in token")
    set_tenant_context(tenant)
    try:
        yield tenant
    finally:
        clear_tenant_context()
