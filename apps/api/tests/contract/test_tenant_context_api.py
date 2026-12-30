"""Contract tests: per-request tenant context dependency.

The tenant context MUST come from the authenticated principal (JWT claim),
never from client body or headers. Requests without a valid tenant are
rejected (401/403) and never reach the data layer. Concurrent requests must
not leak tenant context into each other (contextvars are per task).
"""
from __future__ import annotations

import asyncio
import base64
import json

import httpx
import pytest
from fastapi import Depends, FastAPI

from salesagent.api.deps import tenant_context
from salesagent.core.tenancy import get_tenant_context

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


def _b64(segment: str) -> str:
    return base64.urlsafe_b64encode(segment.encode()).decode().rstrip("=")


def make_token(tenant_id: str | None) -> str:
    """Build an unsigned JWT-shaped token with a tenant_id claim (stub-compatible)."""
    header = _b64(json.dumps({"alg": "none", "typ": "JWT"}))
    payload = _b64(json.dumps({"sub": "user-1", "tenant_id": tenant_id}))
    signature = _b64("stub-signature")
    return f"{header}.{payload}.{signature}"


@pytest.fixture
def app() -> FastAPI:
    """Test app: /me reports the request's tenant context; reached_db tracks data access."""
    test_app = FastAPI()
    reached_db: list[str] = []

    @test_app.get("/me")
    async def me(tenant: str = Depends(tenant_context)):
        # Simulate reaching the data layer; only possible with a valid tenant context.
        reached_db.append(tenant)
        return {"tenant": tenant, "context": get_tenant_context()}

    @test_app.post("/message")
    async def message(body: dict, tenant: str = Depends(tenant_context)):
        reached_db.append(tenant)
        return {"tenant": tenant, "echo_tenant_id": body.get("tenant_id")}

    test_app.state.reached_db = reached_db
    return test_app


class TestTenantContextApi:
    def test_request_without_token_rejected_never_reaches_db(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        resp = client.get("/me")
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_garbage_token_rejected(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        resp = client.get("/me", headers={"Authorization": "Bearer not.a.jwt"})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_token_without_tenant_claim_rejected(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        token = make_token(None)
        resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_tenant_a_sees_only_own_context(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        resp = client.get("/me", headers={"Authorization": f"Bearer {make_token(TENANT_A)}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["tenant"] == TENANT_A
        assert data["context"] == TENANT_A

    def test_client_tenant_header_never_trusted(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        # Valid token for A plus a forged X-Tenant-Id for B: A wins, B is ignored.
        resp = client.get(
            "/me",
            headers={
                "Authorization": f"Bearer {make_token(TENANT_A)}",
                "X-Tenant-Id": TENANT_B,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["tenant"] == TENANT_A
        # Forged header without a valid token is still rejected.
        resp = client.get("/me", headers={"X-Tenant-Id": TENANT_B})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == [TENANT_A]

    def test_client_body_tenant_never_trusted(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        # Body claims tenant B, but the verified token says tenant A.
        resp = client.post(
            "/message",
            headers={"Authorization": f"Bearer {make_token(TENANT_A)}"},
            json={"tenant_id": TENANT_B, "text": "hello"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["tenant"] == TENANT_A

    def test_context_cleared_after_request(self, app) -> None:
        client = httpx.Client(app=app, base_url="http://test")
        client.get("/me", headers={"Authorization": f"Bearer {make_token(TENANT_A)}"})
        # After the request completes the context must not linger in this task.
        assert get_tenant_context() is None

    async def test_concurrent_requests_do_not_leak_tenants(self, app) -> None:
        transport = httpx.ASGITransport(app=app)

        async def call(tenant: str) -> str:
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get(
                    "/me", headers={"Authorization": f"Bearer {make_token(tenant)}"}
                )
                return resp.json()["tenant"]

        results = await asyncio.gather(
            call(TENANT_A),
            call(TENANT_B),
            call(TENANT_A),
            call(TENANT_B),
        )
        assert results == [TENANT_A, TENANT_B, TENANT_A, TENANT_B]
        assert app.state.reached_db == [TENANT_A, TENANT_B, TENANT_A, TENANT_B]
