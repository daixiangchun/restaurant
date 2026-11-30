import asyncio

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.security import decode_access_token, get_password_hash
from app.models import Table, Ticket, User
from app.schemas.ticket import TicketCreate
from app.schemas.user import UserLogin
from app.services.auth_service import AuthService
from app.services.ticket_service import TicketService


async def take(factory, phone, table_type="small"):
    async with factory() as db:
        return await TicketService.take_ticket(db, TicketCreate(table_type=table_type, phone=phone))


async def call(factory, table_type="small"):
    async with factory() as db:
        return await TicketService.call_next(db, table_type)


async def add_ticket(factory, ticket_no, phone, table_type="small", priority=0):
    async with factory() as db:
        db.add(Ticket(ticket_no=ticket_no, table_type=table_type, phone=phone, priority=priority))
        await db.commit()


async def add_user(factory, username, password, active=True):
    async with factory() as db:
        user = User(username=username, hashed_password=get_password_hash(password), is_active=active)
        db.add(user)
        await db.commit()
        return user.id


async def expect_http(coro, status_code):
    with pytest.raises(HTTPException) as exc:
        await coro
    assert exc.value.status_code == status_code
    return exc.value


# ---------- 取号 ----------

@pytest.mark.asyncio
async def test_take_ticket_numbers_per_table_type(session_factory):
    a1 = await take(session_factory, "13800000001", "small")
    a2 = await take(session_factory, "13800000002", "small")
    b1 = await take(session_factory, "13800000003", "medium")

    assert (a1["ticket_no"], a2["ticket_no"], b1["ticket_no"]) == ("A001", "A002", "B001")
    assert a2["waiting_count"] == 1
    assert a2["priority"] == 0


@pytest.mark.asyncio
async def test_customer_cannot_set_vip(session_factory):
    # 即使顾客传了 priority=1，也必须被忽略
    async with session_factory() as db:
        result = await TicketService.take_ticket(
            db, TicketCreate(table_type="small", phone="13800000009", priority=1)
        )
    assert result["priority"] == 0


@pytest.mark.asyncio
async def test_duplicate_phone_is_rejected(session_factory):
    await take(session_factory, "13800000001")
    async with session_factory() as db:
        await expect_http(
            TicketService.take_ticket(db, TicketCreate(table_type="medium", phone="13800000001")), 400
        )


@pytest.mark.asyncio
async def test_invalid_table_type_is_rejected_by_schema():
    with pytest.raises(ValueError):
        TicketCreate(table_type="xxl", phone="13800000001")


# ---------- 叫号 ----------

@pytest.mark.asyncio
async def test_call_next_on_empty_queue_returns_404(session_factory):
    async with session_factory() as db:
        await expect_http(TicketService.call_next(db, "small"), 404)


@pytest.mark.asyncio
async def test_call_next_is_fifo(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")
    await add_ticket(session_factory, "A002", "13800000002")

    assert (await call(session_factory))["ticket_no"] == "A001"
    assert (await call(session_factory))["ticket_no"] == "A002"
    async with session_factory() as db:
        await expect_http(TicketService.call_next(db, "small"), 404)


@pytest.mark.asyncio
async def test_call_next_vip_goes_first(session_factory):
    await add_ticket(session_factory, "A001", "13800000001", priority=0)
    await add_ticket(session_factory, "A002", "13800000002", priority=1)

    result = await call(session_factory)
    assert result["ticket_no"] == "A002"
    assert result["priority"] == 1


@pytest.mark.asyncio
async def test_call_next_only_takes_matching_table_type(session_factory):
    await add_ticket(session_factory, "B001", "13800000001", table_type="medium")
    async with session_factory() as db:
        await expect_http(TicketService.call_next(db, "small"), 404)


@pytest.mark.asyncio
async def test_call_next_sets_called_status_and_time(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")
    await call(session_factory)

    async with session_factory() as db:
        ticket = (await db.execute(select(Ticket).where(Ticket.ticket_no == "A001"))).scalar_one()
    assert ticket.status == "called"
    assert ticket.called_at is not None


@pytest.mark.asyncio
async def test_concurrent_call_next_gives_distinct_tickets(session_factory):
    # 5 个服务员同时叫号，每人必须拿到不同的票，不能重复，也不能漏掉
    numbers = [f"A{i:03d}" for i in range(1, 6)]
    for i, no in enumerate(numbers):
        await add_ticket(session_factory, no, f"1380000000{i}")

    results = await asyncio.gather(*(call(session_factory) for _ in range(5)))

    called = sorted(r["ticket_no"] for r in results)
    assert called == numbers


# ---------- 手机号唯一（活跃票） ----------

@pytest.mark.asyncio
async def test_same_phone_concurrent_take_only_one_succeeds(session_factory):
    async def try_take():
        try:
            return await take(session_factory, "13800000001")
        except HTTPException as exc:
            return exc.status_code

    results = await asyncio.gather(*(try_take() for _ in range(5)))

    assert sum(isinstance(r, dict) for r in results) == 1
    assert sorted(r for r in results if isinstance(r, int)) == [400, 400, 400, 400]


@pytest.mark.asyncio
async def test_concurrent_take_different_phones_gets_unique_numbers(session_factory):
    phones = [f"1380000001{i}" for i in range(5)]
    results = await asyncio.gather(*(take(session_factory, p) for p in phones))
    assert len({r["ticket_no"] for r in results}) == 5


@pytest.mark.asyncio
async def test_phone_can_retake_after_skip(session_factory):
    await take(session_factory, "13800000001")
    async with session_factory() as db:
        await TicketService.skip_ticket(db, "A001")

    again = await take(session_factory, "13800000001")
    assert again["ticket_no"] == "A002"


# ---------- 就餐入座 / 过号 ----------

async def add_table(factory, table_no, status="free"):
    async with factory() as db:
        table = Table(table_no=table_no, table_type="small", capacity=4, status=status)
        db.add(table)
        await db.commit()
        return table.id


@pytest.mark.asyncio
async def test_seat_ticket_updates_ticket_and_table(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")
    await call(session_factory)
    table_id = await add_table(session_factory, "S01")

    async with session_factory() as db:
        await TicketService.seat_ticket(db, "A001", table_id)

    async with session_factory() as db:
        ticket = (await db.execute(select(Ticket).where(Ticket.ticket_no == "A001"))).scalar_one()
        table = (await db.execute(select(Table).where(Table.id == table_id))).scalar_one()
    assert ticket.status == "seated"
    assert table.status == "occupied"
    assert table.current_ticket_no == "A001"


@pytest.mark.asyncio
async def test_seat_requires_called_ticket(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")  # 仍在等待中
    table_id = await add_table(session_factory, "S01")

    async with session_factory() as db:
        await expect_http(TicketService.seat_ticket(db, "A001", table_id), 400)


@pytest.mark.asyncio
async def test_seat_rolls_back_ticket_when_table_is_busy(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")
    await call(session_factory)
    table_id = await add_table(session_factory, "S01", status="occupied")

    async with session_factory() as db:
        await expect_http(TicketService.seat_ticket(db, "A001", table_id), 409)

    # 桌台失败时，票必须回滚到 called，不能残留为 seated
    async with session_factory() as db:
        ticket = (await db.execute(select(Ticket).where(Ticket.ticket_no == "A001"))).scalar_one()
    assert ticket.status == "called"


@pytest.mark.asyncio
async def test_seat_unknown_ticket_is_404(session_factory):
    table_id = await add_table(session_factory, "S01")
    async with session_factory() as db:
        await expect_http(TicketService.seat_ticket(db, "NOPE", table_id), 404)


@pytest.mark.asyncio
async def test_skip_only_allowed_for_waiting(session_factory):
    await add_ticket(session_factory, "A001", "13800000001")
    await call(session_factory)  # 已叫号，不能再过号

    async with session_factory() as db:
        await expect_http(TicketService.skip_ticket(db, "A001"), 400)

    await add_ticket(session_factory, "A002", "13800000002")
    async with session_factory() as db:
        result = await TicketService.skip_ticket(db, "A002")
    assert "已过号" in result["message"]


@pytest.mark.asyncio
async def test_skip_unknown_ticket_is_404(session_factory):
    async with session_factory() as db:
        await expect_http(TicketService.skip_ticket(db, "NOPE"), 404)


# ---------- 登录 ----------

@pytest.mark.asyncio
async def test_login_success_returns_token_for_user(session_factory):
    uid = await add_user(session_factory, "staff1", "secret123")

    async with session_factory() as db:
        result = await AuthService.login(db, UserLogin(username="staff1", password="secret123"))

    assert result.token_type == "bearer"
    assert decode_access_token(result.access_token) == uid


@pytest.mark.asyncio
async def test_login_wrong_password_is_401(session_factory):
    await add_user(session_factory, "staff1", "secret123")
    async with session_factory() as db:
        await expect_http(AuthService.login(db, UserLogin(username="staff1", password="nope")), 401)


@pytest.mark.asyncio
async def test_login_unknown_user_is_401(session_factory):
    async with session_factory() as db:
        await expect_http(AuthService.login(db, UserLogin(username="ghost", password="whatever")), 401)


@pytest.mark.asyncio
async def test_disabled_user_cannot_login_even_with_correct_password(session_factory):
    await add_user(session_factory, "staff1", "secret123", active=False)
    async with session_factory() as db:
        await expect_http(AuthService.login(db, UserLogin(username="staff1", password="secret123")), 401)
