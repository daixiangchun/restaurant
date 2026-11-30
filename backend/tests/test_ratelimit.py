import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import limiter
from app.core.security import get_password_hash
from app.main import app
from app.models import Table, User


def limit_of(rule: str) -> int:
    """从 "5/minute" 这种规则里取出次数"""
    return int(rule.split("/")[0])


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def limits_on():
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.enabled = False
    limiter.reset()


@pytest.mark.asyncio
async def test_take_ticket_is_limited_per_ip(client, limits_on):
    allowed = limit_of(settings.RATE_LIMIT_TICKETS)
    statuses = []
    for i in range(allowed + 3):
        resp = await client.post(
            "/api/v1/tickets", json={"table_type": "small", "phone": f"1380000{i:04d}"}
        )
        statuses.append(resp.status_code)

    assert statuses[:allowed] == [201] * allowed
    assert statuses[allowed:] == [429] * 3


@pytest.mark.asyncio
async def test_rate_limit_response_body(client, limits_on):
    allowed = limit_of(settings.RATE_LIMIT_TICKETS)
    for i in range(allowed):
        await client.post("/api/v1/tickets", json={"table_type": "small", "phone": f"1380000{i:04d}"})

    resp = await client.post("/api/v1/tickets", json={"table_type": "small", "phone": "13900000000"})
    assert resp.status_code == 429
    assert resp.json() == {"detail": "操作太频繁，请稍后再试"}


@pytest.mark.asyncio
async def test_rejected_requests_do_not_create_tickets(client, session_factory, limits_on):
    from sqlalchemy import func, select

    from app.models import Ticket

    allowed = limit_of(settings.RATE_LIMIT_TICKETS)
    for i in range(allowed + 4):
        await client.post("/api/v1/tickets", json={"table_type": "small", "phone": f"1380000{i:04d}"})

    async with session_factory() as db:
        count = (await db.execute(select(func.count(Ticket.id)))).scalar()
    assert count == allowed


@pytest.mark.asyncio
async def test_disabled_limiter_allows_unlimited_requests(client):
    # 默认测试环境下限流关闭，超过阈值也不会 429
    allowed = limit_of(settings.RATE_LIMIT_TICKETS)
    for i in range(allowed + 2):
        resp = await client.post(
            "/api/v1/tickets", json={"table_type": "small", "phone": f"1380000{i:04d}"}
        )
        assert resp.status_code == 201


@pytest.mark.asyncio
async def test_place_order_is_limited(client, session_factory, limits_on):
    # 准备：员工、菜品、已入座的票
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        db.add(Table(table_no="S01", table_type="small", capacity=4, status="free"))
        await db.commit()
    login = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "secret123"})
    staff = {"Authorization": f"Bearer {login.json()['access_token']}"}

    dish = (await client.post(
        "/api/v1/admin/menu", json={"name": "宫保鸡丁", "category": "热菜", "price": "28.00"}, headers=staff
    )).json()["id"]

    phone = "13800000001"
    ticket_no = (await client.post("/api/v1/tickets", json={"table_type": "small", "phone": phone})).json()["ticket_no"]
    await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=staff)
    await client.post(f"/api/v1/admin/tickets/{ticket_no}/seated", json={"table_id": 1}, headers=staff)

    # 下单次数上限内全部成功，超出后返回 429
    allowed = limit_of(settings.RATE_LIMIT_ORDERS)
    statuses = []
    for _ in range(allowed + 2):
        resp = await client.post(
            f"/api/v1/tickets/{ticket_no}/orders",
            params={"phone": phone},
            json={"lines": [{"menu_item_id": dish, "quantity": 1}], "client_request_id": str(uuid.uuid4())},
        )
        statuses.append(resp.status_code)

    assert statuses[:allowed] == [201] * allowed
    assert statuses[allowed:] == [429] * 2


@pytest.mark.asyncio
async def test_read_endpoints_are_not_limited(client, limits_on):
    # 只限制写入接口，大屏轮询等 GET 不受影响
    allowed = limit_of(settings.RATE_LIMIT_TICKETS)
    for _ in range(allowed + 5):
        resp = await client.get("/api/v1/queue/status")
        assert resp.status_code == 200
