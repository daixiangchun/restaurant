"""
桌台（Table）的数据访问。

约定：
- 只负责查询和更新，不做业务判断，不抛 HTTP 异常。
- 不调用 commit / rollback，事务由服务层控制。
"""
from collections.abc import Sequence
from typing import Any, cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Table


async def get_by_id(db: AsyncSession, table_id: int) -> Table | None:
    return (await db.execute(select(Table).where(Table.id == table_id))).scalar_one_or_none()


async def list_all(db: AsyncSession) -> Sequence[Table]:
    result = await db.execute(select(Table).order_by(Table.table_no))
    return result.scalars().all()


async def get_by_table_no(db: AsyncSession, table_no: str) -> Table | None:
    return (await db.execute(select(Table).where(Table.table_no == table_no))).scalar_one_or_none()


async def add(db: AsyncSession, table: Table) -> None:
    db.add(table)


async def get_occupied_by_ticket(db: AsyncSession, ticket_no: str) -> Table | None:
    """查找当前被该排队号占用的桌台，用于判断顾客是否可以点菜。"""
    return (await db.execute(
        select(Table).where(
            Table.current_ticket_no == ticket_no,
            Table.status == "occupied",
        )
    )).scalar_one_or_none()


async def set_status_if(db: AsyncSession, table_id: int, from_status: str, **values: Any) -> int:
    """
    条件更新：仅当当前状态为 from_status 时，按 values 更新。返回受影响行数。
    例：set_status_if(db, 3, "free", status="occupied", current_ticket_no="A001")
    """
    result = cast(CursorResult, await db.execute(
        update(Table)
        .where(Table.id == table_id, Table.status == from_status)
        .values(**values)
    ))
    return result.rowcount
