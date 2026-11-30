"""
订单（Order、OrderItem）的数据访问。

约定：
- 只负责查询和更新，不做业务判断，不抛 HTTP 异常。
- 不调用 commit / rollback。需要拿到新订单 id 时，由服务层调用 db.flush()。
"""
from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, OrderItem, Table, Ticket


async def add_order(db: AsyncSession, order: Order) -> None:
    db.add(order)


async def add_items(db: AsyncSession, items: Sequence[OrderItem]) -> None:
    db.add_all(items)


async def get_by_id(db: AsyncSession, order_id: int) -> Order | None:
    return (await db.execute(
        select(Order).where(Order.id == order_id)
    )).scalar_one_or_none()


async def get_by_client_request_id(db: AsyncSession, client_request_id: str) -> Order | None:
    """幂等检查：同一个 client_request_id 已存在订单时，直接返回它。"""
    return (await db.execute(
        select(Order).where(Order.client_request_id == client_request_id)
    )).scalar_one_or_none()


async def list_items(db: AsyncSession, order_ids: Iterable[int]) -> dict[int, list[OrderItem]]:
    """批量查询多个订单的订单项，返回 {order_id: [OrderItem, ...]}，避免逐单查询。"""
    ids = list(order_ids)
    if not ids:
        return {}
    rows = (await db.execute(
        select(OrderItem).where(OrderItem.order_id.in_(ids)).order_by(OrderItem.id.asc())
    )).scalars().all()
    grouped: dict[int, list[OrderItem]] = defaultdict(list)
    for item in rows:
        grouped[item.order_id].append(item)
    return dict(grouped)


async def list_for_ticket(db: AsyncSession, ticket_id: int) -> Sequence[Order]:
    """顾客端：某张票下的全部订单，按下单时间排序。"""
    result = await db.execute(
        select(Order)
        .where(Order.ticket_id == ticket_id)
        .order_by(Order.created_at.asc(), Order.id.asc())
    )
    return result.scalars().all()


async def list_for_staff(
    db: AsyncSession, status: str | None = None
) -> Sequence[tuple[Order, str, str]]:
    """
    员工端：订单列表，同时带回排队号和桌号，省去服务层再查一次。
    返回 [(Order, ticket_no, table_no), ...]，按下单时间排序。
    """
    stmt = (
        select(Order, Ticket.ticket_no, Table.table_no)
        .join(Ticket, Ticket.id == Order.ticket_id)
        .join(Table, Table.id == Order.table_id)
    )
    if status is not None:
        stmt = stmt.where(Order.status == status)
    stmt = stmt.order_by(Order.created_at.asc(), Order.id.asc())
    return (await db.execute(stmt)).all()


async def set_status_if(db: AsyncSession, order_id: int, from_status: str, to_status: str) -> int:
    """条件更新订单状态，例如 submitted → served。返回受影响行数。"""
    result = cast(CursorResult, await db.execute(
        update(Order)
        .where(Order.id == order_id, Order.status == from_status)
        .values(status=to_status)
    ))
    return result.rowcount