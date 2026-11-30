import asyncio
import itertools
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import Order, Table, User
from app.schemas.order import OrderLine
from app.services.order_service import OrderService

PHONE = "13800000001"
PHONE2 = "13800000002"
_table_seq = itertools.count(1)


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
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ---------- 辅助函数 ----------

def new_request_id() -> str:
    return str(uuid.uuid4())


async def add_table(factory) -> int:
    async with factory() as db:
        table = Table(table_no=f"S{next(_table_seq):02d}", table_type="small", capacity=4, status="free")
        db.add(table)
        await db.commit()
        return table.id


async def create_dish(client, staff, name="宫保鸡丁", price="28.00", **extra) -> int:
    body = {"name": name, "category": "热菜", "price": price, **extra}
    resp = await client.post("/api/v1/admin/menu", json=body, headers=staff)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def seat_guest(client, staff, factory, phone=PHONE) -> str:
    """取号 → 叫号 → 入座，返回排队号。调用方需保证队列里前面的人已被处理。"""
    resp = await client.post("/api/v1/tickets", json={"table_type": "small", "phone": phone})
    assert resp.status_code == 201
    ticket_no = resp.json()["ticket_no"]

    called = await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=staff)
    assert called.status_code == 200
    assert called.json()["ticket_no"] == ticket_no, "叫号顺序与预期不一致，请按顺序入座"

    table_id = await add_table(factory)
    seated = await client.post(
        f"/api/v1/admin/tickets/{ticket_no}/seated", json={"table_id": table_id}, headers=staff
    )
    assert seated.status_code == 200
    return ticket_no


async def place(client, ticket_no, lines, phone=PHONE, request_id=None):
    return await client.post(
        f"/api/v1/tickets/{ticket_no}/orders",
        params={"phone": phone},
        json={"lines": lines, "client_request_id": request_id or new_request_id()},
    )


# ---------- 菜单 ----------

@pytest.mark.asyncio
async def test_admin_menu_requires_token(client):
    assert (await client.get("/api/v1/admin/menu")).status_code == 401
    resp = await client.post("/api/v1/admin/menu", json={"name": "a", "category": "b", "price": "1.00"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_dish_rejects_non_positive_price(client, staff):
    for bad in ("0", "-1.00", "1.001"):
        resp = await client.post(
            "/api/v1/admin/menu", json={"name": "x", "category": "y", "price": bad}, headers=staff
        )
        assert resp.status_code == 422, bad


@pytest.mark.asyncio
async def test_public_menu_shows_only_available_sorted_by_sort_order(client, staff):
    await create_dish(client, staff, name="最后", price="10.00", sort_order=30)
    await create_dish(client, staff, name="招牌", price="28.00", sort_order=1)
    await create_dish(client, staff, name="下架", price="5.00", sort_order=2, is_available=False)

    resp = await client.get("/api/v1/menu")
    assert resp.status_code == 200
    assert [d["name"] for d in resp.json()] == ["招牌", "最后"]
    assert resp.json()[0]["price"] == "28.00"


@pytest.mark.asyncio
async def test_staff_menu_includes_unavailable(client, staff):
    await create_dish(client, staff, name="下架", is_available=False)
    resp = await client.get("/api/v1/admin/menu", headers=staff)
    assert [d["name"] for d in resp.json()] == ["下架"]
    assert resp.json()[0]["is_available"] is False


@pytest.mark.asyncio
async def test_update_to_same_price_returns_200(client, staff):
    """回归测试：MySQL 对“值没变”的更新 rowcount 为 0，不能因此误报 404"""
    item_id = await create_dish(client, staff, price="28.00")
    resp = await client.patch(f"/api/v1/admin/menu/{item_id}", json={"price": "28.00"}, headers=staff)
    assert resp.status_code == 200
    assert resp.json()["price"] == "28.00"


@pytest.mark.asyncio
async def test_update_changes_only_given_fields(client, staff):
    item_id = await create_dish(client, staff, name="旧名", price="28.00", sort_order=5)
    resp = await client.patch(f"/api/v1/admin/menu/{item_id}", json={"name": "新名"}, headers=staff)
    body = resp.json()
    assert body["name"] == "新名"
    assert body["price"] == "28.00"
    assert body["sort_order"] == 5


@pytest.mark.asyncio
async def test_update_unknown_item_is_404_and_empty_patch_is_400(client, staff):
    assert (await client.patch("/api/v1/admin/menu/9999", json={"name": "x"}, headers=staff)).status_code == 404
    item_id = await create_dish(client, staff)
    assert (await client.patch(f"/api/v1/admin/menu/{item_id}", json={}, headers=staff)).status_code == 400


# ---------- 顾客下单 ----------

@pytest.mark.asyncio
async def test_order_requires_seated_ticket(client, staff, session_factory):
    dish = await create_dish(client, staff)
    resp = await client.post("/api/v1/tickets", json={"table_type": "small", "phone": PHONE})
    ticket_no = resp.json()["ticket_no"]

    # 还在等待
    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).status_code == 400

    # 已叫号但未入座
    await client.post("/api/v1/admin/call-next", params={"table_type": "small"}, headers=staff)
    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).status_code == 400


@pytest.mark.asyncio
async def test_order_total_is_computed_by_server(client, staff, session_factory):
    dish_a = await create_dish(client, staff, name="宫保鸡丁", price="28.00")
    dish_b = await create_dish(client, staff, name="凉拌黄瓜", price="12.50")
    ticket_no = await seat_guest(client, staff, session_factory)

    resp = await place(client, ticket_no, [
        {"menu_item_id": dish_a, "quantity": 2},
        {"menu_item_id": dish_b, "quantity": 1},
    ])
    assert resp.status_code == 201
    body = resp.json()
    assert body["total_amount"] == "68.50"
    assert body["status"] == "submitted"
    assert len(body["items"]) == 2


@pytest.mark.asyncio
async def test_client_supplied_price_is_ignored(client, staff, session_factory):
    dish = await create_dish(client, staff, price="28.00")
    ticket_no = await seat_guest(client, staff, session_factory)

    resp = await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1, "price": "0.01"}])
    assert resp.status_code == 201
    assert resp.json()["total_amount"] == "28.00"


@pytest.mark.asyncio
async def test_duplicate_lines_for_same_dish_are_merged(client, staff, session_factory):
    dish = await create_dish(client, staff, price="28.00")
    ticket_no = await seat_guest(client, staff, session_factory)

    resp = await place(client, ticket_no, [
        {"menu_item_id": dish, "quantity": 1},
        {"menu_item_id": dish, "quantity": 2},
    ])
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 3
    assert body["total_amount"] == "84.00"


@pytest.mark.asyncio
async def test_unknown_or_unavailable_dish_is_400(client, staff, session_factory):
    off = await create_dish(client, staff, name="售罄", is_available=False)
    ticket_no = await seat_guest(client, staff, session_factory)

    unknown = await place(client, ticket_no, [{"menu_item_id": 9999, "quantity": 1}])
    assert unknown.status_code == 400

    unavailable = await place(client, ticket_no, [{"menu_item_id": off, "quantity": 1}])
    assert unavailable.status_code == 400
    assert "售罄" in unavailable.json()["detail"]


@pytest.mark.asyncio
async def test_cleaned_table_cannot_order(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    async with session_factory() as db:
        table_id = (await db.execute(select(Table.id).where(Table.current_ticket_no == ticket_no))).scalar_one()

    await client.patch(f"/api/v1/admin/tables/{table_id}/status", json={"status": "cleaning"}, headers=staff)

    resp = await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_wrong_phone_and_unknown_ticket_return_same_404(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    lines = [{"menu_item_id": dish, "quantity": 1}]

    wrong_phone = await place(client, ticket_no, lines, phone=PHONE2)
    unknown = await place(client, "A999", lines, phone=PHONE)
    assert wrong_phone.status_code == 404
    assert unknown.status_code == 404
    assert wrong_phone.json() == unknown.json()


@pytest.mark.asyncio
async def test_request_body_validation(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)

    assert (await place(client, ticket_no, [])).status_code == 422
    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 0}])).status_code == 422
    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 100}])).status_code == 422
    bad_id = await client.post(
        f"/api/v1/tickets/{ticket_no}/orders",
        params={"phone": PHONE},
        json={"lines": [{"menu_item_id": dish, "quantity": 1}], "client_request_id": "short"},
    )
    assert bad_id.status_code == 422


@pytest.mark.asyncio
async def test_multiple_orders_on_same_ticket(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)

    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).status_code == 201
    assert (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 2}])).status_code == 201

    mine = await client.get(f"/api/v1/tickets/{ticket_no}/orders", params={"phone": PHONE})
    assert len(mine.json()) == 2


@pytest.mark.asyncio
async def test_customer_lists_only_own_orders(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])

    wrong = await client.get(f"/api/v1/tickets/{ticket_no}/orders", params={"phone": PHONE2})
    assert wrong.status_code == 404


# ---------- 历史快照 ----------

@pytest.mark.asyncio
async def test_history_keeps_price_and_name_after_menu_change(client, staff, session_factory):
    dish = await create_dish(client, staff, name="宫保鸡丁", price="28.00")
    ticket_no = await seat_guest(client, staff, session_factory)
    await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])

    await client.patch(f"/api/v1/admin/menu/{dish}", json={"name": "新名字", "price": "99.00"}, headers=staff)

    history = (await client.get(f"/api/v1/tickets/{ticket_no}/orders", params={"phone": PHONE})).json()
    assert history[0]["total_amount"] == "28.00"
    assert history[0]["items"][0]["name"] == "宫保鸡丁"
    assert history[0]["items"][0]["price"] == "28.00"


# ---------- 幂等 ----------

@pytest.mark.asyncio
async def test_replayed_request_returns_same_order(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    rid = new_request_id()
    lines = [{"menu_item_id": dish, "quantity": 1}]

    first = await place(client, ticket_no, lines, request_id=rid)
    second = await place(client, ticket_no, lines, request_id=rid)
    assert first.json()["id"] == second.json()["id"]

    listed = await client.get("/api/v1/admin/orders", headers=staff)
    assert len(listed.json()) == 1


@pytest.mark.asyncio
async def test_request_id_reused_by_other_ticket_is_409(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_a = await seat_guest(client, staff, session_factory, phone=PHONE)
    ticket_b = await seat_guest(client, staff, session_factory, phone=PHONE2)
    rid = new_request_id()
    lines = [{"menu_item_id": dish, "quantity": 1}]

    assert (await place(client, ticket_a, lines, phone=PHONE, request_id=rid)).status_code == 201
    other = await place(client, ticket_b, lines, phone=PHONE2, request_id=rid)
    assert other.status_code == 409


@pytest.mark.asyncio
async def test_concurrent_same_request_creates_exactly_one_order(session_factory, client, staff):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    rid = new_request_id()
    lines = [OrderLine(menu_item_id=dish, quantity=1)]

    async def submit():
        async with session_factory() as db:
            return await OrderService.place_order(db, ticket_no, PHONE, lines, rid)

    results = await asyncio.gather(*(submit() for _ in range(5)), return_exceptions=True)

    assert not any(isinstance(r, Exception) for r in results), results
    assert len({r["id"] for r in results}) == 1
    async with session_factory() as db:
        count = len((await db.execute(select(Order))).scalars().all())
    assert count == 1


# ---------- 员工端订单 ----------

@pytest.mark.asyncio
async def test_staff_orders_require_token(client):
    assert (await client.get("/api/v1/admin/orders")).status_code == 401
    assert (await client.patch("/api/v1/admin/orders/1/status", json={"status": "served"})).status_code == 401


@pytest.mark.asyncio
async def test_staff_order_list_includes_ticket_and_table_no(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])

    resp = await client.get("/api/v1/admin/orders", headers=staff)
    row = resp.json()[0]
    assert row["ticket_no"] == ticket_no
    assert row["table_no"].startswith("S")
    assert row["items"][0]["name"] == "宫保鸡丁"


@pytest.mark.asyncio
async def test_staff_order_list_status_filter_and_mark_served(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    order_id = (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).json()["id"]

    submitted = await client.get("/api/v1/admin/orders", params={"status": "submitted"}, headers=staff)
    assert [o["id"] for o in submitted.json()] == [order_id]

    served = await client.patch(
        f"/api/v1/admin/orders/{order_id}/status", json={"status": "served"}, headers=staff
    )
    assert served.status_code == 200

    assert (await client.get("/api/v1/admin/orders", params={"status": "submitted"}, headers=staff)).json() == []
    assert len((await client.get("/api/v1/admin/orders", params={"status": "served"}, headers=staff)).json()) == 1


@pytest.mark.asyncio
async def test_mark_served_twice_is_400_and_unknown_is_404(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    order_id = (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).json()["id"]

    url = f"/api/v1/admin/orders/{order_id}/status"
    assert (await client.patch(url, json={"status": "served"}, headers=staff)).status_code == 200
    assert (await client.patch(url, json={"status": "served"}, headers=staff)).status_code == 400
    assert (await client.patch("/api/v1/admin/orders/9999/status", json={"status": "served"}, headers=staff)).status_code == 404


@pytest.mark.asyncio
async def test_invalid_status_value_is_422(client, staff, session_factory):
    dish = await create_dish(client, staff)
    ticket_no = await seat_guest(client, staff, session_factory)
    order_id = (await place(client, ticket_no, [{"menu_item_id": dish, "quantity": 1}])).json()["id"]

    resp = await client.patch(
        f"/api/v1/admin/orders/{order_id}/status", json={"status": "paid"}, headers=staff
    )
    assert resp.status_code == 422
