"""
菜单（MenuItem）的数据访问。

约定：
- 只负责查询和更新，不做业务判断，不抛 HTTP 异常。
- 不调用 commit / rollback，事务由服务层控制。
"""
from collections.abc import Iterable, Sequence
from typing import Any, cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MenuItem


async def add(db:AsyncSession,item:MenuItem) -> None:
    db.add(item)


async def get_by_id(db:AsyncSession,item_id:int) -> MenuItem | None:
    return (await db.execute(select(MenuItem).where(MenuItem.id==item_id))).scalar_one_or_none()


async def get_by_ids(db: AsyncSession, item_ids: Iterable[int]) -> dict[int, MenuItem]:
    """批量查询，下单时一次取出所有菜品，避免逐个查询。返回 {id: MenuItem}。"""
    ids = list(item_ids)
    if not ids:
        return {}
    rows = (await db.execute(
        select(MenuItem).where(MenuItem.id.in_(ids))
    )).scalars().all()
    return {item.id: item for item in rows}
async def list_all(db: AsyncSession) -> Sequence[MenuItem]:
    """员工端：全部菜品，包括已下架的。"""
    result = await db.execute(
        select(MenuItem).order_by(MenuItem.sort_order.asc(), MenuItem.id.asc())
    )
    return result.scalars().all()


async def list_available(db: AsyncSession) -> Sequence[MenuItem]:
    """顾客端：只返回可点的菜品，按显示顺序排列。"""
    result = await db.execute(
        select(MenuItem)
        .where(MenuItem.is_available.is_(True))
        .order_by(MenuItem.sort_order.asc(), MenuItem.id.asc())
    )
    return result.scalars().all()


async def update_by_id(db: AsyncSession, item_id: int, **values: Any) -> int:
    """
    按 id 更新指定字段，返回受影响行数。
    例：update_by_id(db, 3, price=Decimal("28.00"), is_available=False)
    """
    result = cast(CursorResult, await db.execute(
        update(MenuItem).where(MenuItem.id == item_id).values(**values)
    ))
    return result.rowcount