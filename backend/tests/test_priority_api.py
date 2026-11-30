import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import User


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def staff_headers(session_factory, client):
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        await db.commit()
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "secret123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def take(client, phone):
    resp = await client.post("/api/v1/tickets", json={"table_type": "small", "phone": phone})
    assert resp.status_code == 201
    return resp.json()["ticket_no"]


@pytest.mark.asyncio
async def test_vip_set_by_staff_is_called_first(client, staff_headers):
    await take(client, "13800000001")  # A001 普通
    vip_no = await take(client, "13800000002")  # A002，之后升级为 VIP

    resp = await client.patch(
        f"/api/v1/admin/tickets/{vip_no}/priority", json={"priority": 1}, headers=staff_headers
    )
    assert resp.status_code == 200

    called = await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=staff_headers)
    assert called.json()["ticket_no"] == "A002"
    assert called.json()["priority"] == 1


@pytest.mark.asyncio
async def test_priority_change_needs_staff_token(client):
    no = await take(client, "13800000001")
    resp = await client.patch(f"/api/v1/admin/tickets/{no}/priority", json={"priority": 1})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_cannot_change_priority_after_called(client, staff_headers):
    no = await take(client, "13800000001")
    await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=staff_headers)

    resp = await client.patch(f"/api/v1/admin/tickets/{no}/priority", json={"priority": 1}, headers=staff_headers)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_same_priority_is_noop_success(client, staff_headers):
    no = await take(client, "13800000001")
    resp = await client.patch(f"/api/v1/admin/tickets/{no}/priority", json={"priority": 0}, headers=staff_headers)
    assert resp.status_code == 200
    assert "无需修改" in resp.json()["message"]


@pytest.mark.asyncio
async def test_unknown_ticket_is_404(client, staff_headers):
    resp = await client.patch("/api/v1/admin/tickets/A999/priority", json={"priority": 1}, headers=staff_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_invalid_priority_value_is_422(client, staff_headers):
    no = await take(client, "13800000001")
    resp = await client.patch(f"/api/v1/admin/tickets/{no}/priority", json={"priority": 2}, headers=staff_headers)
    assert resp.status_code == 422
