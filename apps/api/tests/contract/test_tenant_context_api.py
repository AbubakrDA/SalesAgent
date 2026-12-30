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
from fastapi.testclient import TestClient

from salesagent.api.deps import tenant_context
from salesagent.core.tenancy import get_tenant_context

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


def _b64(segment: str) -> str:
    return base64.urlsafe_b64encode(segment.encode()).decode().rstrip("=")


def make_token(tenant_id: str | None) -> str:
    """Build an unsigned JWT-shaped token with a tenant_id claim (stub-compatible)."""
    def enc(d: dict | str) -> str:
        raw = json.dumps(d) if isinstance(d, dict) else d
        if isinstance(raw, str):
            raw = raw.encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    header = enc({"alg": "none", "typ": "JWT"})
    payload = enc({"sub": "user-1", "tenant_id": tenant_id})
    signature = enc("stub-signature")
    return f"{header}.{payload}.{signature}"


@pytest.fixture
def app() -> FastAPI:
    """Test app: /me reports the request's tenant context; reached_db tracks data access."""
    test_app = FastAPI()
    reached_db: list[str] = []

    @test_app.get("/me")
    async def me(tenant: str = Depends(tenant_context)):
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
        client = TestClient(app)
        resp = client.get("/me")
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_garbage_token_rejected(self, app) -> None:
        client = TestClient(app)
        resp = client.get("/me", headers={"Authorization": "Bearer not.a.jwt"})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_token_without_tenant_claim_rejected(self, app) -> None:
        client = TestClient(app)
        token = make_token(None)
        resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == []

    def test_tenant_a_sees_only_own_context(self, app) -> None:
        client = TestClient(app)
        resp = client.get("/me", headers={"Authorization": f"Bearer {make_token(TENANT_A)}"})
        assert resp.status_code == httpx.codes.OK
        data = resp.json()
        assert data["tenant"] == TENANT_A
        assert app.state.reached_db == [TENANT_A]

    def test_client_tenant_header_never_trusted(self, app) -> None:
        client = TestClient(app)
        # Valid token for A plus a forged X-Tenant-Id for B: A wins, B is ignored.
        resp = client.get(
            "/me",
            headers={
                "Authorization": f"Bearer {make_token(TENANT_A)}",
                "X-Tenant-Id": TENANT_B,
            },
        )
        assert resp.status_code == httpx.codes.OK
        assert resp.json()["tenant"] == TENANT_A
        # Forged tenant header without any token: rejected
        resp = client.get("/me", headers={"X-Tenant-Id": TENANT_B})
        assert resp.status_code in (401, 403)
        assert app.state.reached_db == [TENANT_A]

    def test_client_body_tenant_never_trusted(self, app) -> None:
        client = TestClient(app)
        # Body claims tenant B, but the verified token says tenant A.
        resp = client.post(
            "/message",
            headers={"Authorization": f"Bearer {make_token(TENANT_A)}"},
            json={"tenant_id": TENANT_B, "text": "hello"},
        )
        assert resp.status_code == httpx.codes.OK
        data = resp.json()
        assert data["tenant"] == TENANT_A
        assert app.state.reached_db == [TENANT_A]

    def test_context_cleared_after_request(self, app) -> None:
        client = TestClient(app)
        client.get("/me", headers={"Authorization": f"Bearer {make_token(TENANT_A)}"})
        # After the request completes the context must not linger in this task.
        from salesagent.core.tenancy import get_tenant_context as _gtc
        assert _gtc() is None

    async def test_concurrent_requests_do_not_leak_tenants(self, app) -> None:
        async def run() -> list[str]:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                async def call(tenant: str) -> str:
                    resp = await client.get(
                        "/me", headers={"Authorization": f"Bearer {make_token(tenant)}"}
                    )
                    return resp.json()["tenant"]

                return await asyncio.gather(
                    call(TENANT_A),
                    call(TENANT_B),
                    call(TENANT_A),
                    call(TENANT_B),
                )

        results = await run()
        assert results == [TENANT_A, TENANT_B, TENANT_A, TENANT_B]