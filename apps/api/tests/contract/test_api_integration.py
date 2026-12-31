"""M1 API integration tests: login, conversations, channels, funnel, tenant isolation."""

from __future__ import annotations

from collections.abc import AsyncIterator

import jwt
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from salesagent.api.deps import get_db
from salesagent.core.db import Base
from salesagent.core.models import ChatMessage, Conversation, FunnelEvent, User
from salesagent.core.security import hash_password
from salesagent.core.tenancy import clear_tenant_context, set_tenant_context
from salesagent.main import app

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def factory(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _override_get_db(factory: async_sessionmaker[AsyncSession]):
    async def override() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    return override


@pytest_asyncio.fixture
async def client(factory):
    app.dependency_overrides[get_db] = _override_get_db(factory)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# ------------------------------------------------------------------
# Helpers (async)
# ------------------------------------------------------------------
async def seed_user(factory, tenant_id: str, email: str, password: str = "devpass123") -> User:
    set_tenant_context(tenant_id)
    try:
        async with factory() as s:
            u = User(
                email=email.lower(), password_hash=hash_password(password), display_name="Test User"
            )
            s.add(u)
            await s.commit()
            return u
    finally:
        clear_tenant_context()


async def seed_conversation(
    factory,
    tenant_id: str,
    channel: str,
    name: str,
    status: str = "ai",
    messages=None,
) -> str:
    set_tenant_context(tenant_id)
    try:
        async with factory() as s:
            conv = Conversation(
                tenant_id=tenant_id, channel=channel, customer_name=name, status=status
            )
            s.add(conv)
            await s.flush()
            for role, text in messages or []:
                msg = ChatMessage(
                    tenant_id=tenant_id,
                    conversation_id=conv.id,
                    role=role,
                    text=text,
                )
                s.add(msg)
                await s.flush()
            await s.commit()
            return conv.id
    finally:
        clear_tenant_context()


def login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"login failed: {resp.status_code} {resp.text}"
    return resp.json()["access_token"]


async def login_as(client, factory, tenant_id: str, email: str) -> str:
    await seed_user(factory, tenant_id, email)
    return login(client, email, "devpass123")


# ------------------------------------------------------------------
# Auth
# ------------------------------------------------------------------
class TestAuth:
    async def test_login_valid(self, client, factory):
        await seed_user(factory, TENANT_A, "dev@example.com")
        token = login(client, "dev@example.com", "devpass123")
        payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
        assert payload["tenant_id"] == TENANT_A
        assert payload["sub"] is not None

    async def test_login_invalid_password(self, client, factory):
        await seed_user(factory, TENANT_A, "dev@example.com")
        resp = client.post(
            "/api/v1/auth/login", json={"email": "dev@example.com", "password": "wrong"}
        )
        assert resp.status_code == 401

    async def test_login_unknown_user(self, client):
        resp = client.post(
            "/api/v1/auth/login", json={"email": "nope@example.com", "password": "x"}
        )
        assert resp.status_code == 401


# ------------------------------------------------------------------
# Conversations
# ------------------------------------------------------------------
class TestConversations:
    async def test_no_token_403(self, client):
        resp = client.get("/api/v1/conversations")
        assert resp.status_code == 403

    async def test_list_returns_own_conversations(self, client, factory):
        token = await login_as(client, factory, TENANT_A, "a@example.com")
        await seed_conversation(
            factory,
            TENANT_A,
            "whatsapp",
            "Cliente A",
            messages=[("customer", "hola"), ("agent", "hi")],
        )
        await seed_conversation(factory, TENANT_A, "web", "Cliente B")
        await seed_conversation(factory, TENANT_B, "whatsapp", "Cliente C")

        resp = client.get("/api/v1/conversations", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert len(data) == 2
        assert {c["customerName"] for c in data} == {"Cliente A", "Cliente B"}
        by_name = {c["customerName"]: c for c in data}
        assert set(by_name) == {"Cliente A", "Cliente B"}
        assert by_name["Cliente A"]["channel"] == "whatsapp"
        assert len(by_name["Cliente A"]["messages"]) == 2
        assert by_name["Cliente A"]["messages"][0]["role"] == "customer"


# ------------------------------------------------------------------
# Channels
# ------------------------------------------------------------------
class TestChannels:
    async def test_list_channels_empty_first(self, client, factory):
        token = await login_as(client, factory, TENANT_A, "chan@example.com")
        resp = client.get("/api/v1/channels", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_toggle_channel(self, client, factory):
        token = await login_as(client, factory, TENANT_A, "chan2@example.com")
        put = client.put(
            "/api/v1/channels/whatsapp",
            headers={"Authorization": f"Bearer {token}"},
            json={"enabled": True},
        )
        assert put.status_code == 200, put.text
        assert put.json() == {"channel": "whatsapp", "enabled": True}

        resp = client.get("/api/v1/channels", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1
        assert resp.json()[0]["enabled"] is True

        put2 = client.put(
            "/api/v1/channels/whatsapp",
            headers={"Authorization": f"Bearer {token}"},
            json={"enabled": False},
        )
        assert put2.status_code == 200
        assert put2.json()["enabled"] is False

    async def test_invalid_channel_rejected(self, client, factory):
        token = await login_as(client, factory, TENANT_A, "chan3@example.com")
        resp = client.put(
            "/api/v1/channels/sms",
            headers={"Authorization": f"Bearer {token}"},
            json={"enabled": True},
        )
        assert resp.status_code == 422


# ------------------------------------------------------------------
# Funnel
# ------------------------------------------------------------------
class TestFunnel:
    async def test_empty_funnel(self, client, factory):
        token = await login_as(client, factory, TENANT_A, "funnel@example.com")
        resp = client.get("/api/v1/analytics/funnel", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json() == {
            "chats": 0,
            "sawProducts": 0,
            "clickedProduct": 0,
            "orders": 0,
            "revenue": 0.0,
            "currency": "EGP",
        }

    async def test_funnel_with_orders(self, client, factory):
        async def seed_events():
            set_tenant_context(TENANT_A)
            try:
                async with factory() as s:
                    conv = Conversation(
                        tenant_id=TENANT_A, channel="web", customer_name="F", status="ai"
                    )
                    s.add(conv)
                    await s.flush()
                    s.add(
                        ChatMessage(
                            tenant_id=TENANT_A, conversation_id=conv.id, role="agent", text="hi"
                        )
                    )
                    s.add(
                        FunnelEvent(
                            tenant_id=TENANT_A,
                            conversation_id=conv.id,
                            event_type="click",
                            payload={},
                        )
                    )
                    s.add(
                        FunnelEvent(
                            tenant_id=TENANT_A,
                            conversation_id=conv.id,
                            event_type="order",
                            payload={"revenue_cents": 12345},
                        )
                    )
                    s.add(
                        FunnelEvent(
                            tenant_id=TENANT_A,
                            conversation_id=conv.id,
                            event_type="order",
                            payload={"revenue_cents": 1000},
                        )
                    )
                    await s.commit()
            finally:
                clear_tenant_context()

        await seed_events()
        token = await login_as(client, factory, TENANT_A, "funnel2@example.com")
        resp = client.get("/api/v1/analytics/funnel", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["chats"] == 1
        assert data["orders"] == 2
        assert data["clickedProduct"] == 1
        assert abs(data["revenue"] - 133.45) < 0.001
        assert data["currency"] == "EGP"
