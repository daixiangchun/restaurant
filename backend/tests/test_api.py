import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import Table, User

PHONE = "13800000001"
PHONE2 = "13800000002"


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
async def staff_token(session_factory, client):
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        await db.commit()
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "secret123"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest_asyncio.fixture
async def table_id(session_factory):
    async with session_factory() as db:
        table = Table(table_no="S01", table_type="small", capacity=4, status="free")
        db.add(table)
        await db.commit()
        return table.id


def auth(token):
    return {"Authorization": f"Bearer {token}"}


# ---------- 顾客端 ----------

@pytest.mark.asyncio
async def test_take_ticket_returns_201(client):
    resp = await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})
    assert resp.status_code == 201
    body = resp.json()
    assert body["ticket_no"] == "A001"
    assert body["priority"] == 0


@pytest.mark.asyncio
async def test_take_ticket_rejects_duplicate_phone(client):
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})
    resp = await client.post("/api/v1/tickets", json={"table_type": "medium", "phone": PHONE})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_take_ticket_rejects_bad_table_type(client):
    resp = await client.post("/api/v1/tickets", json={"table_type": "xxl", "phone": PHONE})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_customer_cannot_inject_priority(client):
    resp = await client.post(
        "/api/v1/tickets", json={"table_type": "small", "phone": PHONE, "priority": 1}
    )
    assert resp.status_code == 201
    assert resp.json()["priority"] == 0


@pytest.mark.asyncio
async def test_get_ticket_needs_matching_phone(client):
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})

    ok = await client.get("/api/v1/tickets/A001", params={"phone": PHONE})
    assert ok.status_code == 200
    assert ok.json()["status"] == "waiting"

    wrong = await client.get("/api/v1/tickets/A001", params={"phone": PHONE2})
    missing = await client.get("/api/v1/tickets/A999", params={"phone": PHONE})
    assert wrong.status_code == 404
    assert missing.status_code == 404
    assert wrong.json() == missing.json()  # 不能靠错误信息区分“号不存在”和“手机号不对”


@pytest.mark.asyncio
async def test_queue_status_lists_called_and_waiting(client, staff_token):
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE2})
    await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=auth(staff_token))

    resp = await client.get("/api/v1/queue/status")
    assert resp.status_code == 200
    assert resp.json() == {"current_calling": ["A001"], "waiting_list": ["A002"]}


# ---------- 员工端 ----------

@pytest.mark.asyncio
async def test_login_wrong_password_is_401(client, session_factory):
    async with session_factory() as db:
        db.add(User(username="staff1", hashed_password=get_password_hash("secret123"), is_active=True))
        await db.commit()
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": "bad"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_empty_password_is_validation_error_not_500(client):
    # FastAPI 把空的表单字段视为缺失，返回 422；关键是不能是 500
    resp = await client.post("/api/v1/admin/login", data={"username": "staff1", "password": ""})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_admin_routes_require_token(client):
    assert (await client.post("/api/v1/admin/call-next", params={"table_type": "small"})).status_code == 401
    assert (await client.get("/api/v1/admin/tables")).status_code == 401
    assert (await client.post("/api/v1/admin/tickets/A001/skip")).status_code == 401


@pytest.mark.asyncio
async def test_admin_routes_reject_garbage_token(client):
    resp = await client.get("/api/v1/admin/tables", headers=auth("not-a-jwt"))
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_full_flow_call_seat_and_table_cycle(client, staff_token, table_id):
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})

    called = await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=auth(staff_token))
    assert called.status_code == 200
    assert called.json()["ticket_no"] == "A001"

    seated = await client.post(
        "/api/v1/admin/tickets/A001/seated", json={"table_id": table_id}, headers=auth(staff_token)
    )
    assert seated.status_code == 200

    tables = await client.get("/api/v1/admin/tables", headers=auth(staff_token))
    table = next(t for t in tables.json() if t["id"] == table_id)
    assert table["status"] == "occupied"
    assert table["current_ticket_no"] == "A001"

    cleaning = await client.patch(
        f"/api/v1/admin/tables/{table_id}/status", json={"status": "cleaning"}, headers=auth(staff_token)
    )
    assert cleaning.status_code == 200
    free = await client.patch(
        f"/api/v1/admin/tables/{table_id}/status", json={"status": "free"}, headers=auth(staff_token)
    )
    assert free.status_code == 200


@pytest.mark.asyncio
async def test_table_cannot_be_set_occupied_via_patch(client, staff_token, table_id):
    resp = await client.patch(
        f"/api/v1/admin/tables/{table_id}/status", json={"status": "occupied"}, headers=auth(staff_token)
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_patch_without_status_is_400(client, staff_token, table_id):
    resp = await client.patch(
        f"/api/v1/admin/tables/{table_id}/status", json={}, headers=auth(staff_token)
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_call_next_on_empty_queue_is_404(client, staff_token):
    resp = await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=auth(staff_token))
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_skip_via_api(client, staff_token):
    await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})
    resp = await client.post("/api/v1/admin/tickets/A001/skip", headers=auth(staff_token))
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_disabled_staff_token_stops_working(client, staff_token, session_factory):
    from sqlalchemy import update

    async with session_factory() as db:
        await db.execute(update(User).where(User.username == "staff1").values(is_active=False))
        await db.commit()
    resp = await client.get("/api/v1/admin/tables", headers=auth(staff_token))
    assert resp.status_code == 401
