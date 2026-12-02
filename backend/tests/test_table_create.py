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
async def staff(session_factory, client):
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        await db.commit()
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "secret123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_create_table_is_free_and_listed(client, staff):
    resp = await client.post(
        "/api/v1/admin/tables", json={"table_no": "10", "table_type": "small", "capacity": 4}, headers=staff
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["table_no"] == "10"
    assert body["status"] == "free"
    assert body["current_ticket_no"] is None

    listed = await client.get("/api/v1/admin/tables", headers=staff)
    assert "10" in [t["table_no"] for t in listed.json()]


@pytest.mark.asyncio
async def test_capacity_defaults_to_four(client, staff):
    resp = await client.post(
        "/api/v1/admin/tables", json={"table_no": "11", "table_type": "medium"}, headers=staff
    )
    assert resp.status_code == 201
    assert resp.json()["capacity"] == 4


@pytest.mark.asyncio
async def test_duplicate_table_no_is_409(client, staff):
    body = {"table_no": "10", "table_type": "small"}
    assert (await client.post("/api/v1/admin/tables", json=body, headers=staff)).status_code == 201
    assert (await client.post("/api/v1/admin/tables", json=body, headers=staff)).status_code == 409


@pytest.mark.asyncio
async def test_invalid_type_and_capacity_are_422(client, staff):
    bad_type = await client.post(
        "/api/v1/admin/tables", json={"table_no": "12", "table_type": "xl"}, headers=staff
    )
    assert bad_type.status_code == 422

    bad_capacity = await client.post(
        "/api/v1/admin/tables", json={"table_no": "13", "table_type": "small", "capacity": 0}, headers=staff
    )
    assert bad_capacity.status_code == 422


@pytest.mark.asyncio
async def test_create_table_requires_staff(client):
    resp = await client.post("/api/v1/admin/tables", json={"table_no": "14", "table_type": "small"})
    assert resp.status_code == 401
