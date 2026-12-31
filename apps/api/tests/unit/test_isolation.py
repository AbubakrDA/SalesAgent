# ruff: noqa: E501
"""Tenant isolation tests (async SQLite). Self-contained: models, fixtures, tests."""

from __future__ import annotations

import pathlib

import pytest
import pytest_asyncio
from sqlalchemy import ForeignKey, String, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.pool import StaticPool

from salesagent.core.tenancy import Base, clear_tenant_context, set_tenant_context
from salesagent.core.tenant_isolation import (
    TenantContextMissing,
    TenantSQLError,
    TenantViolation,
    install_tenant_isolation,
    run_raw,
)

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


class Widget(Base):
    __tablename__ = "iso_widget"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))


class Gadget(Base):
    __tablename__ = "iso_gadget"
    id: Mapped[int] = mapped_column(primary_key=True)
    widget_id: Mapped[int] = mapped_column(ForeignKey("iso_widget.id"))
    label: Mapped[str] = mapped_column(String(50))


@pytest_asyncio.fixture
async def engine():
    install_tenant_isolation()
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()
    clear_tenant_context()


@pytest_asyncio.fixture
async def maker(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def seed(maker):
    set_tenant_context(TENANT_A)
    async with maker() as s:
        w = Widget(name="a-widget")
        s.add(w)
        await s.flush()
        s.add(Gadget(widget_id=w.id, label="a-gadget"))
        await s.commit()
    set_tenant_context(TENANT_B)
    async with maker() as s:
        w = Widget(name="b-widget")
        s.add(w)
        await s.flush()
        s.add(Gadget(widget_id=w.id, label="b-gadget"))
        await s.commit()


async def test_insert_stamps_tenant_id(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        rows = (await s.execute(select(Widget))).scalars().all()
    assert [r.tenant_id for r in rows] == [TENANT_A]


async def test_orm_select_isolated(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        names = [w.name for w in (await s.execute(select(Widget))).scalars()]
    assert names == ["a-widget"]
    set_tenant_context(TENANT_B)
    async with maker() as s:
        names = [w.name for w in (await s.execute(select(Widget))).scalars()]
    assert names == ["b-widget"]


async def test_orm_update_cannot_touch_other_tenant(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        await s.execute(update(Widget).values(name="hacked"))
        await s.commit()
    set_tenant_context(TENANT_B)
    async with maker() as s:
        names = [w.name for w in (await s.execute(select(Widget))).scalars()]
    assert names == ["b-widget"]


async def test_orm_delete_cannot_touch_other_tenant(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        await s.execute(delete(Widget))
        await s.commit()
    set_tenant_context(TENANT_B)
    async with maker() as s:
        assert len((await s.execute(select(Widget))).scalars().all()) == 1


async def test_join_isolated(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        rows = (
            await s.execute(
                select(Widget.name, Gadget.label).join(Gadget, Gadget.widget_id == Widget.id)
            )
        ).all()
    assert rows == [("a-widget", "a-gadget")]


async def test_no_context_fails_closed(maker):
    clear_tenant_context()
    async with maker() as s:
        with pytest.raises(TenantContextMissing):
            await s.execute(select(Widget))


async def test_cannot_insert_for_other_tenant(maker):
    set_tenant_context(TENANT_A)
    async with maker() as s:
        s.add(Widget(name="x", tenant_id=TENANT_B))
        with pytest.raises(TenantViolation):
            await s.flush()


async def test_raw_sql_isolated(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        res = await run_raw(s, "SELECT name FROM iso_widget WHERE tenant_id = :tenant_id")
        assert [r[0] for r in res] == ["a-widget"]
    set_tenant_context(TENANT_B)
    async with maker() as s:
        res = await run_raw(s, "SELECT name FROM iso_widget WHERE tenant_id = :tenant_id")
        assert [r[0] for r in res] == ["b-widget"]


async def test_raw_sql_update_delete_isolated(maker):
    await seed(maker)
    set_tenant_context(TENANT_A)
    async with maker() as s:
        await run_raw(s, "UPDATE iso_widget SET name='x' WHERE tenant_id = :tenant_id")
        await run_raw(s, "DELETE FROM iso_gadget WHERE tenant_id = :tenant_id")
        await s.commit()
    set_tenant_context(TENANT_B)
    async with maker() as s:
        names = [
            r[0]
            for r in await run_raw(s, "SELECT name FROM iso_widget WHERE tenant_id = :tenant_id")
        ]
        gadgets = (
            await run_raw(s, "SELECT count(*) FROM iso_gadget WHERE tenant_id = :tenant_id")
        ).scalar()
    assert names == ["b-widget"] and gadgets == 1


async def test_raw_sql_rejects_missing_placeholder_and_injection(maker):
    set_tenant_context(TENANT_A)
    async with maker() as s:
        with pytest.raises(TenantSQLError):
            await run_raw(s, "SELECT * FROM iso_widget")
        with pytest.raises(TenantSQLError):
            await run_raw(
                s, "SELECT * FROM iso_widget WHERE tenant_id = :tenant_id", {"tenant_id": TENANT_B}
            )
        with pytest.raises(TenantSQLError):
            await run_raw(s, "SELECT 1 WHERE :tenant_id = :tenant_id; DROP TABLE iso_widget")


async def test_raw_sql_without_context_fails_closed(maker):
    clear_tenant_context()
    async with maker() as s:
        with pytest.raises(TenantContextMissing):
            await run_raw(s, "SELECT 1 WHERE :tenant_id = :tenant_id")


def _src_dir() -> pathlib.Path:
    for parent in pathlib.Path(__file__).resolve().parents:
        if (parent / "src" / "salesagent").is_dir():
            return parent / "src" / "salesagent"
    raise AssertionError("src/salesagent not found")


def test_no_raw_text_execution_outside_helper():
    src = _src_dir()
    offenders = []
    for f in src.rglob("*.py"):
        if f.name == "tenant_isolation.py":
            continue
        t = f.read_text(encoding="utf-8")
        if "text(" in t and "sqlalchemy" in t and ".execute(" in t:
            offenders.append(str(f))
    assert offenders == []
